"""自定义数值序列（spec §4.4/§5.4）：人与 agent 共用入口。

date=真实日期（记录/发布日），period=数据所属期（可选）——月度数据不硬编假日期。
与行情层语义相反：同 (series,date) 默认拒绝，--overwrite 显式覆盖。
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import json
import math
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

try:  # POSIX 排他锁（#33 并发防护）；Windows 无 fcntl 时降级无锁
    import fcntl  # （单写者假设，同 run_archive._append 口径）
except ImportError:  # pragma: no cover - Windows CI
    fcntl = None

from market_data_io import atomic_write_text
from mootdx_source import log

_CSV_FIELDS = ("date", "period", "value", "unit", "source", "note")


def _series_path(data_root: Path, series: str) -> Path:
    return data_root / "custom" / f"{series}.jsonl"


def _load_registry(data_root: Path) -> dict:
    path = data_root / "custom" / "registry.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def _save_registry(data_root: Path, registry: dict) -> None:
    atomic_write_text(data_root / "custom" / "registry.json",
                      json.dumps(registry, ensure_ascii=False, indent=1))


def _load_rows(data_root: Path, series: str) -> list[dict[str, Any]]:
    path = _series_path(data_root, series)
    if not path.exists():
        return []
    # 2026-11-28 评审 A-M10 修根：单行 torn JSON 跳过该行并告警，不再让一行
    # 坏行把整段序列读取（show_series/update 全消费方）炸成整段降级——与
    # update_money_etf_premium._index_daily_chg 的逐行 try 同口径
    rows: list[dict[str, Any]] = []
    for x in path.read_text(encoding="utf-8").splitlines():
        if not x.strip():
            continue
        try:
            rows.append(json.loads(x))
        except ValueError:
            log(f"Warning: {series} 序列文件单行 torn JSON 已跳过（不整段降级）")
    return rows


def _validate_series(series: str) -> None:
    # series 名直接拼进 custom/ 路径，"../" 可写穿重写行情层文件（I1，与 news 的
    # slug 守卫同构）；append 与 csv-import 共用，校验在读 registry 之前，坏名连目录都不建
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", series):
        raise ValueError(f"series 名只接受 [a-z0-9][a-z0-9-]*（得到 {series!r}）——防路径写穿")


@contextlib.contextmanager
def _series_lock(data_root: Path, series: str) -> Iterator[None]:
    """序列级跨进程排他锁（#33：append_record 读-改-写非原子，两进程并发各写
    300 行实存 ~305——整段收进 flock 锁内，消除 check-then-write 竞态）。

    锁文件 = custom/.locks/{series}.lock，独立于序列文件本身：序列写入走
    tmp+replace（inode 会换），锁文件永不替换，锁粒度=单序列。无 fcntl 平台
    （Windows）降级无锁（单写者假设，同 run_archive._append 口径）。"""
    lock_dir = data_root / "custom" / ".locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    path = lock_dir / f"{series}.lock"
    with path.open("a+", encoding="utf-8") as fh:
        if fcntl is not None:
            try:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            except OSError:  # pragma: no cover - 文件系统不支持 flock（部分网络盘）
                pass
        try:
            yield
        finally:
            if fcntl is not None:
                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except OSError:  # pragma: no cover
                    pass


def append_record(data_root: Path, *, series: str, name: str, date: str, value: float,
                  unit: str, source: str, period: str | None = None,
                  note: str | None = None, overwrite: bool = False) -> Path:
    """追加一行（同 date 计 hit 拒绝静默重写；--overwrite 才改写）。

    性能注记（12-09 评审 r2 m9）：每行全文件读-改-写，300 行回补为 O(n²)
    （实测 ~0.17 秒/行）——现量级可接受，未来万行级批量回补再换 append 流。
    """
    _validate_series(series)
    value = float(value)
    if not math.isfinite(value):  # json.dumps 默认放行 NaN/inf 字面量（非标 JSON），一条毒行让 query_market 读整条 series 失败
        raise ValueError(f"value 必须是有限数（得到 {value}）——NaN/inf 不落盘")
    registry = _load_registry(data_root)
    if series not in registry:  # 首次自动注册
        registry[series] = {"name": name, "unit": unit, "category": "", "description": "",
                            "created_at": datetime.now(timezone.utc).isoformat()}
        _save_registry(data_root, registry)
    path = _series_path(data_root, series)
    with _series_lock(data_root, series):  # #33：读-改-写锁内完成，并发不丢行
        rows = _load_rows(data_root, series)
        record = {"date": date, "period": period, "value": value, "unit": unit,
                  "source": source, "note": note,
                  "recorded_at": datetime.now(timezone.utc).isoformat()}
        hit = [i for i, r in enumerate(rows) if r["date"] == date]
        if hit and not overwrite:
            raise ValueError(f"{series} 已有 {date} 的记录（value={rows[hit[0]]['value']}）；"
                             "人工数据不可静默重写，确认后用 --overwrite")
        if hit:
            rows[hit[0]] = record
        else:
            rows.append(record)
        rows.sort(key=lambda r: r["date"])
        atomic_write_text(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    return path


def list_series(data_root: Path) -> dict:
    return _load_registry(data_root)


def show_series(data_root: Path, series: str, tail: int | None = None) -> list[dict]:
    rows = _load_rows(data_root, series)
    return rows[-tail:] if tail else rows


def import_csv(data_root: Path, series: str, csv_path: Path, *, overwrite: bool = False) -> dict:
    _validate_series(series)  # 循环前整批拒绝（复查 Minor②）：坏名逐行落进 except 会被计成 skipped、退出 0，排障误导
    stats = {"imported": 0, "skipped": 0}
    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        for raw in csv.DictReader(handle):
            record = {key: (raw.get(key) or None) for key in _CSV_FIELDS}
            if not record["date"] or record["value"] in (None, ""):
                stats["skipped"] += 1  # 空 date/value 是坏行：跳过计数，不写毒行、不炸整批
                continue
            try:
                append_record(data_root, series=series, name=series, date=record["date"],
                              value=float(record["value"]), unit=record["unit"] or "",
                              source=record["source"] or "", period=record["period"],
                              note=record["note"], overwrite=overwrite)
                stats["imported"] += 1
            except (ValueError, TypeError):
                stats["skipped"] += 1
    log(f"csv-import {series}: {stats}")
    return stats


def main(argv: list[str] | None = None) -> int:
    from market_data_io import resolve_data_root

    parser = argparse.ArgumentParser(description="自定义数值序列存储（spec §5.4）")
    sub = parser.add_subparsers(dest="command", required=True)
    p_append = sub.add_parser("append")
    p_append.add_argument("--series", required=True)
    p_append.add_argument("--name", required=True)
    p_append.add_argument("--date", required=True)
    p_append.add_argument("--value", type=float, required=True)
    p_append.add_argument("--unit", required=True)
    p_append.add_argument("--source", required=True)
    p_append.add_argument("--period")
    p_append.add_argument("--note")
    p_append.add_argument("--overwrite", action="store_true")
    sub.add_parser("list")  # 无参数子命令，不得赋值（F841）
    p_show = sub.add_parser("show")
    p_show.add_argument("--series", required=True)
    p_show.add_argument("--tail", type=int)
    p_csv = sub.add_parser("csv-import")
    p_csv.add_argument("--series", required=True)
    p_csv.add_argument("--file", required=True)
    p_csv.add_argument("--overwrite", action="store_true")
    args = parser.parse_args(argv)
    data_root = resolve_data_root()

    if args.command == "append":
        try:
            path = append_record(data_root, series=args.series, name=args.name, date=args.date,
                                 value=args.value, unit=args.unit, source=args.source,
                                 period=args.period, note=args.note, overwrite=args.overwrite)
        except ValueError as exc:  # 重复 (series,date) 拒绝的干净收口：log + 退出码 1，不出 CLI traceback
            log(f"Error: {exc}")
            return 1
        print(path)
    elif args.command == "list":
        print(json.dumps(list_series(data_root), ensure_ascii=False, indent=1))
    elif args.command == "show":
        print(json.dumps(show_series(data_root, args.series, args.tail),
                         ensure_ascii=False, indent=1))
    else:
        try:
            stats = import_csv(data_root, args.series, Path(args.file), overwrite=args.overwrite)
        except ValueError as exc:  # 坏 series 名整批拒绝也走干净收口：退出码 1，不出 CLI traceback
            log(f"Error: {exc}")
            return 1
        print(json.dumps(stats, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
