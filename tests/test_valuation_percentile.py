"""valuation_percentile 测试：估值分位「滚动 N 年窗」口径锁（2026-12-05 max 评审 I-12 修根）。

首案：同一张方法卡两种「3 年窗」并存——当日深研用「自 N−3 年年初起」（≈3.9 年），
卡内既有样本（伊利/美的）用「滚动 N 年」。这里把「N 年窗 = trade_date ≥ as_of − N 自然年」
「分位 = (s <= 当前值).mean() 含当日」「窗不足 → None 不估算」逐条钉死。
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

from _test_paths import REPO_ROOT

SCRIPTS = REPO_ROOT / "tools" / "daily-watch" / "scripts"
sys.path.insert(0, str(SCRIPTS))

_SPEC = importlib.util.spec_from_file_location("valuation_percentile", SCRIPTS / "valuation_percentile.py")
assert _SPEC and _SPEC.loader
VP = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(VP)


def _rows(dates: list[str], pe: list[float]) -> list[dict]:
    return [
        {"ts_code": "000000.SZ", "trade_date": day, "close": 100.0, "total_mv": 10000.0, "pb": p + 1, "pe_ttm": p}
        for day, p in zip(dates, pe)
    ]


class PercentileTests(unittest.TestCase):
    def test_rolling_window_excludes_rows_older_than_n_years(self) -> None:
        dates = ["2020-06-01", "2023-12-04", "2024-06-01", "2025-12-04", "2026-12-04"]
        pe = [10.0, 60.0, 70.0, 80.0, 40.0]  # 3 年滚动窗 = 2023-12-04 起：{60,70,80,40}
        snap = VP.percentile_snap(_rows(dates, pe), windows=(3, 5))
        item = snap["fields"]["pe_ttm"]
        self.assertEqual(item["last"], 40.0)
        # 全史：<=40 的有 10.0 与 40.0 自身（含当日）→ 2/5
        self.assertAlmostEqual(item["full"]["pct"], 2 / 5)
        self.assertEqual(item["full"]["bars"], 5)
        win3 = item["windows"][3]
        self.assertEqual(win3["start_date"], "2023-12-04")  # 2026-12-04 减 3 整年，同日含
        self.assertEqual(win3["bars"], 4)
        self.assertAlmostEqual(win3["pct"], 1 / 4)  # 窗内 <=40 只有 40 自己
        win5 = item["windows"][5]
        self.assertEqual(win5["start_date"], "2021-12-04")
        self.assertEqual(win5["bars"], 4)  # 2020-06-01 在窗外

    def test_year_start_anchor_is_not_the_implementation(self) -> None:
        # I-12 形态锁：窗起点随 as_of 滚动，不是「N 年前年初起」（20230103 式）
        dates = ["2023-01-03", "2024-03-01", "2026-12-04"]
        snap = VP.percentile_snap(_rows(dates, [50.0, 60.0, 40.0]), windows=(3,))
        win = snap["fields"]["pe_ttm"]["windows"][3]
        self.assertEqual(win["start_date"], "2023-12-04")
        self.assertEqual(win["bars"], 2)  # 2023-01-03 在窗外；2024-03-01 与 2026-12-04 在窗内

    def test_feb29_shifts_to_feb28(self) -> None:
        dates = ["2022-02-25", "2022-02-28", "2023-06-01", "2024-02-28", "2024-02-29"]
        snap = VP.percentile_snap(_rows(dates, [10.0, 20.0, 30.0, 40.0, 50.0]), windows=(2,))
        win = snap["fields"]["pe_ttm"]["windows"][2]
        self.assertEqual(win["start_date"], "2022-02-28")  # 2024-02-29 减 2 年不存在 → 2/28
        self.assertEqual(win["bars"], 4)  # 2022-02-25 在窗外

    def test_empty_series_and_partial_window_flag(self) -> None:
        self.assertIsNone(VP.percentile_snap([], windows=(3,))["as_of"])
        # 上市晚：5 年滚动窗起点早于序列首日 → partial 标注，禁止当满窗转引
        snap = VP.percentile_snap(_rows(["2025-06-02", "2026-12-04"], [10.0, 20.0]), windows=(5,))
        win = snap["fields"]["pe_ttm"]["windows"][5]
        self.assertTrue(win["partial"])
        self.assertEqual(win["bars"], 2)
        snap3 = VP.percentile_snap(_rows(["2023-01-03", "2025-06-02", "2026-12-04"], [10.0, 20.0, 30.0]), windows=(3,))
        self.assertFalse(snap3["fields"]["pe_ttm"]["windows"][3]["partial"])  # 首根早于窗起点 → 满窗

    def test_as_of_truncates(self) -> None:
        rows = _rows(["2024-01-02", "2025-01-02", "2026-01-02"], [10.0, 20.0, 30.0])
        cut = VP.percentile_snap(rows, windows=(3,), as_of="2025-06-30")
        self.assertEqual(cut["as_of"], "2025-01-02")
        self.assertEqual(cut["fields"]["pe_ttm"]["last"], 20.0)
        self.assertIsNone(VP.percentile_snap(rows, windows=(3,), as_of="2020-01-01")["as_of"])

    def test_stale_last_value_carries_date_anchor(self) -> None:
        # I-1：末行该字段缺失 → last 回退最近有值日且带 last_date，不冒充 as_of 当日读数
        rows = _rows(["2026-12-03", "2026-12-04"], [40.0, 1.0])
        rows[-1]["pe_ttm"] = None  # 末行 PE 缺（pb 等其余字段仍有值）
        snap = VP.percentile_snap(rows, windows=(3,))
        item = snap["fields"]["pe_ttm"]
        self.assertEqual(item["last"], 40.0)
        self.assertEqual(item["last_date"], "2026-12-03")
        self.assertEqual(snap["as_of"], "2026-12-04")

    def test_missing_field_column_yields_none(self) -> None:
        rows = [{k: v for k, v in row.items() if k != "pb"} for row in _rows(["2026-12-04"], [10.0])]
        snap = VP.percentile_snap(rows, windows=(3,))
        self.assertIsNone(snap["fields"]["pb"]["last"])
        self.assertIsNone(snap["fields"]["pb"]["full"])


class LoadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_duplicate_dates_keep_last(self) -> None:
        path = self.root / "dup.csv"
        path.write_text(
            "ts_code,trade_date,close,total_mv,pb,pe_ttm\n"
            "000000.SZ,20261204,100.0,10000.0,11.0,10.0\n"
            "000000.SZ,20261204,100.0,10000.0,12.0,11.0\n",
            encoding="utf-8",
        )
        rows = VP.load_rows(path)
        self.assertEqual([row["pe_ttm"] for row in rows], ["11.0"])

    def test_bad_header_and_missing_file_are_errors(self) -> None:
        path = self.root / "bad.csv"
        path.write_text("date,pe\n2026-12-04,10\n", encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            VP.load_rows(path)
        self.assertIn("表头缺列", str(cm.exception.code))
        with self.assertRaises(SystemExit) as cm:
            VP.load_rows(self.root / "nope.csv")
        self.assertIn("找不到估值缓存", str(cm.exception.code))


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def test_markdown_and_json_expose_window_start(self) -> None:
        dates = ["2020-06-01", "2023-12-04", "2024-06-01", "2026-12-04"]
        self._write("market/valuation/002371.SZ.csv", _rows(dates, [10.0, 60.0, 70.0, 40.0]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = VP.main(["002371.SZ", "--data-root", str(self.root)])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("滚动 3 年", text)
        self.assertIn("2023-12-04 起，3 根", text)  # 窗起点与 bar 数可见
        self.assertIn("| 总市值 | 1.00 亿 |", text)  # total_mv 万元 → 亿
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            VP.main(["002371.SZ", "--data-root", str(self.root), "--json", "--windows", "3"])
        snap = json.loads(out.getvalue())
        self.assertEqual(snap["fields"]["pe_ttm"]["windows"]["3"]["start_date"], "2023-12-04")

    def test_markdown_anchors_stale_last_value_and_json_exposes_last_date(self) -> None:
        # I-1：陈旧最新值在 markdown 标 值@日期 + 尾部提示行；JSON 带 last_date
        dates = ["2026-12-03", "2026-12-04"]
        rows = _rows(dates, [40.0, 1.0])
        rows[-1]["pe_ttm"] = None
        self._write("market/valuation/002371.SZ.csv", rows)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = VP.main(["002371.SZ", "--data-root", str(self.root)])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("| PE (TTM) | 40.00@2026-12-03 |", text)
        self.assertIn("非截至 2026-12-04", text)
        self.assertIn("PE (TTM)@2026-12-03", text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            VP.main(["002371.SZ", "--data-root", str(self.root), "--json"])
        snap = json.loads(out.getvalue())
        self.assertEqual(snap["fields"]["pe_ttm"]["last_date"], "2026-12-03")
        self.assertEqual(snap["as_of"], "2026-12-04")

    def test_invalid_as_of_is_hard_error_and_compact_accepted(self) -> None:
        # A-M5：非法日期硬错；压缩式 YYYYMMDD 归一生效并真实截断序列
        dates = ["2026-12-03", "2026-12-04"]
        self._write("market/valuation/002371.SZ.csv", _rows(dates, [40.0, 41.0]))
        with self.assertRaises(SystemExit) as cm:
            VP.main(["002371.SZ", "--data-root", str(self.root), "--as-of", "2026-13-40"])
        self.assertIn("非法日期", str(cm.exception.code))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = VP.main(["002371.SZ", "--data-root", str(self.root), "--as-of", "20261203"])
        self.assertEqual(code, 0)
        self.assertIn("截至 2026-12-03", out.getvalue())  # 12-04 行被滤掉

    def _write(self, rel: str, rows: list[dict]) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        header = "ts_code,trade_date,close,total_mv,pb,pe_ttm"
        body = "\n".join(
            f"{r['ts_code']},{r['trade_date']},{r['close']},{r['total_mv']},{r['pb']},{r['pe_ttm']}" for r in rows
        )
        path.write_text(header + "\n" + body + "\n", encoding="utf-8")

    def test_missing_cache_is_an_error(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            VP.main(["999999.SZ", "--data-root", str(self.root)])
        self.assertIn("找不到估值缓存", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
