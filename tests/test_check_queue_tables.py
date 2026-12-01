"""check_queue_tables 测试（Q-20261201-05 修根：queue 表格列数机械网）。

背景：裸竖线 11-28 字面 / 11-29 换位 L356 / 12-01 再换位 L352 三连发，且 L356 被
在行尾追加第二组「来源 | 日期 | done」——GFM 对多余单元格直接丢弃，done 格两天
不渲染；workspace_status.pending_queue_rows 按竖线取末格判 pending，行被切开后
pending 行会静默掉出计数。本文件锁：未转义竖线计数、转义不计、反引号内照计、
多 / 少格两向、围栏代码块豁免、多表独立表头、CLI 退出码，以及真实 queue /
入口文档列数对齐（本地侧文件不存在即 skip；入口文档全库首跑曾抓出 5 行）。
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_SCRIPT_DIR = Path(__file__).resolve().parent.parent / "system" / "scripts"
if str(_SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPT_DIR))

import check_queue_tables as cqt  # noqa: E402
from workspace_status import check_queue_table_columns  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[1]
REAL_QUEUE = REPO_ROOT / "workspace" / "review-queue.md"
ENTRYPOINT_DOCS = (
    "AGENTS.md",
    "CLAUDE.md",
    "DATA-SOURCES.md",
    "system/templates/AGENTS.md",
    "system/templates/CLAUDE.md",
)

HEADER = "| 编号 | 领域 | 对象 | 内容 | 来源 | 日期 | 状态 |\n|---|---|---|---|---|---|---|\n"
OK_ROW = "| Q-1 | a | b | c | d | 2026-12-01 | pending |\n"
BROKEN_ROW = "| Q-1 | a | b | x|y | d | 2026-12-01 | done |\n"


# ---- 纯函数 check_tables ----


def test_clean_table_has_no_issues() -> None:
    assert cqt.check_tables(HEADER + OK_ROW) == (1, 1, [])


def test_unescaped_pipe_in_cell_is_flagged_with_line_numbers() -> None:
    text = HEADER + "| Q-1 | a | b | 477 日 |Δ| P95 | d | 2026-12-01 | done |\n"
    tables, rows, issues = cqt.check_tables(text, Path("queue.md"))
    assert (tables, rows) == (1, 1)
    issue = issues[0]
    assert (issue.line, issue.header_line, issue.expected, issue.actual) == (3, 1, 8, 10)
    assert issue.delta == 2
    msg = issue.describe()
    assert "queue.md:3" in msg
    assert "竖线 10 ≠ 表头 8" in msg
    assert "多出 2 格" in msg
    assert "渲染丢弃尾部单元格" in msg


def test_escaped_pipe_is_not_counted() -> None:
    text = HEADER + "| Q-1 | a | b | 477 日 \\|Δ\\| P95 | d | 2026-12-01 | done |\n"
    assert cqt.check_tables(text)[2] == []


def test_pipe_inside_backticks_still_counts() -> None:
    # GFM：表格里的竖线即使在代码跨度内也必须转义——反引号不是保护罩
    text = HEADER + "| Q-1 | a | b | `来源|日期|done` | d | 2026-12-01 | done |\n"
    assert cqt.check_tables(text)[2][0].delta == 2


def test_double_tail_row_is_flagged() -> None:
    # L356 形态：行尾被追加第二组「来源 | 日期 | done」→ 10 格 vs 表头 7 格
    text = HEADER + "| Q-1 | a | b | c | d | 2026-12-01 | pending；批注 | d | 2026-12-01 | done |\n"
    assert cqt.check_tables(text)[2][0].delta == 3


def test_row_with_fewer_cells_is_flagged_as_padded() -> None:
    issue = cqt.check_tables(HEADER + "| Q-1 | a | b |\n")[2][0]
    assert issue.delta == -4
    assert "少了 4 格，渲染补空" in issue.describe()


def test_fenced_code_block_is_ignored() -> None:
    text = "```md\n| a | b |\n|---|---|\n| 1 |\n```\n" + HEADER + OK_ROW
    assert cqt.check_tables(text) == (1, 1, [])


def test_multiple_tables_have_independent_headers() -> None:
    text = "| a | b |\n|---|---|\n| 1 | 2 |\n\n" + HEADER + OK_ROW
    assert cqt.check_tables(text) == (2, 2, [])


def test_alignment_colons_and_spaces_in_separator() -> None:
    text = "| a | b |\n| :--- | ---: |\n| 1 | 2 |\n"
    assert cqt.check_tables(text)[:2] == (1, 1)


def test_pipe_line_without_separator_is_not_a_table() -> None:
    text = "| 只是正文里的竖线 | 不是表 |\n| 也不是 | 表 |\n"
    assert cqt.check_tables(text) == (0, 0, [])


def test_table_ends_at_blank_line() -> None:
    text = HEADER + OK_ROW + "\n| 非表行 | 少 |\n"
    assert cqt.check_tables(text) == (1, 1, [])


# ---- CLI ----


def test_cli_default_queue_missing_exits_zero(tmp_path: Path, capsys) -> None:
    assert cqt.main(["--root", str(tmp_path)]) == 0
    assert "跳过" in capsys.readouterr().out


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


def test_bom_is_tolerated(tmp_path: Path) -> None:
    # 与 workspace_status.pending_queue_rows 同口径（utf-8-sig）
    path = tmp_path / "bom.md"
    path.write_bytes(b"\xef\xbb\xbf" + (HEADER + OK_ROW).encode("utf-8"))
    assert cqt.check_file(path)[2] == []


# ---- workspace_status 接线 ----


def test_status_missing_queue_is_not_an_error(tmp_path: Path) -> None:
    assert check_queue_table_columns(tmp_path) == {
        "ok": True, "missing": True, "tables": 0, "rows": 0, "issues": [],
    }


def test_status_broken_queue_row_is_reported_with_location(tmp_path: Path) -> None:
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "review-queue.md").write_text(HEADER + BROKEN_ROW, encoding="utf-8")
    result = check_queue_table_columns(tmp_path)
    assert result["ok"] is False
    assert result["missing"] is False
    assert (result["tables"], result["rows"]) == (1, 1)
    assert "review-queue.md:3" in result["issues"][0]


def test_status_clean_queue_is_ok(tmp_path: Path) -> None:
    (tmp_path / "workspace").mkdir()
    (tmp_path / "workspace" / "review-queue.md").write_text(HEADER + OK_ROW, encoding="utf-8")
    result = check_queue_table_columns(tmp_path)
    assert result["ok"] is True
    assert (result["tables"], result["rows"], result["issues"]) == (1, 1, [])


# ---- 真实文件契约（本地侧不存在即 skip）----


@pytest.mark.skipif(not REAL_QUEUE.is_file(), reason="queue 为 gitignored 本地侧，CI / 克隆上不存在")
def test_real_queue_tables_align() -> None:
    tables, rows, issues = cqt.check_file(REAL_QUEUE)
    assert tables > 0
    assert issues == [], "\n".join(issue.describe() for issue in issues)


@pytest.mark.parametrize("rel", ENTRYPOINT_DOCS)
def test_entrypoint_doc_tables_align(rel: str) -> None:
    """入口文档四处同源行 + DATA-SOURCES 的表格列数（裸竖线字面形态的机械网）。"""
    assert cqt.check_file(REPO_ROOT / rel)[2] == [], rel
