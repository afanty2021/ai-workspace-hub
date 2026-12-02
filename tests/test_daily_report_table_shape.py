"""日报表格行形状锁（2026-12-01 max 评审 r3 R3-I2 → 2026-12-02 max 评审 R4-I1 扩面）。

`render_earnings_sections` 的空态 / 关闭态行是硬编码字面：首版「本周待披露」空态与
模块关闭态都只写了 4 格，对 5 列表头少一格——GFM 静默补空，2026-11-05 起 15 份
日报复现且写入方零自检。r3 修复波只锁了财报两表三态；R4-I1 查出其余表的数据驱动格
（股票名 / 假设标题 / 来源名）带竖线同样产错列行、生产渲染路径无运行期断言。本文件
三层锁：①数据驱动格转义（`table_cell` / `table_row`）；②全部生成表在带竖线 / 换行
夹具下逐行矩形；③`check_table_shapes` 运行期自检能点名错列、放过合法形态，并在
`build_report` 收尾真实执行（点名不 abort）。不依赖输出目录（output/ 是 gitignored）。
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

_SCRIPTS = Path(__file__).resolve().parents[1] / "tools" / "daily-watch" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import generate_daily_report as gdr  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = REPO_ROOT / "tools" / "daily-watch" / "templates" / "daily-watchlist-report-template.md"

# 测试侧独立口径的格计数（不借被测实现的 _table_cells，防同构盲区）：
# 未转义竖线 = 前面不是反斜杠，或前面是偶数个反斜杠
_UNESCAPED_PIPE = re.compile(r"(?<!\\)(?:\\\\)*\|")

_SAMPLE = [
    {"ticker": "600276.SH", "name": "恒瑞医药", "source": "eastmoney-disclosure",
     "reportTypeName": "2026年 三季报", "reportDate": "2026-09-30",
     "appointDate": "2026-11-20", "actualDate": None, "daysUntil": 15},
    {"ticker": "300476.SZ", "name": "胜宏科技", "source": "eastmoney-disclosure",
     "reportTypeName": "2026年 三季报", "reportDate": "2026-09-30",
     "appointDate": "2026-10-30", "actualDate": "2026-10-29"},
]

# R4-I1 字面缺陷夹具：数据驱动格带竖线 / 换行
_PIPE_NAME = "带|名字"
_PIPE_TITLE = "标题|带竖线\n换行"
_PIPE_SOURCE = "来源|甲"


def _cells(line: str) -> list[str]:
    stripped = line.strip()
    parts = _UNESCAPED_PIPE.split(stripped)
    if stripped.startswith("|"):
        parts = parts[1:]
    if parts and parts[-1] == "":
        parts = parts[:-1]
    return parts


def _assert_rectangular(case: unittest.TestCase, text: str, label: str) -> None:
    """逐表断言每行格数 == 表头格数，且运行期自检也判无问题（两口径互证）。"""
    lines = text.splitlines()
    i = 0
    tables = 0
    while i < len(lines):
        if (lines[i].lstrip().startswith("|") and i + 1 < len(lines)
                and gdr._TABLE_DELIMITER.match(lines[i + 1])):
            tables += 1
            header = len(_cells(lines[i]))
            j = i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                case.assertEqual(len(_cells(lines[j])), header,
                                 f"{label}: 行宽 ≠ 表头：{lines[j]!r}")
                j += 1
            i = j
            continue
        i += 1
    case.assertGreaterEqual(tables, 1, f"{label}: 没找到表")
    case.assertEqual(gdr.check_table_shapes(text), [], f"{label}: 运行期自检应无问题")


class EarningsTableShapeTests(unittest.TestCase):
    def test_disabled_module_rows_match_header(self) -> None:
        _assert_rectangular(self, gdr.render_earnings_sections([], False)[0], "已披露·关闭")
        _assert_rectangular(self, gdr.render_earnings_sections([], False)[1], "待披露·关闭")

    def test_empty_state_rows_match_header(self) -> None:
        reported, upcoming = gdr.render_earnings_sections([], True, {"state": "ok"})
        _assert_rectangular(self, reported, "已披露·空")
        _assert_rectangular(self, upcoming, "待披露·空")

    def test_populated_rows_match_header(self) -> None:
        reported, upcoming = gdr.render_earnings_sections(_SAMPLE, True, {"state": "ok"})
        _assert_rectangular(self, reported, "已披露·有数据")
        _assert_rectangular(self, upcoming, "待披露·有数据")
        self.assertIn("恒瑞医药", upcoming)
        self.assertIn("胜宏科技", reported)

    def test_empty_state_upcoming_row_has_five_cells(self) -> None:
        # 首版缺陷字面：`| 暂无 | N/A | N/A | N/A |`（4 格）
        _, upcoming = gdr.render_earnings_sections([], True, {"state": "ok"})
        empty_row = [ln for ln in upcoming.splitlines() if "暂无" in ln][0]
        self.assertEqual(len(_cells(empty_row)), 5)
        self.assertIn("暂无", _cells(empty_row)[0])


class TableCellEscapeTests(unittest.TestCase):
    def test_table_cell_escapes_pipe_and_folds_newlines(self) -> None:
        self.assertEqual(gdr.table_cell("a|b\nc\r\nd\u2028e"), "a\\|b c d e")

    def test_table_cell_none_and_empty_stay_empty(self) -> None:
        self.assertEqual(gdr.table_cell(None), "")
        self.assertEqual(gdr.table_cell(""), "")

    def test_table_row_wraps_every_cell(self) -> None:
        self.assertEqual(gdr.table_row(["x|y", 1, None]), "| x\\|y | 1 |  |")

    def test_already_escaped_pipe_is_left_alone(self) -> None:
        # A-M1（2026-12-02 晚场 max 评审）：上游已转义的 `\|` 不得二次转义——
        # 旧 replace 产出「双反斜杠+竖线」= GFM 字面反斜杠 + 分隔符，一格劈两格。
        self.assertEqual(gdr.table_cell("a\\|b"), "a\\|b")

    def test_double_backslash_pipe_becomes_escaped_literal(self) -> None:
        # 偶数个反斜杠后的竖线仍是分隔符：补成奇数个，渲染为「反斜杠 + 字面竖线」。
        self.assertEqual(gdr.table_cell("C:\\\\|x"), "C:\\\\\\|x")

    def test_table_cell_is_idempotent(self) -> None:
        for raw in ("x|y", "a\\|b", "C:\\\\|x", "plain", ""):
            once = gdr.table_cell(raw)
            self.assertEqual(gdr.table_cell(once), once, raw)

    def test_row_with_escaped_pipe_stays_rectangular(self) -> None:
        # 两口径互证：测试侧独立数格 == 2，且运行期自检不点名（旧实现在此报 3 格 ≠ 2 格）。
        row = gdr.table_row(["x\\|y", 1])
        self.assertEqual(len(_cells(row)), 2)
        text = "| a | b |\n|---|---|\n" + row + "\n" + gdr.table_row(["p\\\\|q", 2]) + "\n"
        self.assertEqual(gdr.check_table_shapes(text), [])


class AllTablesRectangularWithPipeFixturesTests(unittest.TestCase):
    """R4-I1：全部生成表在带竖线 / 换行夹具下逐行矩形——首版只有财报两表有锁。"""

    def test_key_movers_name_and_category_with_pipe(self) -> None:
        text = gdr.render_key_movers(
            [{"ticker": "600276.SH", "name": _PIPE_NAME, "changesPercentage": 1.2,
              "category": "分类|x"}],
            {"600276.SH": {"5d": "+1|2%", "20d": "—"}},
        )
        _assert_rectangular(self, text, "key_movers")
        self.assertIn("带\\|名字", text)

    def test_other_movers_name_with_pipe(self) -> None:
        text = gdr.render_other_movers(
            [{"ticker": "600276.SH", "name": _PIPE_NAME, "changesPercentage": 1.2}]
        )
        _assert_rectangular(self, text, "other_movers")

    def test_cross_asset_name_and_derived_rows(self) -> None:
        quotes = [
            {"ticker": "^SOX", "name": "费城|半导体", "market": "INDEX", "price": 1.0,
             "changesPercentage": 2.0},
            {"ticker": "HG00Y", "name": "COMEX|铜", "market": "CMDTY", "price": 629.0,
             "changesPercentage": 0.1},
            {"ticker": "HG=F", "name": "伦敦|铜", "market": "CMDTY", "price": 13755.5,
             "changesPercentage": 0.2},
            {"ticker": "XAUUSD=X", "name": "伦敦|金", "market": "CMDTY", "price": 4000.0,
             "changesPercentage": 0.3},
        ]
        _assert_rectangular(self, gdr.render_cross_asset_table(quotes), "cross_asset")

    def test_market_overview_status_with_pipe(self) -> None:
        macro = {"VIX": {"price": 15.0, "change_pct": -1.2, "status": "Panic|x"}}
        table, _ = gdr.render_market_overview({"macro": macro, "sentiment": "ok"}, True)
        _assert_rectangular(self, table, "market_overview")

    def test_earnings_rows_with_pipe_names(self) -> None:
        earnings = [
            {"ticker": "600276.SH", "name": _PIPE_NAME, "source": "eastmoney-disclosure",
             "reportTypeName": "三季报|2026", "reportDate": "2026-09-30",
             "appointDate": "2026-11-20", "actualDate": None, "daysUntil": 3},
            {"ticker": "AAPL", "name": "Apple|Inc", "source": "fmp", "date": "2026-12-03",
             "eps": 1.5, "epsEstimated": 1.4},
            {"ticker": "MSFT", "name": "Micro|soft", "source": "fmp", "date": "2026-12-04",
             "eps": None, "epsEstimated": 2.1},
        ]
        reported, upcoming = gdr.render_earnings_sections(earnings, True, {"state": "ok"})
        _assert_rectangular(self, reported, "已披露·带竖线")
        _assert_rectangular(self, upcoming, "待披露·带竖线")

    def test_hypothesis_title_with_pipe_and_newline(self) -> None:
        hypotheses = [{"id": "H1", "title": _PIPE_TITLE, "certainty": 50,
                       "status": "active", "tickers": ["300476.SZ"]}]
        text = gdr.build_hypothesis_section(
            hypotheses, [], {"hypothesis_tracking": {"enabled": True}}
        )
        _assert_rectangular(self, text, "hypothesis")
        self.assertIn("标题\\|带竖线 换行", text)

    def test_data_coverage_source_with_pipe(self) -> None:
        market_data = {"meta": {"quotes": {}},
                       "quotes": [{"ticker": "600276.SH", "source": _PIPE_SOURCE,
                                   "tradeDate": "2026-11-30"}]}
        text = gdr.render_data_coverage(
            market_data, {}, {"macro": False, "earnings": False, "focus_areas": False}
        )
        _assert_rectangular(self, text, "data_coverage")
        self.assertIn("来源\\|甲", text)


class CheckTableShapesTests(unittest.TestCase):
    def test_rectangular_text_has_no_issues(self) -> None:
        text = "# T\n\n| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n\n段落\n"
        self.assertEqual(gdr.check_table_shapes(text), [])

    def test_extra_and_missing_cells_are_named(self) -> None:
        text = "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n| 4 |\n"
        self.assertEqual(gdr.check_table_shapes(text), [
            "L3: 3 格 ≠ 表头 2 格（表头 L1）",
            "L4: 1 格 ≠ 表头 2 格（表头 L1）",
        ])

    def test_escaped_pipe_is_not_a_separator(self) -> None:
        text = "| a | b |\n|---|---|\n| x \\| y | `c\\|d` |\n"
        self.assertEqual(gdr.check_table_shapes(text), [])

    def test_rows_inside_code_fence_are_ignored(self) -> None:
        text = "```md\n| a | b |\n|---|---|\n| 1 |\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
        self.assertEqual(gdr.check_table_shapes(text), [])

    def test_second_table_only_is_named(self) -> None:
        text = ("| a | b |\n|---|---|\n| 1 | 2 |\n\n| a | b |\n|---|---|\n| 1 | 2 | 3 |\n")
        self.assertEqual(gdr.check_table_shapes(text), ["L7: 3 格 ≠ 表头 2 格（表头 L5）"])

    def test_info_string_line_does_not_close_a_backtick_fence(self) -> None:
        # A-M4（2026-12-02 晚场 max 评审，变异 M-A8 零锁）：围栏内带 info string 的
        # ``` 行不是闭合围栏（CommonMark）。误当闭合 → 真正的闭合行反开新围栏 →
        # 其后坏表整段被吞进围栏免检。锁：围栏后的坏表必须被点名。
        text = ("```md\n| a |\n```python\nx\n```\n\n"
                "| a | b |\n|---|---|\n| 1 | 2 | 3 |\n")
        self.assertEqual(gdr.check_table_shapes(text), ["L9: 3 格 ≠ 表头 2 格（表头 L7）"])

    def test_tilde_fence_with_info_string_same_rule(self) -> None:
        text = ("~~~md\n| a |\n~~~python\nx\n~~~\n\n"
                "| a | b |\n|---|---|\n| 1 |\n")
        self.assertEqual(gdr.check_table_shapes(text), ["L9: 1 格 ≠ 表头 2 格（表头 L7）"])


class BuildReportShapeGuardTests(unittest.TestCase):
    """build_report 收尾真实执行自检：干净夹具零问题；模板自带错列表时 stderr 点名
    且日报照常落盘（点名不 abort）。"""

    def _market_data(self) -> dict:
        return {
            "quotes": [{"ticker": "600276.SH", "name": _PIPE_NAME, "market": "CN",
                        "price": 73.0, "changesPercentage": 1.37, "source": _PIPE_SOURCE,
                        "tradeDate": "2026-11-30"}],
            "movers": [{"ticker": "600276.SH", "name": _PIPE_NAME,
                        "changesPercentage": 9.9, "category": "医药|创新"}],
            "earnings": [],
            "meta": {"earnings": {"state": "ok"}, "quotes": {}},
        }

    def test_build_report_with_pipe_fixture_is_rectangular(self) -> None:
        hypotheses = [{"id": "H1", "title": _PIPE_TITLE, "certainty": 50,
                       "status": "active", "tickers": ["600276.SH"]}]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("market_data_io.resolve_data_root", return_value=root):
                path = gdr.build_report(
                    root, {"hypothesis_tracking": {"enabled": True}},
                    TEMPLATE.read_text(encoding="utf-8"), self._market_data(), {}, hypotheses, []
                )
            text = path.read_text(encoding="utf-8")
        self.assertEqual(gdr.check_table_shapes(text), [])
        self.assertIn("带\\|名字", text)

    def test_build_report_names_bad_template_table_without_aborting(self) -> None:
        template = "# 日报\n\n{MARKET_OVERVIEW_TABLE}\n\n| a | b |\n|---|---|\n| 1 | 2 | 3 |\n"
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("market_data_io.resolve_data_root", return_value=root):
                with contextlib.redirect_stderr(stderr):
                    path = gdr.build_report(root, {}, template, {}, {}, [], [])
                self.assertTrue(path.exists())
        self.assertIn("[table-shape]", stderr.getvalue())
        # 模板 L3 的宏观占位符渲染成一行引用块 → 坏表表头 L5、坏行 L7
        self.assertIn("L7: 3 格 ≠ 表头 2 格（表头 L5）", stderr.getvalue())


class MainJsonShapeCountTests(unittest.TestCase):
    """main() 把表格形状自检读数随 JSON 出参（R4-I1 接线锁）：干净日报 0、带错列表 1；
    退出码恒 0（点名不 abort）。全部外部依赖逐个 patch，不碰网络与真实 workspace。"""

    def _run_main(self, report_text: str) -> tuple[int, dict]:
        buf = io.StringIO()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            report_path = root / "report.md"

            def fake_build_report(*_args, **_kwargs):
                report_path.write_text(report_text, encoding="utf-8")
                return report_path

            argv = sys.argv
            sys.argv = ["generate_daily_report.py"]
            try:
                with patch.object(gdr, "find_workspace_root", return_value=root), \
                        patch.object(gdr, "resolve_config_dir", return_value=root), \
                        patch.object(gdr, "load_env_file", return_value={}), \
                        patch.object(gdr, "load_config",
                                     return_value={"hypothesis_tracking": {"enabled": False}}), \
                        patch.object(gdr, "load_template", return_value="# t"), \
                        patch.object(gdr, "run_json_script", return_value={}), \
                        patch.object(gdr, "fetch_macro_or_degrade", return_value=({}, None)), \
                        patch.object(gdr, "_persist_market_data_hook"), \
                        patch.object(gdr, "build_report", side_effect=fake_build_report), \
                        contextlib.redirect_stdout(buf):
                    rc = gdr.main()
            finally:
                sys.argv = argv
        return rc, json.loads(buf.getvalue())

    def test_clean_report_reports_zero_shape_issues(self) -> None:
        rc, payload = self._run_main("| a | b |\n|---|---|\n| 1 | 2 |\n")
        self.assertEqual(rc, 0)
        self.assertEqual(payload["table_shape_issues"], 0)
        self.assertTrue(payload["report_path"].endswith("report.md"))

    def test_bad_report_reports_issue_count_without_failing(self) -> None:
        rc, payload = self._run_main("| a | b |\n|---|---|\n| 1 | 2 | 3 |\n")
        self.assertEqual(rc, 0)
        self.assertEqual(payload["table_shape_issues"], 1)


if __name__ == "__main__":
    unittest.main()
