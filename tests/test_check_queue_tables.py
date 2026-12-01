"""check_queue_tables 测试（Q-20261201-05 修根：queue 表格列数机械网；r3 R3-C1/I1 补强）。

背景：裸竖线 11-28 字面 / 11-29 换位 L356 / 12-01 再换位 L352 三连发，且 L356 被
在行尾追加第二组「来源 | 日期 | done」——GFM 对多余单元格直接丢弃，done 格两天
不渲染；workspace_status.pending_queue_rows 按竖线取末格判 pending，行被切开后
pending 行会静默掉出计数。本文件锁：按格计数（转义不计、反引号内照计、``\\\\|`` 计、
首尾竖线可省）、多 / 少格两向、围栏按 CommonMark（同字符 + 长度 ≥ 开启才闭合、
未闭合点名）、引用块内表格、**记录行模式**（queue 记录行间有空行、按 GFM 多数不是
表格——r3 R3-C1：首版只看得到 38/269 行、27 行现行错列全在网外仍报 OK），CLI 退出码
与目录递归，以及真实 queue（记录行数 == Q- 行总数，不再空真）/ 入口文档对齐。
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

_SCRIPT_DIR = Path(__file__).resolve().parent.parent / "system" / "scripts"
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import check_queue_tables as cqt  # noqa: E402
from workspace_status import check_queue_table_columns, collect_status, render_text  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_QUEUE = REPO_ROOT / "workspace" / "review-queue.md"
ENTRYPOINT_DOCS = (
    "AGENTS.md",
    "CLAUDE.md",
    "DATA-SOURCES.md",
    "system/templates/AGENTS.md",
    "system/templates/CLAUDE.md",
)

HEADER = "| 编号 | 领域 | 对象 | 内容 | 来源 | 日期 | 状态 |\n|---|---|---|---|---|---|\n"
OK_ROW = "| Q-1 | a | b | c | d | 2026-12-01 | pending |\n"
BROKEN_ROW = "| Q-1 | a | b | x|y | d | 2026-12-01 | done |\n"
REC_OK = "| Q-20261201-01 | a | b | c | d | 2026-12-01 | done |\n"
REC_DOUBLE_TAIL = "| Q-20261201-02 | a | b | c | d | 2026-12-01 | pending；批注 | d | 2026-12-01 | done |\n"
TWO_COL_GOOD = "| a | b |\n|---|---|\n| 1 | 2 |\n"
TWO_COL_BROKEN = "| c | d |\n|---|---|\n| 1 | 2 | 3 |\n"  # 多一格


def _cells(line: str) -> int:
    return cqt.count_cells(line)


# ---- GFM 表格模式 ----


def test_clean_table_has_no_issues() -> None:
    assert cqt.check_tables(HEADER + OK_ROW) == (1, 1, [])


def test_unescaped_pipe_in_cell_is_flagged_with_line_numbers() -> None:
    text = HEADER + "| Q-1 | a | b | 477 日 |Δ| P95 | d | 2026-12-01 | done |\n"
    tables, rows, issues = cqt.check_tables(text, Path("queue.md"))
    assert (tables, rows) == (1, 1)
    issue = issues[0]
    assert (issue.line, issue.header_line, issue.expected, issue.actual) == (3, 1, 7, 9)
    assert issue.delta == 2
    msg = issue.describe()
    assert "queue.md:3" in msg
    assert "9 格 ≠ 表头 7 格" in msg
    assert "多出 2 格" in msg
    assert "渲染丢弃尾部单元格" in msg


def test_escaped_pipe_is_not_counted() -> None:
    text = HEADER + "| Q-1 | a | b | 477 日 \\|Δ\\| P95 | d | 2026-12-01 | done |\n"
    assert cqt.check_tables(text)[2] == []


def test_pipe_inside_backticks_still_counts() -> None:
    # GFM：表格里的竖线即使在代码跨度内也必须转义——反引号不是保护罩
    text = HEADER + "| Q-1 | a | b | `来源|日期|done` | d | 2026-12-01 | done |\n"
    assert cqt.check_tables(text)[2][0].delta == 2


def test_escaped_backslash_then_pipe_is_a_delimiter() -> None:
    # ``\\|`` = 字面反斜杠 + 真分隔符（r3 R3-M2）：首版把它当转义竖线漏计 → 真多格行放行
    text = TWO_COL_GOOD + "\n" + "| a | b |\n|---|---|\n| x \\\\| y | z |\n"
    issues = cqt.check_tables(text)[2]
    assert [i.delta for i in issues if isinstance(i, cqt.RowIssue)] == [1]


def test_double_tail_row_is_flagged() -> None:
    # L356 形态：行尾被追加第二组「来源 | 日期 | done」→ 10 格 vs 表头 7 格
    assert cqt.check_tables(HEADER + REC_DOUBLE_TAIL)[2][0].delta == 3


def test_row_with_fewer_cells_is_flagged_as_padded() -> None:
    issue = cqt.check_tables(HEADER + "| Q-1 | a | b |\n")[2][0]
    assert issue.delta == -4
    assert "少了 4 格，渲染补空" in issue.describe()


def test_trailing_pipe_may_be_omitted() -> None:
    # GFM 首尾竖线可省：省略尾竖线的 7 格行不是错列（首版按竖线数会误报少格）
    assert cqt.check_tables(HEADER + "| Q-1 | a | b | c | d | 2026-12-01 | done\n")[2] == []


def test_fenced_code_block_is_ignored() -> None:
    text = "```md\n| a | b |\n|---|---|\n| 1 |\n```\n" + HEADER + OK_ROW
    assert cqt.check_tables(text) == (1, 1, [])


def test_mixed_fence_chars_do_not_close_a_fence() -> None:
    # CommonMark §4.5：闭合围栏须与开启同字符——``` 块内的 ~~~ 行是内容，后表照渲染
    text = TWO_COL_GOOD + "\n```text\ncode\n~~~\nmore code\n```\n\n" + TWO_COL_BROKEN
    tables, _, issues = cqt.check_tables(text)
    assert tables == 2
    assert [i.delta for i in issues] == [1]


def test_shorter_closing_fence_does_not_close() -> None:
    # 闭合围栏须不短于开启围栏：```` 开、``` 是内容、```` 才闭合
    text = TWO_COL_GOOD + "\n````text\ncode\n```\nmore code\n````\n\n" + TWO_COL_BROKEN
    tables, _, issues = cqt.check_tables(text)
    assert tables == 2
    assert [i.delta for i in issues] == [1]


def test_unclosed_fence_is_named_not_silently_exempt() -> None:
    # 未闭合围栏吃到文件尾——其后无表格可言，但脚本不能报 OK
    result = cqt.scan("```md\n| a |\n| b |\n", Path("doc.md"))
    assert (result.tables, result.rows, result.records) == (0, 0, 0)
    issue = result.issues[0]
    assert isinstance(issue, cqt.FenceIssue)
    assert (issue.line, issue.unchecked) == (1, 2)
    assert "doc.md:1 围栏未闭合" in issue.describe()
    assert "其后 2 行未检" in issue.describe()


def test_backtick_fence_with_backtick_in_info_is_not_a_fence() -> None:
    text = "``` a`b\n" + TWO_COL_BROKEN
    tables, _, issues = cqt.check_tables(text)
    assert tables == 1
    assert [i.delta for i in issues] == [1]


def test_blockquoted_table_is_checked() -> None:
    text = "> | a | b |\n> |---|---|\n> | 1 | 2 | 3 |\n"
    tables, rows, issues = cqt.check_tables(text)
    assert (tables, rows) == (1, 1)
    assert issues[0].delta == 1


def test_multiple_tables_have_independent_headers() -> None:
    text = TWO_COL_GOOD + "\n\n" + HEADER + OK_ROW
    assert cqt.check_tables(text) == (2, 2, [])


def test_alignment_colons_and_spaces_in_separator() -> None:
    assert cqt.check_tables("| a | b |\n| :--- | ---: |\n| 1 | 2 |\n")[:2] == (1, 1)


def test_pipe_line_without_separator_is_not_a_table() -> None:
    text = "| 只是正文里的竖线 | 不是表 |\n| 也不是 | 表 |\n"
    assert cqt.check_tables(text) == (0, 0, [])


def test_table_ends_at_blank_line() -> None:
    assert cqt.check_tables(HEADER + OK_ROW + "\n| 非表行 | 少 |\n") == (1, 1, [])


def test_count_cells_model() -> None:
    assert _cells("| a | b |") == 2
    assert _cells("| a | b") == 2
    assert _cells("a | b |") == 2
    assert _cells("| a \\| b | c |") == 2
    assert _cells("| a \\\\| b |") == 2  # 反斜杠字面留在格内，竖线是分隔符
    assert _cells("|") == 0


# ---- 记录行模式（r3 R3-C1）----


def test_record_rows_outside_any_table_are_checked() -> None:
    # queue 自 11-07 起记录行之间有空行：GFM 表格模式看不见，记录行模式按 7 格校验
    text = HEADER + OK_ROW + "\n" + REC_OK + "\n| Q-20261201-02 | a | b | c | d | 2026-12-01 |\n"
    result = cqt.scan(text, Path("queue.md"), records=True)
    assert (result.tables, result.rows, result.records) == (1, 1, 2)
    issue = result.issues[0]
    assert isinstance(issue, cqt.RecordIssue)
    assert (issue.line, issue.actual) == (7, 6)
    assert "queue.md:7 记录行 6 格 ≠ 7 格（少了 1 格，渲染补空）" == issue.describe()


def test_record_double_tail_outside_table_is_caught() -> None:
    # r3 复坏实验的测试版：L356 在识别区外被追加尾巴，首版 rc=0
    result = cqt.scan("\n\n" + REC_DOUBLE_TAIL, Path("queue.md"), records=True)
    assert (result.tables, result.records) == (0, 1)
    assert result.issues[0].actual == 10


def test_record_row_without_trailing_pipe_is_fine() -> None:
    assert cqt.scan(REC_OK.rstrip("|"), records=True).issues == []


def test_record_rows_inside_tables_are_counted_too() -> None:
    result = cqt.scan(HEADER + REC_OK, Path("queue.md"), records=True)
    assert (result.rows, result.records, result.issues) == (1, 1, [])


def test_record_mode_ignores_fenced_examples() -> None:
    text = "```md\n" + REC_DOUBLE_TAIL + "```\n"
    assert cqt.scan(text, records=True).records == 0


def test_record_mode_requires_real_queue_id_format() -> None:
    assert cqt.scan(OK_ROW, records=True).records == 0


def test_record_mode_off_by_default_for_plain_tables() -> None:
    assert cqt.scan(REC_DOUBLE_TAIL).records == 0


# ---- CLI ----


def test_cli_default_queue_missing_exits_zero(tmp_path: Path, capsys) -> None:
    assert cqt.main(["--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "跳过" in out
    assert "（0 文件）" in out  # 跳过的文件不计入（r3 R3-M7）


def test_cli_explicit_missing_path_exits_two(tmp_path: Path, capsys) -> None:
    assert cqt.main([str(tmp_path / "nope.md")]) == 2
    assert "读不到" in capsys.readouterr().err


def test_cli_broken_file_exits_one_and_names_line(tmp_path: Path, capsys) -> None:
    bad = tmp_path / "bad.md"
    bad.write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    assert cqt.main([str(bad)]) == 1
    out = capsys.readouterr().out
    assert "bad.md:3" in out
    assert "红：1 行错列" in out


def test_cli_clean_file_exits_zero(tmp_path: Path, capsys) -> None:
    good = tmp_path / "good.md"
    good.write_text(HEADER + OK_ROW, encoding="utf-8")
    assert cqt.main([str(good)]) == 0
    assert "OK：1 表 / 1 行" in capsys.readouterr().out


def test_cli_records_flag_checks_record_rows(tmp_path: Path, capsys) -> None:
    doc = tmp_path / "notes.md"
    doc.write_text("\n" + REC_DOUBLE_TAIL, encoding="utf-8")
    assert cqt.main(["--records", str(doc)]) == 1
    out = capsys.readouterr().out
    assert "notes.md:2 记录行 10 格" in out
    assert "记录行 1" in out


def test_cli_default_queue_enables_record_mode(tmp_path: Path, capsys) -> None:
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "review-queue.md").write_text("\n" + REC_DOUBLE_TAIL, encoding="utf-8")
    assert cqt.main(["--root", str(tmp_path)]) == 1
    assert "记录行 10 格" in capsys.readouterr().out


def test_cli_directory_arg_recurses(tmp_path: Path, capsys) -> None:
    (tmp_path / "sub").mkdir()
    (tmp_path / "a.md").write_text(HEADER + OK_ROW, encoding="utf-8")
    (tmp_path / "sub" / "b.md").write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    assert cqt.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "b.md:3" in out
    assert "（2 文件）" in out


def test_cli_flushes_found_issues_before_missing_file(tmp_path: Path, capsys) -> None:
    # r3 R3-M4：多文件部分失败时先发现的错列不能丢
    bad = tmp_path / "bad.md"
    bad.write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    assert cqt.main([str(bad), str(tmp_path / "nope.md")]) == 2
    captured = capsys.readouterr()
    assert "bad.md:3" in captured.out
    assert "读不到" in captured.err


def test_cli_unclosed_fence_exits_one(tmp_path: Path, capsys) -> None:
    doc = tmp_path / "fence.md"
    doc.write_text("```md\n| a |\n", encoding="utf-8")
    assert cqt.main([str(doc)]) == 1
    out = capsys.readouterr().out
    assert "围栏未闭合" in out
    assert "红：1 处（错列 0 / 围栏未闭合 1）" in out


def test_bom_is_tolerated(tmp_path: Path) -> None:
    # 与 workspace_status.pending_queue_rows 同口径（utf-8-sig）；首表必须真被检到（r3 R3-M3）
    path = tmp_path / "bom.md"
    path.write_bytes(b"\xef\xbb\xbf" + (HEADER + BROKEN_ROW).encode("utf-8"))
    tables, rows, issues = cqt.check_file(path)
    assert (tables, rows) == (1, 1)
    assert [i.delta for i in issues] == [1]


# ---- workspace_status 接线 ----


def _queue(tmp_path: Path, text: str) -> Path:
    (tmp_path / "workspace").mkdir(exist_ok=True)
    path = tmp_path / "workspace" / "review-queue.md"
    path.write_text(text, encoding="utf-8")
    return tmp_path


def test_status_missing_queue_is_not_an_error(tmp_path: Path) -> None:
    assert check_queue_table_columns(tmp_path) == {
        "ok": True, "missing": True, "tables": 0, "rows": 0, "records": 0, "issues": [],
    }


def test_status_broken_queue_row_is_reported_with_location(tmp_path: Path) -> None:
    result = check_queue_table_columns(_queue(tmp_path, HEADER + BROKEN_ROW))
    assert result["ok"] is False
    assert result["missing"] is False
    assert (result["tables"], result["rows"], result["records"]) == (1, 1, 0)
    assert "review-queue.md:3" in result["issues"][0]


def test_status_clean_queue_is_ok(tmp_path: Path) -> None:
    result = check_queue_table_columns(_queue(tmp_path, HEADER + REC_OK))
    assert result["ok"] is True
    assert (result["tables"], result["rows"], result["records"], result["issues"]) == (1, 1, 1, [])


def test_status_record_row_outside_table_is_reported(tmp_path: Path) -> None:
    # r3 R3-C1：记录行在 GFM 表格之外，体检行必须看得见
    result = check_queue_table_columns(_queue(tmp_path, HEADER + OK_ROW + "\n" + REC_DOUBLE_TAIL))
    assert result["ok"] is False
    assert result["records"] == 1
    assert "记录行 10 格" in result["issues"][0]


def test_collect_status_recommendation_truncates_and_counts(tmp_path: Path) -> None:
    # r3 R3-M1：建议句只列前 4 处、其余以「等共 N 行」计数——首版零锁
    broken = "".join(
        f"| Q-20261201-{n:02d} | a | b | c | d | 2026-12-01 | p | x | 2026-12-01 | done |\n"
        for n in range(1, 7)
    )
    status = collect_status(_queue(tmp_path, HEADER + OK_ROW + "\n" + broken))
    rec = [r for r in status["recommendations"] if r.startswith("queue 表格错列——")]
    assert len(rec) == 1
    assert "review-queue.md:5" in rec[0] and "review-queue.md:8" in rec[0]
    assert "review-queue.md:9" not in rec[0]
    assert "等共 2 行" in rec[0]
    assert "记录行 6 条中 6 处" in rec[0]
    assert status["queue_table_columns"]["records"] == 6


def test_render_text_shows_record_counts_and_state(tmp_path: Path) -> None:
    status = collect_status(_queue(tmp_path, HEADER + REC_OK))
    line = [ln for ln in render_text(status).splitlines() if ln.startswith("queue 表格列数：")][0]
    assert line == "queue 表格列数：OK（1 表 / 1 行 / 记录行 1 / 错列 0）"
    status = collect_status(_queue(tmp_path, "\n" + REC_DOUBLE_TAIL))
    line = [ln for ln in render_text(status).splitlines() if ln.startswith("queue 表格列数：")][0]
    assert line == "queue 表格列数：异常（0 表 / 0 行 / 记录行 1 / 错列 1）"


# ---- 真实文件契约（本地侧不存在即 skip）----


@pytest.mark.skipif(not REAL_QUEUE.is_file(), reason="queue 为 gitignored 本地侧，CI / 克隆上不存在")
def test_real_queue_records_cover_every_row_and_align() -> None:
    """记录行数必须等于 Q- 行总数（首版只断言 tables > 0，38/269 行空真——r3 R3-C1）。"""
    result = cqt.scan_file(REAL_QUEUE)
    total = len(re.findall(r"^\|\s*Q-\d{8}-\d{2}", REAL_QUEUE.read_text(encoding="utf-8-sig"), re.M))
    assert result.records == total
    assert result.issues == [], "\n".join(issue.describe() for issue in result.issues)


@pytest.mark.parametrize("rel", ENTRYPOINT_DOCS)
def test_entrypoint_doc_tables_align(rel: str) -> None:
    """入口文档四处同源行 + DATA-SOURCES 的表格列数（裸竖线字面形态的机械网）。"""
    assert cqt.check_file(REPO_ROOT / rel)[2] == [], rel
