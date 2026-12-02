"""check_queue_tables 测试（Q-20261201-05 修根：queue 表格列数机械网；r3 R3-C1/I1 补强）。

背景：裸竖线 11-28 字面 / 11-29 换位 L356 / 12-01 再换位 L352 三连发，且 L356 被
在行尾追加第二组「来源 | 日期 | done」——GFM 对多余单元格直接丢弃，done 格两天
不渲染；workspace_status.pending_queue_rows 按竖线取末格判 pending，行被切开后
pending 行会静默掉出计数。本文件锁：按格计数（转义不计、反引号内照计、``\\\\|`` 计、
首尾竖线可省）、多 / 少格两向、围栏按 CommonMark（同字符 + 长度 ≥ 开启才闭合、
未闭合点名）、引用块内表格、**记录行模式**（queue 记录行间有空行、按 GFM 多数不是
表格——r3 R3-C1：首版只看得到 38/269 行、27 行现行错列全在网外仍报 OK），CLI 退出码
与目录递归，以及真实 queue（记录行数 == Q- 行总数，不再空真）/ 入口文档对齐。
2026-12-02 max 评审补锁（R4-M1 / M3 / M5 / M6）：记录行前缀形态与三位流水号、覆盖自证
（宽口径首格含 Q 号的行数 == 记录行数，不等即点名）、同线不重复计数、不可读目录点名
rc=2、读失败路径的冲刷。
"""

from __future__ import annotations

import os
import re
import stat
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


def test_record_row_prefix_forms_are_checked() -> None:
    # 2026-12-02 max 评审 R4-M1：首版只认 `| Q-…` 字面——加粗 / 反引号 / 省略首竖线 /
    # 列表 / 引用前缀 / 三位流水号全部逃网（records=0 零检）
    ok_cells = " | a | b | c | d | 2026-12-01 | done |"
    short_cells = " | a | b | c | d | done |"
    forms = [
        "| **Q-20261202-01**",
        "| `Q-20261202-02`",
        "Q-20261202-03",      # 省略首竖线
        "- | Q-20261202-04",  # 列表前缀
        "> | Q-20261202-05",  # 引用块
        "| Q-20261202-006",   # 三位流水号
    ]
    for form in forms:
        result = cqt.scan(form + ok_cells, records=True)
        assert (result.records, result.issues) == (1, []), form
        broken = cqt.scan(form + short_cells, records=True)
        assert [type(i).__name__ for i in broken.issues] == ["RecordIssue"], form
        assert broken.issues[0].actual == 6, form


def test_record_id_followed_by_letter_is_not_a_record_row() -> None:
    # 编号后接字母不是记录行（否定前瞻）；宽口径仍看见它 → 覆盖不全点名
    result = cqt.scan("| Q-20261202-01a | x | y |", records=True)
    assert (result.records, result.q_rows) == (0, 1)
    assert isinstance(result.issues[0], cqt.CoverageIssue)
    assert result.issues[0].missed == (1,)


def test_coverage_issue_names_rows_record_mode_misses() -> None:
    # 覆盖自证：编号前有标签前缀——首格含 Q 号但窄口径不认 → 点名行号，不等式进 issues
    # （REC_OK 自带尾换行，再加一个 "\n" → 空行 L2、前缀行 L3）
    text = REC_OK + "\n| 【待办】Q-20261202-02 | a | b | c | d | 2026-12-01 | done |"
    result = cqt.scan(text, Path("queue.md"), records=True)
    assert (result.records, result.q_rows) == (1, 2)
    issue = result.issues[0]
    assert isinstance(issue, cqt.CoverageIssue) and issue.missed == (3,)
    assert ("queue.md: 记录行覆盖不全——首格含 Q 号的竖线行 2 行，记录行模式只认出 1 行；未识别：L3"
            in issue.describe())


def test_in_table_record_row_is_reported_once() -> None:
    # 2026-12-02 max 评审 R4-M6：表头即 7 格时同一条坏行只记一条（首版 RowIssue +
    # RecordIssue → 汇总「红：2 行错列（1 表 / 1 行…）」）
    text = HEADER + "| Q-20261201-03 | a | b | c | d | 2026-12-01 | pending | x |\n"
    result = cqt.scan(text, records=True)
    assert [type(i).__name__ for i in result.issues] == ["RowIssue"]
    assert cqt._summary(result.issues, 1, 1, 1, 1).startswith(f"{cqt.TAG} 红：1 行错列")
    # 表头不是 7 格时两条说的是不同事实（≠ 表头 / ≠ 7），各记一条
    six = "| 编号 | 领域 | 对象 | 内容 | 来源 | 日期 |\n|---|---|---|---|---|---|\n| Q-20261201-03 | a | b | c | d | 2026-12-01 |\n"
    result = cqt.scan(six, records=True)
    assert [type(i).__name__ for i in result.issues] == ["RecordIssue"]
    # 表头 5 格、记录行 8 格：两条说的是不同事实（≠ 表头 / ≠ 7），汇总仍按 1 行计
    five = "| 编号 | 领域 | 对象 | 内容 | 来源 |\n|---|---|---|---|---|\n"
    result = cqt.scan(five + "| Q-20261201-03 | a | b | c | d | e | f | g |\n", records=True)
    assert [type(i).__name__ for i in result.issues] == ["RowIssue", "RecordIssue"]
    assert cqt._summary(result.issues, 1, 1, 1, 1).startswith(f"{cqt.TAG} 红：1 行错列")


def test_record_prose_without_pipe_is_not_a_record_row() -> None:
    # 正文里以 Q- 号起头的列表项（无表格）不算记录行，也不触发覆盖不全
    result = cqt.scan("- Q-20261202-01 当日闭环（见上）", records=True)
    assert (result.records, result.q_rows, result.issues) == (0, 0, [])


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


def test_cli_directory_arg_only_takes_lowercase_md(tmp_path: Path, capsys) -> None:
    # 目录递归只收小写 .md（docstring 已知限制）：.txt / .MD 里的坏表不检也不计数
    (tmp_path / "a.md").write_text(HEADER + OK_ROW, encoding="utf-8")
    (tmp_path / "notes.txt").write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    (tmp_path / "UPPER.MD").write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    assert cqt.main([str(tmp_path)]) == 0
    assert "（1 文件）" in capsys.readouterr().out


def test_cli_flushes_found_issues_before_missing_file(tmp_path: Path, capsys) -> None:
    # r3 R3-M4：多文件部分失败时先发现的错列不能丢
    bad = tmp_path / "bad.md"
    bad.write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    assert cqt.main([str(bad), str(tmp_path / "nope.md")]) == 2
    captured = capsys.readouterr()
    assert "bad.md:3" in captured.out
    assert "读不到" in captured.err


def test_cli_flushes_found_issues_before_undecodable_file(tmp_path: Path, capsys) -> None:
    # 2026-12-02 max 评审 R4-M5：读失败路径的冲刷首版零锁（只锁了缺文件路径）
    bad = tmp_path / "bad.md"
    bad.write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    junk = tmp_path / "junk.md"
    junk.write_bytes(b"\xff\xfe\x00bad")
    assert cqt.main([str(bad), str(junk)]) == 2
    captured = capsys.readouterr()
    assert "bad.md:3" in captured.out
    assert "读失败" in captured.err and "junk.md" in captured.err


def test_cli_coverage_gap_exits_one_with_coverage_summary(tmp_path: Path, capsys) -> None:
    doc = tmp_path / "queue-like.md"
    doc.write_text(REC_OK + "\n| 【待办】Q-20261202-02 | a | b | c | d | 2026-12-01 | done |", encoding="utf-8")
    assert cqt.main(["--records", str(doc)]) == 1
    out = capsys.readouterr().out
    assert "记录行覆盖不全" in out
    assert "红：1 处（错列 0 / 记录行覆盖不全 1）" in out


def test_cli_unreadable_directory_is_named_and_exits_two(tmp_path: Path, capsys, monkeypatch) -> None:
    # 2026-12-02 max 评审 R4-M3：pathlib.rglob 吞 PermissionError → 首版「OK：0 文件」rc=0。
    # 这里用 os.walk 的 onerror 回调确定性复现（root / Windows 上 chmod 000 不生效，见下一例）
    good = tmp_path / "a.md"
    good.write_text(HEADER + OK_ROW, encoding="utf-8")
    (tmp_path / "locked").mkdir()
    real_walk = os.walk

    def fake_walk(top, onerror=None, **kwargs):
        if Path(top) == tmp_path / "locked" or Path(top) == tmp_path:
            onerror(PermissionError(13, "Permission denied", str(tmp_path / "locked" / "inner")))
            return iter([])
        return real_walk(top, onerror=onerror, **kwargs)

    monkeypatch.setattr(cqt.os, "walk", fake_walk)
    assert cqt.main([str(tmp_path)]) == 2
    captured = capsys.readouterr()
    assert "读不到目录" in captured.err and "locked" in captured.err
    assert "OK" not in captured.out  # 不可读目录在场时不得报 OK


@pytest.mark.skipif(os.name == "nt" or (hasattr(os, "geteuid") and os.geteuid() == 0),
                    reason="chmod 000 在 Windows / root 下不生效")
def test_cli_real_unreadable_directory_exits_two(tmp_path: Path, capsys) -> None:
    locked = tmp_path / "locked"
    (locked / "inner").mkdir(parents=True)
    (locked / "inner" / "x.md").write_text(HEADER + OK_ROW, encoding="utf-8")
    os.chmod(locked, 0)
    try:
        # 父目录可读、子目录不可读：首版静默跳过并报 OK（rglob 吞 PermissionError）
        assert cqt.main([str(tmp_path)]) == 2
        assert "读不到目录" in capsys.readouterr().err
        # 显式点名的目录自身不可读：首版「OK：0 表 / 0 行（0 文件）全部对齐」rc=0
        assert cqt.main([str(locked)]) == 2
        assert "读不到目录" in capsys.readouterr().err
    finally:
        os.chmod(locked, stat.S_IRWXU)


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
        "ok": True, "missing": True, "tables": 0, "rows": 0, "records": 0, "q_rows": 0, "issues": [],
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
    assert "记录行 6/6 条中 6 处" in rec[0]
    assert status["queue_table_columns"]["records"] == 6
    assert status["queue_table_columns"]["q_rows"] == 6


def test_render_text_shows_record_counts_and_state(tmp_path: Path) -> None:
    status = collect_status(_queue(tmp_path, HEADER + REC_OK))
    line = [ln for ln in render_text(status).splitlines() if ln.startswith("queue 表格列数：")][0]
    assert line == "queue 表格列数：OK（1 表 / 1 行 / 记录行 1/1 / 问题 0）"
    status = collect_status(_queue(tmp_path, "\n" + REC_DOUBLE_TAIL))
    line = [ln for ln in render_text(status).splitlines() if ln.startswith("queue 表格列数：")][0]
    assert line == "queue 表格列数：异常（0 表 / 0 行 / 记录行 1/1 / 问题 1）"


def test_status_reports_record_coverage_gap(tmp_path: Path) -> None:
    # 2026-12-02 max 评审 R4-M1：覆盖自证进体检行——宽口径看见、窄口径没看见的行
    status = collect_status(_queue(tmp_path, REC_OK + "\n| 【待办】Q-20261202-02 | a | b | c | d | 2026-12-01 | done |"))
    result = status["queue_table_columns"]
    assert (result["ok"], result["records"], result["q_rows"]) == (False, 1, 2)
    assert "记录行覆盖不全" in result["issues"][0]
    line = [ln for ln in render_text(status).splitlines() if ln.startswith("queue 表格列数：")][0]
    assert "异常（0 表 / 0 行 / 记录行 1/2 / 问题 1）" in line


# ---- 真实文件契约（本地侧不存在即 skip）----


def _first_cell_q_rows(text: str) -> int:
    """测试侧独立口径（split 构造，不借被测正则——2026-12-02 max 评审 R4-M1：首版 total
    正则与实现同构，前缀形态漂移时两侧同盲、断言恒真）：竖线起头的行，首格含 Q-YYYYMMDD-NN。"""
    count = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        first_cell = stripped[1:].split("|", 1)[0]
        if re.search(r"Q-\d{8}-\d{2,}(?![0-9])", first_cell):
            count += 1
    return count


@pytest.mark.skipif(not REAL_QUEUE.is_file(), reason="queue 为 gitignored 本地侧，CI / 克隆上不存在")
def test_real_queue_records_cover_every_row_and_align() -> None:
    """记录行数必须等于 Q- 行总数（首版只断言 tables > 0，38/269 行空真——r3 R3-C1）。

    总数用测试侧独立口径数，并与脚本自带的宽口径 ``q_rows`` 三方一致（覆盖自证）。"""
    result = cqt.scan_file(REAL_QUEUE)
    total = _first_cell_q_rows(REAL_QUEUE.read_text(encoding="utf-8-sig"))
    assert total > 0
    assert result.records == total == result.q_rows
    assert result.issues == [], "\n".join(issue.describe() for issue in result.issues)


@pytest.mark.parametrize("rel", ENTRYPOINT_DOCS)
def test_entrypoint_doc_tables_align(rel: str) -> None:
    """入口文档四处同源行 + DATA-SOURCES 的表格列数（裸竖线字面形态的机械网）。"""
    assert cqt.check_file(REPO_ROOT / rel)[2] == [], rel
