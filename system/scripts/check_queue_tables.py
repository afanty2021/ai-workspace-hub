#!/usr/bin/env python3
"""Markdown 表格列数校验：行内格数 ≠ 表头即点名（queue 表格的机械网）。

GFM 对列数不齐的表格行是**静默处理**的：多出的单元格直接丢弃、少的补空。
`workspace/review-queue.md` 的行一旦被未转义的 `|Δ|` 切开、或被在行尾追加第二组
「来源 | 日期 | 状态」尾巴，渲染出来就是错列、甚至整格 done 状态不见，而文本
编辑器里看一切正常——2026-11-29 L356 双尾拼行两天没人发现（2026-12-01 复查 r2
R2-I3）；裸竖线 11-28 字面 / 11-29 换位 / 12-01 再换位三连发，上一条
friction-log「机械网不可行」的判断不准确，本脚本就是那张网（Q-20261201-05）。
它同时盯 `workspace_status.pending_queue_rows` 的盲区：那里按 `split("|")` 取末格
判 pending，行被切开后 pending 行会从「待确认动作」计数里静默消失。

两套检查（2026-12-01 max 评审 r3 R3-C1 修根）：

1. **GFM 表格模式**：表 = 表头行（以 `` | `` 开头）+ 紧随的分隔行（`` |---|---| ``，
   允许空格与 `` :`` 对齐冒号）；之后连续以 `` | `` 开头的行是表体，遇空行或非表格行
   结束。引用块内的表（行首 `` > ``）同样识别。列数按**格**计：`` \\| `` 转义的竖线
   不是分隔符、`` \\\\| ``（转义反斜杠后的竖线）是分隔符；反引号内的竖线在 GFM 表格里
   同样必须转义，所以照常是分隔符；首尾竖线可省略（省略不影响格数）。表体行格数 ≠
   表头即报——多 = 渲染丢弃尾部单元格，少 = 渲染补空；两种都点名 file:line 与表头行号。
2. **记录行模式**（缺省对 queue 启用；`` --records `` 对任意文件启用）：queue 自
   2026-11-07 起记录行之间有空行、全文件只有两个分隔行——按 GFM 它的 231/269 行不是
   表格，第一套只看得到 38 行，而其中现行 27 行格数 ≠ 7（双尾拼行 / 日期与状态并格 /
   把池表整行贴进内容格）全部在网外，体检行却报 OK。记录行模式把每个匹配
   `` ^|\\s*Q-YYYYMMDD-NN `` 的行当作一条 7 格记录，按格计数，≠ 7 即报，并回报
   「记录行 N」——让体检与用例能对上行总数，不再空真。

围栏代码块（``` 或 ~~~）内的行两套都不参与；围栏按 CommonMark 跟踪：闭合围栏须与
开启围栏同字符且不短于它，混用 / 短闭合不会提前结束围栏；到文件尾仍未闭合 = 其后
全部行没检——作为一处「围栏未闭合」点名，不报 OK。

用法：

    python3 system/scripts/check_queue_tables.py                  # 缺省 = 工作区 queue（含记录行模式）
    python3 system/scripts/check_queue_tables.py a.md b.md dir/   # 任意 markdown / 目录（递归 *.md）
    python3 system/scripts/check_queue_tables.py --records a.md   # 对任意文件启用记录行模式
    python3 system/scripts/check_queue_tables.py --root <工作区>   # 指定工作区根

退出码：0 = 全部对齐（缺省 queue 不存在也算 0——它是 gitignored 本地侧，CI 上没有）；
1 = 有错列行 / 记录行错列 / 围栏未闭合；2 = 显式点名的文件读不到 / 不是文件 / 解码失败
（返回 2 前先打印已累计的全部点名）。

已知限制（堵不住、写明）：

- 表头省略首竖线的表格（`` a | b `` 起头）不识别；缩进代码块里形似表格的四空格缩进行
  会被当表检查（假阳性向）；分隔行格数 ≠ 表头的「伪表」不校验。
- 记录行模式只认 `` Q-YYYYMMDD-NN `` 编号格式；状态格内容是否合法不在此查。

书写纪律（脚本只抓不改）：表格行的状态更新一律并入既有「状态」格、绝不在行尾追加
新尾巴；行内数学绝对值、正则、wikilink 别名（`` [[路径\\|别名]] ``）里的竖线一律写
`` \\| `` 或改汉字。
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

# 未转义竖线 = 前面不是反斜杠，或前面是偶数个反斜杠（\\| 里的反斜杠自身被转义）
_UNESCAPED_PIPE = re.compile(r"(?<!\\)(?:\\\\)*\|")
# 分隔行：| --- | :---: | ---: |——允许空格、对齐冒号、省略首尾竖线
_SEPARATOR = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
_FENCE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
# 引用块前缀：> / >> / > 空格，嵌套全剥
_QUOTE = re.compile(r"^(?:\s*>)+\s?")
_RECORD = re.compile(r"^\|\s*Q-\d{8}-\d{2}(?![0-9])")
RECORD_CELLS = 7
DEFAULT_RELATIVE = Path("workspace") / "review-queue.md"
QUEUE_NAME = "review-queue.md"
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
        kind, effect = _effect(self.delta)
        return (
            f"{self.path}:{self.line} {self.actual} 格 ≠ 表头 {self.expected} 格"
            f"（表头 L{self.header_line}；{kind}，{effect}）"
        )


@dataclass(frozen=True)
class RecordIssue:
    path: Path
    line: int
    actual: int

    @property
    def delta(self) -> int:
        return self.actual - RECORD_CELLS

    def describe(self) -> str:
        kind, effect = _effect(self.delta)
        return f"{self.path}:{self.line} 记录行 {self.actual} 格 ≠ {RECORD_CELLS} 格（{kind}，{effect}）"


@dataclass(frozen=True)
class FenceIssue:
    path: Path
    line: int
    unchecked: int

    def describe(self) -> str:
        return (
            f"{self.path}:{self.line} 围栏未闭合（直到文件尾）——其后 {self.unchecked} 行未检；"
            "其后若有表格本脚本看不见"
        )


def _effect(delta: int) -> tuple[str, str]:
    kind = ("多出" if delta > 0 else "少了") + f" {abs(delta)} 格"
    return kind, ("渲染丢弃尾部单元格" if delta > 0 else "渲染补空")


def unescaped_pipes(line: str) -> int:
    return len(_UNESCAPED_PIPE.findall(line))


def count_cells(line: str) -> int:
    """按未转义竖线切格；首竖线（若有）与尾分隔竖线（若有）不计格。"""
    s = line.strip()
    parts = _UNESCAPED_PIPE.split(s)
    if s.startswith("|"):
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return len(parts)


def strip_quote(line: str) -> str:
    return _QUOTE.sub("", line, count=1)


def _opens_fence(match: re.Match[str]) -> bool:
    fence, info = match.group(1), match.group(2)
    if fence[0] == "`" and "`" in info:
        return False  # 反引号围栏的 info string 不得含反引号，否则不是围栏
    return True


def _closes_fence(match: re.Match[str], open_char: str, open_len: int) -> bool:
    fence, info = match.group(1), match.group(2)
    return fence[0] == open_char and len(fence) >= open_len and info.strip() == ""


@dataclass(frozen=True)
class ScanResult:
    tables: int
    rows: int
    records: int
    issues: list[RowIssue | RecordIssue | FenceIssue]


def scan(text: str, path: Path = Path("<text>"), records: bool = False) -> ScanResult:
    """一遍扫描：GFM 表格模式（恒开）+ 记录行模式（records=True 时开）。"""
    lines = text.splitlines()
    issues: list[RowIssue | RecordIssue | FenceIssue] = []
    tables = rows = record_rows = 0
    open_char = ""
    open_len = 0
    open_line = 0
    in_fence = False
    i = 0
    while i < len(lines):
        s = strip_quote(lines[i])
        fence_match = _FENCE.match(s)
        if in_fence:
            if fence_match and _closes_fence(fence_match, open_char, open_len):
                in_fence = False
            i += 1
            continue
        if fence_match and _opens_fence(fence_match):
            in_fence = True
            open_char, open_len, open_line = fence_match.group(1)[0], len(fence_match.group(1)), i + 1
            i += 1
            continue
        is_table_head = (
            s.lstrip().startswith("|")
            and i + 1 < len(lines)
            and _SEPARATOR.match(strip_quote(lines[i + 1]))
        )
        if is_table_head:
            tables += 1
            header_cells = count_cells(s)
            header_line = i + 1
            i += 2  # 跳过表头与分隔行
            while i < len(lines) and strip_quote(lines[i]).lstrip().startswith("|"):
                rows += 1
                body = strip_quote(lines[i])
                actual = count_cells(body)
                if actual != header_cells:
                    issues.append(RowIssue(path, i + 1, header_line, header_cells, actual))
                if records and _RECORD.match(body.lstrip()):
                    record_rows += 1  # 表体内的记录行也计入，保证「记录行 N == Q- 行总数」
                    if actual != RECORD_CELLS:
                        issues.append(RecordIssue(path, i + 1, actual))
                i += 1
            continue
        if records and _RECORD.match(s.lstrip()):
            record_rows += 1
            actual = count_cells(s)
            if actual != RECORD_CELLS:
                issues.append(RecordIssue(path, i + 1, actual))
        i += 1
    if in_fence:
        issues.append(FenceIssue(path, open_line, len(lines) - open_line))
    return ScanResult(tables, rows, record_rows, issues)


def check_tables(text: str, path: Path = Path("<text>")) -> tuple[int, int, list[RowIssue | FenceIssue]]:
    """只跑 GFM 表格模式；返回 (表数, 表体行数, 问题)。"""
    result = scan(text, path, records=False)
    return result.tables, result.rows, result.issues


def check_file(path: Path, records: bool = False) -> tuple[int, int, list[RowIssue | RecordIssue | FenceIssue]]:
    """读文件并扫描；返回 (表数, 表体行数, 问题)。记录行数见 scan_file。"""
    result = scan_file(path, records=records)
    return result.tables, result.rows, result.issues


def scan_file(path: Path, records: bool = False) -> ScanResult:
    return scan(path.read_text(encoding="utf-8-sig"), path, records=records or path.name == QUEUE_NAME)


def _expand(paths: list[Path]) -> list[Path]:
    expanded: list[Path] = []
    for path in paths:
        if path.is_dir():
            expanded.extend(sorted(p for p in path.rglob("*.md") if "node_modules" not in p.parts))
        else:
            expanded.append(path)
    return expanded


def _flush(issues: list[RowIssue | RecordIssue | FenceIssue]) -> None:
    for issue in issues:
        print(issue.describe())


def _summary(issues: list[RowIssue | RecordIssue | FenceIssue], tables: int, rows: int,
             records: int, files: int) -> str:
    fences = sum(1 for i in issues if isinstance(i, FenceIssue))
    detail = f"{tables} 表 / {rows} 行" + (f" / 记录行 {records}" if records else "") + f"（{files} 文件）"
    if not issues:
        return f"{TAG} OK：{detail}全部对齐"
    head = f"红：{len(issues)} 行错列" if fences == 0 else (
        f"红：{len(issues)} 处（错列 {len(issues) - fences} / 围栏未闭合 {fences}）"
    )
    return f"{TAG} {head}（{detail}）——行内竖线一律 \\| 转义；状态更新并入既有状态格、不在行尾追加尾巴"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("paths", nargs="*", type=Path, help="markdown 文件或目录（递归 *.md）；缺省 = 工作区 queue")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="工作区根（定位缺省 queue）")
    parser.add_argument("--records", action="store_true", help="对全部文件启用记录行模式（缺省只对 queue 启用）")
    args = parser.parse_args(argv)

    explicit = bool(args.paths)
    paths = _expand(args.paths) if explicit else [args.root / DEFAULT_RELATIVE]
    issues: list[RowIssue | RecordIssue | FenceIssue] = []
    tables = rows = records = read = 0
    for path in paths:
        if not path.is_file():
            if explicit:
                _flush(issues)
                print(f"{TAG} 读不到：{path}", file=sys.stderr)
                return 2
            print(f"{TAG} 跳过（不存在，gitignored 本地侧属常态）：{path}")
            continue
        try:
            result = scan_file(path, records=args.records)
        except (OSError, UnicodeDecodeError) as exc:
            _flush(issues)
            print(f"{TAG} 读失败：{path}（{exc}）", file=sys.stderr)
            return 2
        read += 1
        tables += result.tables
        rows += result.rows
        records += result.records
        issues.extend(result.issues)

    _flush(issues)
    print(_summary(issues, tables, rows, records, read))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
