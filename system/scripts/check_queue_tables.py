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
   把池表整行贴进内容格）全部在网外，体检行却报 OK。记录行模式把每个以
   `` Q-YYYYMMDD-NN `` 起头的行当作一条 7 格记录，按格计数，≠ 7 即报，并回报
   「记录行 N」——让体检与用例能对上行总数，不再空真。
   行首形态（2026-12-02 max 评审 R4-M1）：允许引用 / 列表前缀、省略首竖线、编号被加粗或
   反引号包裹；NN 两位起（三位流水号也认）；编号后行内须还有竖线（正文里以 Q- 号起头
   而无表格的行不算）。**覆盖自证**：另用一条独立构造的宽口径数「竖线起头、首格含 Q 号」
   的行，宽口径看见而记录行模式没看见的行（例：编号前有日期 / 标签前缀）作为
   「记录行覆盖不全」点名——「记录行 N == 首格含 Q 号 M 行」由脚本自己核，不再只靠人眼
   或同构正则的用例。

围栏代码块（``` 或 ~~~）内的行两套都不参与；围栏按 CommonMark 跟踪：闭合围栏须与
开启围栏同字符且不短于它，混用 / 短闭合不会提前结束围栏；到文件尾仍未闭合 = 其后
全部行没检——作为一处「围栏未闭合」点名，不报 OK。

用法：

    python3 system/scripts/check_queue_tables.py                  # 缺省 = 工作区 queue（含记录行模式）
    python3 system/scripts/check_queue_tables.py a.md b.md dir/   # 任意 markdown / 目录（递归 *.md）
    python3 system/scripts/check_queue_tables.py --records a.md   # 对任意文件启用记录行模式
    python3 system/scripts/check_queue_tables.py --root <工作区>   # 指定工作区根

退出码：0 = 全部对齐（缺省 queue 不存在也算 0——它是 gitignored 本地侧，CI 上没有）；
1 = 有错列行 / 记录行错列 / 围栏未闭合 / 记录行覆盖不全；2 = 显式点名的文件读不到 / 不是
文件 / 解码失败 / **目录不可读**（返回 2 前先打印已累计的全部点名；不可读目录逐个点名——
`pathlib.rglob` 会吞 PermissionError 静默跳过，2026-12-02 max 评审 R4-M3，故本脚本改用
`os.walk(onerror=)`）。汇总里「N 行错列」按行去重计（同一行不会被表模式与记录行模式各记一次）。

已知限制（堵不住、写明）：

- 表头省略首竖线的表格（`` a | b `` 起头）不识别；**表体行省略首竖线**（GFM 合法）时
  表在该行终止，该行与其后行不检。
- 列表项内的表只认「缩进续行」形态；以 `` - | `` 或 `` > - | `` 直接起头的不识别。
- 缩进代码块里形似表格的四空格缩进行会被当表检查（假阳性向）；围栏字符行的缩进没有
  CommonMark 的 0-3 空格上限——≥4 空格缩进的 ```` ``` ```` 行仍被当作围栏开关。
- 分隔行格数 ≠ 表头的「伪表」按表头格数照检表体（GFM 本不渲染任何表；假阳性向）。
- 行切分用 `` str.splitlines() ``：U+2028 / U+0085 / \\x0b 等 Unicode 行界会把一格劈成
  两行（GFM 行尾只有 \\n / \\r）。
- 记录行模式只认 `` Q-YYYYMMDD-NN `` 编号格式；状态格内容是否合法不在此查。目录递归
  只收小写 `` .md ``。

书写纪律（脚本只抓不改）：表格行的状态更新一律并入既有「状态」格、绝不在行尾追加
新尾巴；行内数学绝对值、正则、wikilink 别名（`` [[路径\\|别名]] ``）里的竖线一律写
`` \\| `` 或改汉字。
"""

from __future__ import annotations

import argparse
import os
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
# 记录行（窄口径=按 7 格校验的行）：引用 / 列表前缀与首竖线可省，编号可被加粗 / 反引号包裹，
# 以 Q-YYYYMMDD-NN 起头（NN 两位起），编号后行内须还有竖线（排除正文里以 Q- 号起头的无表格行）
_RECORD = re.compile(
    r"^\s*(?:>\s*)*(?:[-*+]|\d+[.)]\s)?\s*\|?\s*(?:\*\*|`|_)*Q-\d{8}-\d{2,}(?![0-9A-Za-z])[^|]*\|"
)
# 记录行普查（宽口径=独立构造）：竖线起头且首格含 Q 号——窄口径漏掉的行由它点名（覆盖自证）
_Q_FIRST_CELL = re.compile(r"^\s*\|[^|]*Q-\d{8}-\d{2,}(?![0-9])")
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


@dataclass(frozen=True)
class CoverageIssue:
    """宽口径看见、窄口径没看见的记录行 = 记录行模式的覆盖缺口（R4-M1）。"""

    path: Path
    records: int
    q_rows: int
    missed: tuple[int, ...]

    def describe(self) -> str:
        shown = "、".join(f"L{n}" for n in self.missed[:5]) + ("…" if len(self.missed) > 5 else "")
        return (
            f"{self.path}: 记录行覆盖不全——首格含 Q 号的竖线行 {self.q_rows} 行，"
            f"记录行模式只认出 {self.records} 行；未识别：{shown}"
            "（编号前后有前缀 / 包裹，或不是记录行的写法）"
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


# 列表标记（- / * / + / 1.）不是单元格：记录行按 7 格计数前先剥掉
_LIST_PREFIX = re.compile(r"^\s*(?:[-*+]|\d+[.)]\s)\s+")


def record_cells(line: str) -> int:
    """记录行模式的格计数：剥列表标记后按未转义竖线切格。"""
    return count_cells(_LIST_PREFIX.sub("", line, count=1))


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
    issues: list[RowIssue | RecordIssue | FenceIssue | CoverageIssue]
    q_rows: int = 0  # 宽口径：竖线起头、首格含 Q 号的行数（应等于 records）


def scan(text: str, path: Path = Path("<text>"), records: bool = False) -> ScanResult:
    """一遍扫描：GFM 表格模式（恒开）+ 记录行模式（records=True 时开）。"""
    lines = text.splitlines()
    issues: list[RowIssue | RecordIssue | FenceIssue | CoverageIssue] = []
    tables = rows = record_rows = q_rows = 0
    missed: list[int] = []
    open_char = ""
    open_len = 0
    open_line = 0
    in_fence = False

    def _record_census(line: str, lineno: int) -> None:
        nonlocal record_rows, q_rows
        wide = bool(_Q_FIRST_CELL.match(line))
        q_rows += wide
        if _RECORD.match(line):
            record_rows += 1
        elif wide:
            missed.append(lineno)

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
                if records:
                    _record_census(body, i + 1)  # 表体内的记录行也计入，保证「记录行 N == Q- 行总数」
                    # 表头即 7 格时 RowIssue 已点名同一行同一事实，不重复记一条（R4-M6）
                    if (_RECORD.match(body) and record_cells(body) != RECORD_CELLS
                            and header_cells != RECORD_CELLS):
                        issues.append(RecordIssue(path, i + 1, record_cells(body)))
                i += 1
            continue
        if records:
            _record_census(s, i + 1)
            if _RECORD.match(s):
                actual = record_cells(s)
                if actual != RECORD_CELLS:
                    issues.append(RecordIssue(path, i + 1, actual))
        i += 1
    if in_fence:
        issues.append(FenceIssue(path, open_line, len(lines) - open_line))
    if records and missed:
        issues.append(CoverageIssue(path, record_rows, q_rows, tuple(missed)))
    return ScanResult(tables, rows, record_rows, issues, q_rows)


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


def _expand(paths: list[Path]) -> tuple[list[Path], list[str]]:
    """目录递归展开 *.md（小写）；返回 (文件, 读不到的目录)。

    不用 pathlib.rglob：它把 PermissionError 吞掉静默跳过——不可读目录里的文件不检、
    消息仍报 OK（2026-12-02 max 评审 R4-M3，真机 chmod 000 复现）。os.walk(onerror=)
    把每个打不开的目录交回来，由 main 点名并以 2 退出。不跟随目录符号链接（同 rglob）。
    """
    expanded: list[Path] = []
    unreadable: list[str] = []

    def _on_error(err: OSError, top: Path) -> None:
        unreadable.append(err.filename or str(top))

    for path in paths:
        try:
            is_dir = path.is_dir()
        except OSError as err:  # 父目录不可搜索时 is_dir() 自己会抛
            unreadable.append(f"{path}（{err.__class__.__name__}）")
            continue
        if is_dir:
            for root, dirs, files in os.walk(path, onerror=lambda err, top=path: _on_error(err, top)):
                dirs[:] = [d for d in dirs if d != "node_modules"]
                expanded.extend(Path(root) / name for name in files if name.endswith(".md"))
        else:
            expanded.append(path)
    return sorted(expanded), unreadable


def _flush(issues: list[RowIssue | RecordIssue | FenceIssue | CoverageIssue]) -> None:
    for issue in issues:
        print(issue.describe())


def _summary(issues: list[RowIssue | RecordIssue | FenceIssue | CoverageIssue], tables: int, rows: int,
             records: int, files: int) -> str:
    # 「行错列」按 (文件, 行号) 去重——同一行不被表模式与记录行模式各记一次（R4-M6）
    bad_lines = len({(str(issue.path), issue.line) for issue in issues
                     if isinstance(issue, (RowIssue, RecordIssue))})
    fences = sum(1 for issue in issues if isinstance(issue, FenceIssue))
    coverage = sum(1 for issue in issues if isinstance(issue, CoverageIssue))
    detail = f"{tables} 表 / {rows} 行" + (f" / 记录行 {records}" if records else "") + f"（{files} 文件）"
    if not issues:
        return f"{TAG} OK：{detail}全部对齐"
    if fences == 0 and coverage == 0:
        head = f"红：{bad_lines} 行错列"
    else:
        parts = [f"错列 {bad_lines}"]
        if fences:
            parts.append(f"围栏未闭合 {fences}")
        if coverage:
            parts.append(f"记录行覆盖不全 {coverage}")
        head = f"红：{bad_lines + fences + coverage} 处（{' / '.join(parts)}）"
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
    paths, unreadable = _expand(args.paths) if explicit else ([args.root / DEFAULT_RELATIVE], [])
    issues: list[RowIssue | RecordIssue | FenceIssue | CoverageIssue] = []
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
    if unreadable:
        # 目录不可读：可读部分的点名已打印在上，这里逐个点名后以 2 退出（R4-M3）
        for name in unreadable:
            print(f"{TAG} 读不到目录：{name}", file=sys.stderr)
        return 2
    print(_summary(issues, tables, rows, records, read))
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
