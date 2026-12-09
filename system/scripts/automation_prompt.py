#!/usr/bin/env python3
"""automation prompt 导出与回读核验——CronList 输出超预算被截断时的取全文通路。

CronUpdate 的 prompt 是整体替换、必须传全文；CronList 工具输出有 32KB resultBudget，
档数多或单档 prompt 超长时靠后的档被截掉（2026-11-22 / 11-25 / 12-03 三次撞上）。
ZCode 的 automation 定义全量落在本机 ``~/.zcode/v2/tasks-index.sqlite`` 的 ``automations``
表，本脚本从它的**只读副本**取全文——不直接打开在用库（WAL 库的只读连接也要碰 -shm），
而是把 db / -wal / -shm 拷到临时目录再读，连续两次读取结果一致才采信（防拷贝途中库在变）。

用法::

    automation_prompt.py export --id automation-xxxx --out /tmp/prompt.txt
    automation_prompt.py verify --id automation-xxxx --expect /tmp/prompt.txt [--expect-title 标题]

改 cron prompt 的标准流程（长 prompt 手抄进工具调用有抄错风险，必须回读核验）::

    export → 脚本做带计数断言的精确替换 → CronUpdate → verify

退出码：export 0=已落盘 / 2=库或 id 找不到；verify 0=逐字节一致 / 1=不一致 / 2=库、id 或
对照文件找不到。
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_DB = Path.home() / ".zcode" / "v2" / "tasks-index.sqlite"
SIDECARS = ("-wal", "-shm")
READ_ATTEMPTS = 3
CONTEXT_CHARS = 40

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _ms_to_local(value: Any) -> str:
    try:
        return datetime.fromtimestamp(int(value) / 1000).astimezone().strftime("%Y-%m-%d %H:%M:%S%z")
    except (TypeError, ValueError, OSError, OverflowError):
        return "-"


def _read_once(db_path: Path, automation_id: str) -> dict[str, Any]:
    """拷贝 db 与边车文件到临时目录，从副本读一行。"""
    if not db_path.is_file():
        raise FileNotFoundError(f"automation 库不存在：{db_path}")
    with tempfile.TemporaryDirectory(prefix="automation_prompt_") as tmp:
        copy = Path(tmp) / db_path.name
        shutil.copy2(db_path, copy)
        for suffix in SIDECARS:
            sidecar = db_path.with_name(db_path.name + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, copy.with_name(copy.name + suffix))
        connection = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
        try:
            connection.row_factory = sqlite3.Row
            try:
                row = connection.execute(
                    "select * from automations where automation_id = ?", (automation_id,)
                ).fetchone()
            except sqlite3.DatabaseError as exc:
                raise RuntimeError(f"读 automations 表失败（库结构变了？）：{exc}") from exc
        finally:
            connection.close()
    if row is None:
        raise KeyError(automation_id)
    record = dict(row)
    if not isinstance(record.get("prompt"), str):
        raise RuntimeError("automations 行缺少 prompt 列或不是文本")
    return record


def load_automation(db_path: Path, automation_id: str) -> dict[str, Any]:
    """连续两次读取的 (updated_at, prompt, title) 一致才采信。"""
    stable_keys = ("updated_at", "prompt", "title")
    previous: dict[str, Any] | None = None
    for _ in range(READ_ATTEMPTS):
        current = _read_once(db_path, automation_id)
        if previous is not None and all(
            previous.get(key) == current.get(key) for key in stable_keys
        ):
            return current
        previous = current
    raise RuntimeError(f"连续 {READ_ATTEMPTS} 次读取结果不一致——库正在变动，稍后重试")


def summarize(record: dict[str, Any]) -> str:
    prompt = record["prompt"]
    return (
        f"id={record.get('automation_id')} | cron={record.get('cron_expr')} | "
        f"enabled={record.get('enabled')} | lifecycle={record.get('lifecycle_status')} | "
        f"runs={record.get('run_count')} | updated={_ms_to_local(record.get('updated_at'))} | "
        f"prompt_chars={len(prompt)}"
    )


def first_difference(expected: str, actual: str) -> str:
    limit = min(len(expected), len(actual))
    index = next((i for i in range(limit) if expected[i] != actual[i]), limit)
    window = slice(max(0, index - CONTEXT_CHARS), index + CONTEXT_CHARS)
    return (
        f"首个差异在第 {index} 个字符（期望长度 {len(expected)}，实际长度 {len(actual)}）\n"
        f"  期望：{expected[window]!r}\n"
        f"  实际：{actual[window]!r}"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="automation prompt 导出 / 回读核验（只读）")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="tasks-index.sqlite 路径")
    sub = parser.add_subparsers(dest="command", required=True)
    export = sub.add_parser("export", help="把当前 prompt 全文写到文件")
    export.add_argument("--id", required=True)
    export.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("verify", help="当前 prompt 与对照文件逐字节比对")
    verify.add_argument("--id", required=True)
    verify.add_argument("--expect", type=Path, required=True)
    verify.add_argument("--expect-title", help="同时核对标题")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        record = load_automation(args.db, args.id)
    except (FileNotFoundError, KeyError, RuntimeError) as exc:
        print(f"[automation_prompt] 读不到 {args.id}：{exc}", file=sys.stderr)
        return 2
    print(f"[automation_prompt] {summarize(record)}", file=sys.stderr)
    if args.command == "export":
        args.out.parent.mkdir(parents=True, exist_ok=True)
        # newline=""：Windows 文本模式缺省把 \n 翻译成 \r\n，导出的 prompt 混入 CR 会原样
        # 进 CronUpdate 整串替换（Q-20261209-11；verify 读侧维持 universal newlines，
        # 编辑器带入的 CRLF 不算漂移——严格 LF 契约只在导出端）。
        args.out.write_text(record["prompt"], encoding="utf-8", newline="")
        print(f"[automation_prompt] 已导出到 {args.out}", file=sys.stderr)
        return 0

    if not args.expect.is_file():
        print(f"[automation_prompt] 对照文件不存在：{args.expect}", file=sys.stderr)
        return 2
    expected = args.expect.read_text(encoding="utf-8")
    actual = record["prompt"]
    ok = True
    if expected != actual:
        ok = False
        print("[automation_prompt] prompt 与对照文件不一致", file=sys.stderr)
        print(first_difference(expected, actual), file=sys.stderr)
    if args.expect_title is not None and args.expect_title != record.get("title"):
        ok = False
        print(
            f"[automation_prompt] 标题不一致：期望 {args.expect_title!r}，实际 {record.get('title')!r}",
            file=sys.stderr,
        )
    if not ok:
        return 1
    print(
        f"[automation_prompt] 一致：prompt {len(actual)} 字符"
        + ("，标题一致" if args.expect_title is not None else ""),
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
