#!/usr/bin/env python3
"""Markdown 表格列数校验：行内未转义竖线数 ≠ 表头即点名（queue 表格的机械网）。

GFM 对列数不齐的表格行是**静默处理**的：多出的单元格直接丢弃、少的补空。
`workspace/review-queue.md` 的行一旦被未转义的 `|Δ|` 切开、或被在行尾追加第二组
「来源 | 日期 | 状态」尾巴，渲染出来就是错列、甚至整格 done 状态不见，而文本
编辑器里看一切正常——2026-11-29 L356 双尾拼行两天没人发现（2026-12-01 复查 r2
R2-I3）；裸竖线 11-28 字面 / 11-29 换位 / 12-01 再换位三连发，上一条
friction-log「机械网不可行」的判断不准确，本脚本就是那张网（Q-20261201-05）。
它同时盯 `workspace_status.pending_queue_rows` 的盲区：那里按 `split("|")` 取末格
判 pending，行被切开后 pending 行会从「待确认动作」计数里静默消失。

规则：

- 表 = 表头行（以 `` | `` 开头）+ 紧随的分隔行（`` |---|---| ``，允许空格与
  `` :`` 对齐冒号）；之后连续以 `` | `` 开头的行是表体，遇空行或非表格行结束。
- 列数按**未转义**竖线计：`` \\| `` 不算；反引号内的竖线在 GFM 表格里同样必须
  转义，所以照常计入。表体行竖线数 ≠ 表头即报——多 = 渲染丢弃尾部单元格，
  少 = 渲染补空；两种都点名 file:line 与表头行号。
- 围栏代码块（``` 或 ~~~）内的行不参与。

用法：

    python3 system/scripts/check_queue_tables.py                  # 缺省 = 工作区 queue
    python3 system/scripts/check_queue_tables.py a.md b.md        # 任意 markdown
    python3 system/scripts/check_queue_tables.py --root <工作区>   # 指定工作区根

退出码：0 = 全部对齐（缺省 queue 不存在也算 0——它是 gitignored 本地侧，CI 上没有）；
1 = 有错列行；2 = 显式点名的文件读不到 / 不是文件 / 解码失败。

书写纪律（脚本只抓不改）：表格行的状态更新一律并入既有「状态」格、绝不在行尾
追加新尾巴；行内数学绝对值一律写 `` \\|Δ\\| `` 或改「绝对值」汉字。
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

_UNESCAPED_PIPE = re.compile(r"(?<!\\)\|")
# 分隔行：| --- | :---: | ---: |——允许空格、对齐冒号、省略首尾竖线
_SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
DEFAULT_RELATIVE = Path("workspace") / "review-queue.md"
TAG = "[check-queue-tables]"


@dataclass(frozen=True)
class RowIssue:
    path: Path
    line: int
    header_line: int
    expected: int
    actual: int

    @property
    def delta(self) -> int:
        return self.actual - self.expected

    def describe(self) -> str:
        kind, effect = (
            ("多出", "渲染丢弃尾部单元格") if self.delta > 0 else ("少了", "渲染补空")
        )
        return (
            f"{self.path}:{self.line} 竖线 {self.actual} ≠ 表头 {self.expected}"
            f"（表头 L{self.header_line}；{kind} {abs(self.delta)} 格，{effect}）"
        )


def unescaped_pipes(line: str) -> int:
    return len(_UNESCAPED_PIPE.findall(line))


def check_tables(text: str, path: Path = Path("<text>")) -> tuple[int, int, list[RowIssue]]:
    """返回 (表数, 表体行数, 错列行)。"""
    issues: list[RowIssue] = []
    lines = text.splitlines()
    tables = rows = 0
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE.match(line):
            in_fence = not in_fence
            i += 1
            continue
        is_table_head = (
            not in_fence
            and line.lstrip().startswith("|")
            and i + 1 < len(lines)
            and _SEPARATOR.match(lines[i + 1])
        )
        if not is_table_head:
            i += 1
            continue
        tables += 1
        header_pipes = unescaped_pipes(line)
        header_line = i + 1
        i += 2  # 跳过表头与分隔行
        while i < len(lines) and lines[i].lstrip().startswith("|"):
            rows += 1
            actual = unescaped_pipes(lines[i])
            if actual != header_pipes:
                issues.append(RowIssue(path, i + 1, header_line, header_pipes, actual))
            i += 1
    return tables, rows, issues


def check_file(path: Path) -> tuple[int, int, list[RowIssue]]:
    return check_tables(path.read_text(encoding="utf-8-sig"), path)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("paths", nargs="*", type=Path, help="markdown 文件；缺省 = 工作区 queue")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="工作区根（定位缺省 queue）")
    args = parser.parse_args(argv)

    explicit = bool(args.paths)
    paths = args.paths or [args.root / DEFAULT_RELATIVE]
    issues: list[RowIssue] = []
    tables = rows = 0
    for path in paths:
        if not path.is_file():
            if explicit:
                print(f"{TAG} 读不到：{path}", file=sys.stderr)
                return 2
            print(f"{TAG} 跳过（不存在，gitignored 本地侧属常态）：{path}")
            continue
        try:
            t, r, found = check_file(path)
        except (OSError, UnicodeDecodeError) as exc:
            print(f"{TAG} 读失败：{path}（{exc}）", file=sys.stderr)
            return 2
        tables += t
        rows += r
        issues.extend(found)

    for issue in issues:
        print(issue.describe())
    if issues:
        print(f"{TAG} 红：{len(issues)} 行错列（{len(paths)} 文件 / {tables} 表 / {rows} 行）"
              "——行内竖线一律 \\| 转义；状态更新并入既有状态格、不在行尾追加尾巴")
        return 1
    print(f"{TAG} OK：{tables} 表 / {rows} 行全部对齐（{len(paths)} 文件）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
