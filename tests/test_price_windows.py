"""price_windows 测试：区间涨跌 / 年内峰谷的口径锁（2026-12-04 max 评审 I-6、I-7 修根）。

首案：胜宏 screen 把 240 根 bar 的读数标成 250D。这里把「ND 的基准是往前数第 N 根 bar」
「YTD 的基准是上一自然年最后一个交易日」「峰谷带日期、并列一并列出」逐条钉死。
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from _test_paths import REPO_ROOT

SCRIPTS = REPO_ROOT / "tools" / "daily-watch" / "scripts"
sys.path.insert(0, str(SCRIPTS))

_SPEC = importlib.util.spec_from_file_location("price_windows", SCRIPTS / "price_windows.py")
assert _SPEC and _SPEC.loader
PW = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(PW)


def _rows(count: int, start: date = date(2025, 1, 2)) -> list[dict]:
    """工作日日线，收盘 = 100 + 序号（每根涨 1 元）。"""
    rows: list[dict] = []
    day, index = start, 0
    while len(rows) < count:
        if day.weekday() < 5:
            close = 100.0 + index
            rows.append({"date": day.isoformat(), "open": close, "high": close + 1, "low": close - 1, "close": close})
            index += 1
        day += timedelta(days=1)
    return rows


class WindowBaseTests(unittest.TestCase):
    def test_n_day_base_is_exactly_n_bars_back(self) -> None:
        # 300 根：250D 基准 = 往前数第 250 根（rows[-251]），不是第 240 根（rows[-241]）
        rows = _rows(300)
        snap = PW.price_windows(rows)
        item = snap["windows"][250]
        self.assertEqual(item["base_date"], rows[-251]["date"])
        self.assertEqual(item["base_close"], rows[-251]["close"])
        self.assertAlmostEqual(item["ret"], rows[-1]["close"] / rows[-251]["close"] - 1)
        self.assertNotEqual(item["base_date"], rows[-241]["date"])
        for window in (5, 20, 60, 120):
            self.assertEqual(snap["windows"][window]["base_date"], rows[-1 - window]["date"], window)

    def test_insufficient_history_is_none_not_estimated(self) -> None:
        self.assertIsNone(PW.price_windows(_rows(250))["windows"][250]["ret"])
        self.assertIsNone(PW.price_windows(_rows(250))["windows"][250]["base_date"])
        self.assertIsNotNone(PW.price_windows(_rows(251))["windows"][250]["ret"])
        self.assertIsNone(PW.window_returns([])[5])
        self.assertIsNone(PW.window_returns([0.0] * 30, windows=(5,))[5])  # 基准为 0 → None

    def test_ytd_base_is_last_trading_day_of_prior_year(self) -> None:
        rows = _rows(60, start=date(2025, 11, 3))  # 跨 2025→2026
        snap = PW.price_windows(rows)
        prior = [row for row in rows if row["date"] < "2026-01-01"]
        self.assertTrue(snap["as_of"].startswith("2026-"))
        self.assertEqual(snap["ytd"]["base_date"], prior[-1]["date"])
        self.assertAlmostEqual(snap["ytd"]["ret"], rows[-1]["close"] / prior[-1]["close"] - 1)
        # 全年数据都在同一年 → 无 YTD 基准
        self.assertIsNone(PW.price_windows(_rows(30))["ytd"])


class ExtremesTests(unittest.TestCase):
    def test_extremes_carry_dates_and_ties(self) -> None:
        days = ("2026-02-02", "2026-02-03", "2026-02-04")
        closes, highs, lows = (10.0, 30.0, 20.0), (11.0, 25.0, 40.0), (9.0, 30.0, 9.0)
        rows = [
            {"date": day, "open": close, "high": high, "low": low, "close": close}
            for day, close, high, low in zip(days, closes, highs, lows)
        ]
        snap = PW.price_windows(rows)
        extremes = snap["year_extremes"]
        self.assertEqual((extremes["max_close"]["value"], extremes["max_close"]["date"]), (30.0, days[1]))
        self.assertEqual((extremes["max_high"]["value"], extremes["max_high"]["date"]), (40.0, days[2]))
        self.assertEqual(extremes["min_low"]["dates"], [days[0], days[2]])  # 两个 9.0 并列
        self.assertEqual(extremes["min_close"]["date"], days[0])
        self.assertAlmostEqual(snap["from_max_high"], 20.0 / 40.0 - 1)
        self.assertAlmostEqual(snap["from_max_close"], 20.0 / 30.0 - 1)

    def test_nonpositive_prices_are_dirty_data_not_extremes(self) -> None:
        # A-M2：low=0 是脏数据（真实价格不可能非正），不冒当"52 周最低"
        rows = [
            {"date": "2026-01-05", "open": 10.0, "high": 11.0, "low": 0.0, "close": 10.0},
            {"date": "2026-01-06", "open": 12.0, "high": 13.0, "low": 8.0, "close": 12.0},
        ]
        snap = PW.price_windows(rows)
        item = snap["year_extremes"]["min_low"]
        self.assertEqual((item["value"], item["date"]), (8.0, "2026-01-06"))

    def test_tie_primary_date_is_earliest_and_over_three_ties_show_total(self) -> None:
        # A-M6 + I-5：并列主日期=最早一天；超过 3 个并列必须露总数，不静默截断
        days = ["2026-01-02", "2026-01-05", "2026-01-06", "2026-01-07", "2026-01-08"]
        rows = [{"date": day, "open": 5.0, "high": 5.5, "low": 5.0, "close": 5.0} for day in days]
        snap = PW.price_windows(rows)
        item = snap["year_extremes"]["min_low"]
        self.assertEqual(item["date"], days[0])
        self.assertEqual(item["ties"], 5)
        text = PW.format_markdown("000000.SZ", snap)
        self.assertIn("等 5 个并列", text)
        self.assertIn("…）", text)

    def test_as_of_truncates_and_recent_bars(self) -> None:
        rows = _rows(40)
        cut = rows[-3]["date"]
        snap = PW.price_windows(rows, as_of=cut, recent=2)
        self.assertEqual(snap["as_of"], cut)
        self.assertEqual(snap["last_close"], rows[-3]["close"])
        self.assertEqual([row["date"] for row in snap["recent"]], [rows[-4]["date"], cut])
        self.assertIsNone(PW.price_windows(rows, as_of="2020-01-01")["as_of"])


class Week52Tests(unittest.TestCase):
    """52 周 = 日历 365 天窗（I-5 修根）：末 250/252 根 bar 不得念成「52 周」。"""

    def test_week52_excludes_bars_older_than_365_days(self) -> None:
        rows = _rows(400)  # 2025-01-02 起约 56 周，首根在窗外
        snap = PW.price_windows(rows)
        week52 = snap["week52"]
        self.assertFalse(week52["full_series"])
        self.assertEqual(week52["end_date"], snap["as_of"])
        self.assertLess(week52["bars"], 400)
        self.assertGreater(week52["bars"], 240)
        start = date.fromisoformat(week52["start_date"])
        end = date.fromisoformat(week52["end_date"])
        self.assertLessEqual((end - start).days, 365)
        self.assertGreaterEqual((end - start).days, 360)
        # 窗外最老的 bar（序列最低收盘）不进 52 周窗
        self.assertEqual(week52["min_close"]["date"], week52["start_date"])

    def test_week52_readings_and_offsets(self) -> None:
        rows = [
            {"date": "2026-03-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0},
            {"date": "2026-09-01", "open": 40.0, "high": 42.0, "low": 39.0, "close": 40.0},
            {"date": "2026-12-04", "open": 50.0, "high": 52.0, "low": 48.0, "close": 50.0},
        ]
        snap = PW.price_windows(rows)
        week52 = snap["week52"]
        self.assertTrue(week52["full_series"])  # 不足 52 周 → 窗=全史并标注
        self.assertEqual((week52["min_low"]["value"], week52["min_low"]["date"]), (9.0, "2026-03-02"))
        self.assertEqual((week52["max_high"]["value"], week52["max_high"]["date"]), (52.0, "2026-12-04"))
        self.assertAlmostEqual(week52["from_min_low"], 50.0 / 9.0 - 1)
        self.assertAlmostEqual(week52["from_min_close"], 50.0 / 10.0 - 1)
        self.assertIsNone(PW.price_windows([])["week52"])

    def test_week52_window_shifts_with_as_of(self) -> None:
        rows = _rows(500)  # 跨度 > 365 天
        snap = PW.price_windows(rows, as_of=rows[-2]["date"])
        week52 = snap["week52"]
        self.assertEqual(week52["end_date"], rows[-2]["date"])
        self.assertFalse(week52["full_series"])
        start = date.fromisoformat(week52["start_date"])
        self.assertGreaterEqual(start, date.fromisoformat(rows[-2]["date"]) - timedelta(days=365))
        self.assertLess(week52["bars"], len(rows))



    def test_week52_boundary_bar_exactly_365_days_back_is_included(self) -> None:
        # I-5 + 366 天口径锁：窗含两端——恰好 365 天前的 bar 在窗内、366 天前的不在
        end = date(2026, 12, 4)
        inside = (end - timedelta(days=365)).isoformat()
        outside = (end - timedelta(days=366)).isoformat()
        rows = [
            {"date": outside, "open": 5.0, "high": 5.5, "low": 4.5, "close": 5.0},
            {"date": inside, "open": 6.0, "high": 6.5, "low": 5.5, "close": 6.0},
            {"date": end.isoformat(), "open": 7.0, "high": 7.5, "low": 6.5, "close": 7.0},
        ]
        snap = PW.price_windows(rows)
        week52 = snap["week52"]
        self.assertEqual(week52["start_date"], inside)
        self.assertEqual(week52["bars"], 2)
        self.assertEqual(week52["min_low"]["value"], 5.5)  # 窗外 4.5 不进峰谷

    def test_week52_max_close_value_and_from_max_rendered(self) -> None:
        # I-5（max_close 值锁）+ A-M1：距最高收盘/距盘中最高进 JSON 与 markdown
        rows = [
            {"date": "2026-03-02", "open": 10.0, "high": 11.0, "low": 9.0, "close": 10.0},
            {"date": "2026-09-01", "open": 40.0, "high": 42.0, "low": 39.0, "close": 40.0},
            {"date": "2026-12-04", "open": 50.0, "high": 52.0, "low": 48.0, "close": 50.0},
        ]
        snap = PW.price_windows(rows)
        week52 = snap["week52"]
        self.assertAlmostEqual(week52["max_close"]["value"], 50.0)
        self.assertAlmostEqual(week52["from_max_close"], 0.0)  # 末根即最高收盘
        self.assertAlmostEqual(week52["from_max_high"], 50.0 / 52.0 - 1)
        text = PW.format_markdown("000000.SZ", snap)
        self.assertIn("| 距 52 周最高收盘 | +0.00% |", text)
        self.assertIn("| 距 52 周盘中最高 | -3.85% |", text)
class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _write(self, rel: str, rows: list[dict]) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")

    def test_markdown_and_json_output_expose_base_dates(self) -> None:
        rows = _rows(300)
        self._write("market/series/300476.SZ.jsonl", rows)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = PW.main(["300476.SZ", "--data-root", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn(f"| 250D | +{(rows[-1]['close'] / rows[-251]['close'] - 1) * 100:.2f}% | {rows[-251]['date']} |",
                      out.getvalue())
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            PW.main(["300476.SZ", "--data-root", str(self.root), "--json"])
        snap = json.loads(out.getvalue())  # JSON 里整数键落成字符串
        self.assertEqual(snap["windows"]["250"]["base_date"], rows[-251]["date"])

    def test_bare_index_code_routes_to_index_series(self) -> None:
        self._write("index/series/000300.jsonl", _rows(30))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            PW.main(["000300", "--data-root", str(self.root), "--json"])
        self.assertEqual(json.loads(out.getvalue())["bars"], 30)
        self.assertFalse((self.root / "market" / "series").exists())

    def test_missing_series_is_an_error_not_a_guess(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            PW.main(["999999.SZ", "--data-root", str(self.root)])
        self.assertIn("找不到本地序列", str(cm.exception.code))


    def test_markdown_renders_week52_distances_and_adjust_hint(self) -> None:
        # A-M1 + I-3：四个距高距低读数齐 + 不复权口径提示行；JSON 带 adjust="none"
        rows = _rows(300)  # 跨度 > 365 天 → 非 full_series
        self._write("market/series/300476.SZ.jsonl", rows)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = PW.main(["300476.SZ", "--data-root", str(self.root)])
        self.assertEqual(code, 0)
        text = out.getvalue()
        for cell in ("| 距 52 周最低收盘 |", "| 距 52 周盘中最低 |",
                     "| 距 52 周最高收盘 |", "| 距 52 周盘中最高 |"):
            self.assertIn(cell, text)
        self.assertIn("不复权", text)
        self.assertIn("价格窗口与复权口径", text)
        self.assertIn("日历 365 天（含两端）", text)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            PW.main(["300476.SZ", "--data-root", str(self.root), "--json"])
        self.assertEqual(json.loads(out.getvalue())["adjust"], "none")

    def test_full_series_and_windowed_tags_differ(self) -> None:
        # I-5：full_series 两种标签都要会渲染（序列不足 52 周 vs 日历窗）
        self._write("market/series/300476.SZ.jsonl", _rows(30))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            PW.main(["300476.SZ", "--data-root", str(self.root)])
        self.assertIn("全史（序列不足 52 周）", out.getvalue())

    def test_invalid_as_of_is_hard_error_and_compact_accepted(self) -> None:
        # A-M5：非法日期硬错；压缩式 YYYYMMDD 归一成 ISO 生效
        rows = _rows(40)
        self._write("market/series/300476.SZ.jsonl", rows)
        with self.assertRaises(SystemExit) as cm:
            PW.main(["300476.SZ", "--data-root", str(self.root), "--as-of", "2026-13-40"])
        self.assertIn("非法日期", str(cm.exception.code))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = PW.main(["300476.SZ", "--data-root", str(self.root),
                            "--as-of", rows[-3]["date"].replace("-", "")])
        self.assertEqual(code, 0)
        self.assertIn(rows[-3]["date"], out.getvalue())  # 压缩式 as_of 截断生效（末根=该日）


if __name__ == "__main__":
    unittest.main()
