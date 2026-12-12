"""export_hub_market 测试：hub-ui 市场页行情适配器的口径锁（2026-12-09 评审 I-7 后续）。

钉死四件事：①多周期口径与仓内权威工具 price_windows 逐位一致（基准=行情日之前第 N 根收盘）；
②快照价与序列量级不符（562800 ×10 坑族）不得露出看似有效的读数；③日快照 meta 里嵌过密钥的
降级 reason 一个字节都不进 market-data.json；④日报主流程接线失败隔离、不改变 stdout 契约。
"""

from __future__ import annotations

import contextlib
import io
import json
import re
import statistics
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from _test_paths import REPO_ROOT  # noqa: F401

import export_hub_market as ehm  # noqa: E402
import generate_daily_report as gdr  # noqa: E402
import price_windows as pw  # noqa: E402

AS_OF = "2025-07-01"  # 周二；夹具序列（2025-01-02 起的工作日）全部严格早于它
SCALE_NOTE = ehm.SCALE_NOTE


def _bars(count: int, closes: list[float] | None = None, start: date = date(2025, 1, 2)) -> list[dict]:
    """工作日日线；缺省收盘 = 100 + 序号。"""
    rows: list[dict] = []
    day, index = start, 0
    while len(rows) < count:
        if day.weekday() < 5:
            close = closes[index] if closes else 100.0 + index
            rows.append({"date": day.isoformat(), "open": close, "high": close, "low": close,
                         "close": close, "volume": 1.0, "amount": None, "source": "fixture"})
            index += 1
        day += timedelta(days=1)
    return rows


def _write_series(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def _quote(ticker: str, **over) -> dict:
    base = {"ticker": ticker, "name": f"名称{ticker}", "market": "CN", "category": "夹具",
            "price": 200.0, "changesPercentage": 1.5, "tradeDate": AS_OF, "source": "fixture"}
    base.update(over)
    return base


def _wrapper(quotes: list[dict], **meta: dict) -> dict:
    return {"schema_version": 1, "fetched_at": "2025-07-01T10:00:00+00:00",
            "payload": {"quotes": quotes, "movers": [], "earnings": [], "meta": {"quotes": {"state": "ok"}, **meta}}}


class RowCaliberTests(unittest.TestCase):
    """build_row：窗口基准、MA、走势的口径。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_window_base_is_exactly_n_bars_before_as_of(self) -> None:
        # 60 根：收盘 100..159；3M 基准 = 第 1 根（100），1M = 往前数第 20 根（140），5D = 155
        prior = [100.0 + index for index in range(60)]
        row = ehm.build_row(_quote("600000.SH"), prior, AS_OF)
        self.assertEqual(row["chg_5D"], round((200 / 155 - 1) * 100, 2))
        self.assertEqual(row["chg_1M"], round((200 / 140 - 1) * 100, 2))
        self.assertEqual(row["chg_3M"], 100.0)
        self.assertEqual(row["chg_1D"], 1.5)  # 来源自报，不用序列自算

    def test_insufficient_history_is_null_not_estimated(self) -> None:
        # 59 根：3M 置空；恰好 60 根才有值。MA 同理：19 根出 MA20、18 根置空
        row59 = ehm.build_row(_quote("600000.SH"), [100.0] * 59, AS_OF)
        self.assertIsNone(row59["chg_3M"])
        self.assertEqual(row59["chg_1M"], 100.0)
        row60 = ehm.build_row(_quote("600000.SH"), [100.0] * 60, AS_OF)
        self.assertEqual(row60["chg_3M"], 100.0)
        self.assertEqual(ehm.build_row(_quote("600000.SH"), [100.0] * 19, AS_OF)["ma20_dev"],
                         round((200 / ((19 * 100 + 200) / 20) - 1) * 100, 2))  # MA20 均值 105
        self.assertIsNone(ehm.build_row(_quote("600000.SH"), [100.0] * 18, AS_OF)["ma20_dev"])

    def test_ma_uses_n_minus_1_prior_closes_plus_snapshot_price(self) -> None:
        # 19 根收盘 100 + 快照价 110 → MA20 = 100.5，距 MA20 = +9.45%
        row = ehm.build_row(_quote("600000.SH", price=110.0), [100.0] * 19, AS_OF)
        self.assertEqual(row["ma20_dev"], round((110 / 100.5 - 1) * 100, 2))
        self.assertEqual(row["ma20_dev"], 9.45)

    def test_matches_price_windows_when_series_holds_as_of_bar(self) -> None:
        """与权威口径工具逐位一致：序列含 as_of 当日 bar（收盘=快照价）时，5D/1M/3M、
        日涨跌与 price_windows 的读数相同；MA / 走势与测试内独立实现相同。"""
        rows = _bars(90, closes=[100.0 + index * 0.7 + (index % 7) * 1.3 for index in range(90)])
        _write_series(self.root / "market/series/600000.SH.jsonl", rows)
        as_of, price = rows[-1]["date"], float(rows[-1]["close"])
        prior = ehm.prior_closes(self.root, "600000.SH", as_of)
        row = ehm.build_row(_quote("600000.SH", price=price, tradeDate=as_of), prior, as_of)
        reference = pw.price_windows(rows, as_of=as_of, recent=0)
        self.assertEqual(len(prior), 89)  # as_of 当日 bar 不进基准
        for key, window in ehm.WINDOWS:
            self.assertEqual(row[key], round(reference["windows"][window]["ret"] * 100, 2), msg=key)
        closes = [float(item["close"]) for item in rows]
        self.assertEqual(row["ma20_dev"], round((price / statistics.mean(closes[-20:]) - 1) * 100, 2))
        self.assertEqual(row["ma60_dev"], round((price / statistics.mean(closes[-60:]) - 1) * 100, 2))
        self.assertEqual(row["spark"], [round(value, 4) for value in closes[-ehm.SPARK_POINTS:]])

    def test_bars_on_or_after_as_of_never_enter_the_base(self) -> None:
        # 序列里 as_of 当日 bar（999）与之后的 bar（888）都不得进基准：盘中导出时当日 bar 可能
        # 是半日动态价，序列也可能比快照新
        rows = [*_bars(70), {"date": AS_OF, "close": 999.0}, {"date": "2025-07-02", "close": 888.0}]
        _write_series(self.root / "market/series/600000.SH.jsonl", rows)
        prior = ehm.prior_closes(self.root, "600000.SH", AS_OF)
        row = ehm.build_row(_quote("600000.SH"), prior, AS_OF)
        self.assertEqual(prior, [100.0 + index for index in range(70)])
        self.assertEqual(row["chg_5D"], round((200 / 165 - 1) * 100, 2))
        self.assertEqual(row["spark"][-1], 200.0)

    def test_spark_is_30_points_ending_at_snapshot_price(self) -> None:
        row = ehm.build_row(_quote("600000.SH"), [100.0 + index for index in range(80)], AS_OF)
        self.assertEqual(len(row["spark"]), ehm.SPARK_POINTS)
        self.assertEqual(row["spark"][-1], 200.0)
        self.assertEqual(row["spark"][-2], 179.0)  # 倒数第二点 = as_of 前最后一根收盘（100+79）
        self.assertEqual(ehm.build_row(_quote("600000.SH"), [100.0], AS_OF)["spark"], [100.0, 200.0])

    def test_unparseable_trade_date_keeps_price_and_1d_only(self) -> None:
        _write_series(self.root / "market/series/600000.SH.jsonl", _bars(90))
        row = ehm.build_row(_quote("600000.SH", tradeDate="garbage"),
                            ehm.prior_closes(self.root, "600000.SH", None), None)
        self.assertIsNone(row["as_of"])
        self.assertEqual(row["price"], 200.0)
        self.assertEqual(row["chg_1D"], 1.5)
        for key in ("chg_5D", "chg_1M", "chg_3M", "ma20_dev", "ma60_dev"):
            self.assertIsNone(row[key], msg=key)
        self.assertEqual(row["spark"], [])

    def test_trade_date_forms_normalize_to_iso_day(self) -> None:
        # A 股 ISO 日、美股源的 epoch 秒（按交易所时区）、压缩式、Nasdaq 英文长戳——与 series
        # 行日期走同一解析器（parse_trade_date），页面「日期」列才是可比的 ISO 日
        rows = _bars(90)
        _write_series(self.root / "market/series/^SOX.jsonl", rows)
        for trade_date, expected in ((rows[-1]["date"], rows[-1]["date"]), ("20261209", "2026-12-09"),
                                     (1796763600, "2026-12-08"), ("Dec 8, 2026", "2026-12-08")):
            data = ehm.build_market_data(_wrapper([_quote("^SOX", tradeDate=trade_date)]), self.root)
            self.assertEqual(data["rows"][0]["as_of"], expected, msg=repr(trade_date))
            self.assertEqual(len(data["rows"][0]["spark"]), ehm.SPARK_POINTS)

    def test_invalid_price_rows_are_ok_false_with_no_numbers(self) -> None:
        for bad in (None, float("nan"), float("inf"), 0, -1.5, "abc", True):
            row = ehm.build_row(_quote("600000.SH", price=bad, changesPercentage=float("nan")),
                                [100.0] * 70, AS_OF)
            self.assertIs(row["ok"], False, msg=repr(bad))
            self.assertIsNone(row["price"])
            self.assertIsNone(row["chg_1D"])
            self.assertEqual(row["spark"], [])
            for key in ("chg_5D", "chg_1M", "chg_3M", "ma20_dev", "ma60_dev"):
                self.assertIsNone(row[key], msg=f"{key} {bad!r}")

    def test_zero_change_is_kept_as_zero(self) -> None:
        # 与 hub-ui reader「保留 0 涨跌、不把 0 当缺失」同一口径
        row = ehm.build_row(_quote("600000.SH", price=100.0, changesPercentage=0), [100.0] * 70, AS_OF)
        self.assertEqual(row["chg_1D"], 0)
        self.assertEqual(row["chg_5D"], 0)


class ScaleGuardTests(unittest.TestCase):
    """快照价 / 序列量级断裂：不得露出看似有效的读数（562800 ×10 坑族）。"""

    def test_snapshot_price_ten_times_series_blanks_history_and_flags_source(self) -> None:
        # 首案 562800.SH：TDX 对沪市 56xxxx 段 ETF 价位 ×10，快照 6.72 vs 序列 0.682 = 9.85
        # ——写入端 10× 守卫拦不住（叠上当日真实涨跌落到 10 以内）
        row = ehm.build_row(_quote("562800.SH", price=6.72, changesPercentage=-0.15, source="mootdx"),
                            [0.682] * 70, AS_OF)
        for key in ("chg_5D", "chg_1M", "chg_3M", "ma20_dev", "ma60_dev"):
            self.assertIsNone(row[key], msg=key)
        self.assertEqual(row["spark"], [])
        self.assertEqual(row["source"], f"mootdx（{SCALE_NOTE}）")
        self.assertEqual(row["price"], 6.72)       # 价位按来源原样显示，同日报披露惯例
        self.assertEqual(row["chg_1D"], -0.15)     # 来源自报涨跌幅仍正确

    def test_break_inside_window_blanks_only_affected_windows(self) -> None:
        # 70 根：前 65 根 100、后 5 根 1000（序列内 ×10 断裂落在倒数第 5/6 根之间）。
        # 5D 基准在断裂之后照常出数；1M/3M、MA、走势跨过断裂一律置空
        prior = [100.0] * 65 + [1000.0] * 5
        row = ehm.build_row(_quote("600000.SH", price=1010.0), prior, AS_OF)
        self.assertEqual(row["chg_5D"], 1.0)
        self.assertIsNone(row["chg_1M"])
        self.assertIsNone(row["chg_3M"])
        self.assertIsNone(row["ma20_dev"])
        self.assertIsNone(row["ma60_dev"])
        self.assertEqual(row["spark"], [])
        # I-2（2026-12-10 max 评审 r3 席 A）：窗内断裂也要留痕——接缝（1000 → 1010）不断裂，
        # 原实现只给接缝断裂留痕，这一形态在页面上只是「几列是空的」，分不清数据断裂还是历史不足
        self.assertEqual(row["source"], f"fixture（{ehm.SERIES_BREAK_NOTE}）")

    def test_break_note_distinguishes_seam_and_series_and_absent_when_clean(self) -> None:
        clean = ehm.build_row(_quote("600000.SH"), [100.0 + index for index in range(70)], AS_OF)
        self.assertEqual(clean["source"], "fixture")                       # 无断裂：不留痕
        short = ehm.build_row(_quote("600000.SH"), [100.0] * 3, AS_OF)
        self.assertIsNone(short["chg_3M"])
        self.assertEqual(short["source"], "fixture")                       # 历史不足置空 ≠ 断裂，不留痕
        seam = ehm.build_row(_quote("600000.SH", price=6.72), [0.682] * 70, AS_OF)
        self.assertEqual(seam["source"], f"fixture（{ehm.SCALE_NOTE}）")        # 接缝断裂用接缝的留痕
        both = ehm.build_row(_quote("600000.SH", price=6.72), [0.682] * 65 + [68.2] * 5, AS_OF)
        self.assertEqual(both["source"], f"fixture（{ehm.SCALE_NOTE}）")        # 窗内与接缝都断：接缝优先
        no_source = ehm.build_row(_quote("600000.SH", source=None, price=1010.0), [100.0] * 65 + [1000.0] * 5, AS_OF)
        self.assertEqual(no_source["source"], f"未知来源（{ehm.SERIES_BREAK_NOTE}）")

    def test_threshold_is_two_and_a_half_with_margin_over_limit_up(self) -> None:
        # 恰 2.5 判断裂；20% 涨跌停量级（1.25）不误伤
        self.assertIsNone(ehm.build_row(_quote("600000.SH", price=100.0), [40.0] * 70, AS_OF)["chg_5D"])
        self.assertEqual(ehm.build_row(_quote("600000.SH", price=100.0), [80.0] * 70, AS_OF)["chg_5D"], 25.0)
        self.assertLess(1.25 * 1.25, ehm.SCALE_MISMATCH_RATIO)  # 阈值对合法波动留足余量
        self.assertLess(ehm.SCALE_MISMATCH_RATIO, 10 / 1.25)    # 且低于 ×10 坑叠涨跌后的下界
        # I-2：不复权序列在除权日的相邻比远超涨跌停——池内实测最大合法相邻比 1.5797
        # （688256.SH 2026-05-07 1868.0 → 05-08 1182.53）。阈值须高于它，否则除权日被当断裂误伤
        self.assertLess(1868.0 / 1182.53, ehm.SCALE_MISMATCH_RATIO)


class SeriesRoutingTests(unittest.TestCase):
    """段位路由：.TDX → sector/series（权威），裸 000/399 → index/series，其余 → market/series。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_each_segment_reads_its_authoritative_file(self) -> None:
        # 权威文件收盘全 100（5D=+100%）；影子/同名文件收盘全 50（5D=+300%），读到影子即红
        for path in ("sector/series/881075.jsonl", "index/series/000300.jsonl",
                     "index/series/000001.jsonl", "market/series/603699.SH.jsonl"):
            _write_series(self.root / path, _bars(70, closes=[100.0] * 70))
        for path in ("market/series/881075.TDX.jsonl", "market/series/000300.jsonl",
                     "market/series/000001.jsonl"):
            _write_series(self.root / path, _bars(70, closes=[50.0] * 70))
        for ticker in ("881075.TDX", "000300", "000001", "603699.SH"):
            row = ehm.build_row(_quote(ticker), ehm.prior_closes(self.root, ticker, AS_OF), AS_OF)
            self.assertEqual(row["chg_5D"], 100.0, msg=ticker)

    def test_missing_series_leaves_history_blank_without_warning(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            row = ehm.build_row(_quote("300750.SZ"), ehm.prior_closes(self.root, "300750.SZ", AS_OF), AS_OF)
        self.assertIsNone(row["chg_5D"])
        self.assertEqual(row["price"], 200.0)
        self.assertEqual(stderr.getvalue(), "")

    def test_corrupt_series_blanks_one_ticker_and_warns_without_collateral(self) -> None:
        # 中段坏行：read_series_rows 必炸——单票置空 + stderr 点名，其余票照常出数
        good = _bars(70)
        _write_series(self.root / "market/series/600000.SH.jsonl", good)
        broken = self.root / "market/series/600001.SH.jsonl"
        broken.parent.mkdir(parents=True, exist_ok=True)
        broken.write_text("".join(json.dumps(row) + "\n" for row in good[:10]) + "{torn\n"
                          + "".join(json.dumps(row) + "\n" for row in good[10:]), encoding="utf-8")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            quotes = [_quote("600001.SH"), _quote("600000.SH")]
            data = ehm.build_market_data(_wrapper(quotes), self.root, exported_at="2025-07-01T00:00:00+08:00")
        self.assertIsNone(data["rows"][0]["chg_5D"])
        self.assertEqual(data["rows"][1]["chg_5D"], round((200 / 165 - 1) * 100, 2))
        self.assertIn("600001.SH 序列读取失败", stderr.getvalue())

    def test_dirty_closes_and_duplicate_dates_do_not_enter_series(self) -> None:
        # 收盘 ≤0 / null 是脏数据；同日重复取后写值；乱序输入按日期升序
        rows = _bars(6, closes=[100.0, 0.0, None, 130.0, 120.0, 110.0])
        rows.append({"date": rows[2]["date"], "close": 125.0})  # 同日补写
        rows.append({"date": "not-a-date", "close": 50.0})
        _write_series(self.root / "market/series/600000.SH.jsonl", list(reversed(rows)))
        self.assertEqual(ehm.prior_closes(self.root, "600000.SH", AS_OF), [100.0, 125.0, 130.0, 120.0, 110.0])
        self.assertEqual(ehm.prior_closes(self.root, "600000.SH", None), [])
        self.assertEqual(ehm.prior_closes(self.root, "", AS_OF), [])

    def test_duplicate_date_takes_the_later_row_like_upsert(self) -> None:
        # 上面那条同日重复的先写值是 null（两种语义结果相同，锁不住）。与 upsert_series_rows /
        # filter_unit_break_rows 的 by_date 覆盖语义一致：两条都有值时后写值胜出
        rows = _bars(3, closes=[100.0, 110.0, 130.0])
        rows.insert(3, {"date": rows[1]["date"], "close": 115.0})
        _write_series(self.root / "market/series/600000.SH.jsonl", rows)
        self.assertEqual(ehm.prior_closes(self.root, "600000.SH", AS_OF), [100.0, 115.0, 130.0])


class SnapshotProjectionTests(unittest.TestCase):
    """build_market_data：白名单投影（密钥零透传）、基准条、行情日、source_ok。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_meta_and_notes_never_reach_output(self) -> None:
        """I-12 同族：日快照 meta 的降级 reason 嵌过含密钥的整条 URL（存量未清）。导出只投影
        白名单字段——假钥匙、参数名、notes 正文、degradations 结构一个字节都不进输出。"""
        fake = "https://eodhd.com/api/eod/MMM.US?api_token=FAKE0123456789AB&fmt=json"
        snapshot = _wrapper([_quote("600000.SH", notes="配置备注SECRETNOTE", hypothesis="H9")])
        snapshot["payload"]["meta"]["quotes"]["degradations"] = [
            {"ticker": "MMM.US", "source_tried": "eod", "fallback": "none", "reason": f"eod failed: {fake}"}]
        snapshot["payload"]["meta"]["notes"] = "meta 备注"
        text = json.dumps(ehm.build_market_data(snapshot, self.root, exported_at="2025-07-01T00:00:00+08:00"),
                          ensure_ascii=False)
        for needle in ("FAKE0123456789AB", "api_token", "SECRETNOTE", "degradations", "reason",
                       "配置备注", "meta 备注", "H9"):
            self.assertNotIn(needle, text, msg=needle)
        self.assertEqual(json.loads(text)["rows"][0]["ticker"], "600000.SH")

    def test_benchmarks_are_index_rows_and_rows_keep_everything(self) -> None:
        quotes = [_quote("000300", market="INDEX"), _quote("600000.SH"),
                  _quote("^IXIC", market="INDEX", name="纳斯达克")]
        data = ehm.build_market_data(_wrapper(quotes), self.root, exported_at="2025-07-01T00:00:00+08:00")
        self.assertEqual([row["ticker"] for row in data["rows"]], ["000300", "600000.SH", "^IXIC"])
        self.assertEqual(list(data["benchmarks"]), ["000300", "^IXIC"])
        self.assertIs(data["benchmarks"]["^IXIC"], data["rows"][2])
        self.assertEqual(data["benchmarks"]["^IXIC"]["name"], "纳斯达克")

    def test_generated_at_is_latest_as_of_not_export_time(self) -> None:
        # 页面顶部「行情 <日期>」取 generated_at：盘前/周末导出不得标成导出当天
        quotes = [_quote("600000.SH", tradeDate="2025-06-27"), _quote("^IXIC", tradeDate="2025-06-30")]
        data = ehm.build_market_data(_wrapper(quotes), self.root, exported_at="2025-07-05T08:50:00+08:00")
        self.assertEqual(data["generated_at"], "2025-06-30")
        self.assertEqual(data["exported_at"], "2025-07-05T08:50:00+08:00")
        self.assertEqual(data["fetched_at"], "2025-07-01T10:00:00+00:00")
        self.assertIs(data["source_ok"], True)
        self.assertEqual(data["quotes_state"], "ok")

    def test_no_valid_rows_is_source_not_ok(self) -> None:
        for quotes in ([], [_quote("600000.SH", price=None)]):
            data = ehm.build_market_data(_wrapper(quotes), self.root, exported_at="2025-07-01T00:00:00+08:00")
            self.assertIs(data["source_ok"], False)
            # 没有可用行情日：标签退到快照抓取时刻（数据自己的时间），不是导出时刻；r4 A-M10 起归一到北京日期
            self.assertEqual(data["generated_at"], "2025-07-01")
            self.assertEqual(data["benchmarks"], {})

    def test_generated_at_falls_back_to_fetch_time_then_export_time(self) -> None:
        # M-1（2026-12-10 max 评审 r3 席 A）：as_of 全缺时原实现直接写导出时刻——今天重新导出
        # 一份旧快照，页面顶部就标成今天。顺序=最大 as_of > 快照 fetched_at > 导出时刻。
        undated = _quote("600000.SH", tradeDate="not-a-date")
        data = ehm.build_market_data(_wrapper([undated]), self.root, exported_at="2026-07-20T09:00:00+08:00")
        self.assertIsNone(data["rows"][0]["as_of"])
        self.assertEqual(data["rows"][0]["price"], 200.0)                 # 价格仍有效
        self.assertEqual(data["generated_at"], "2025-07-01")   # r4 A-M10：UTC ISO 归一到北京日期
        bare = {"payload": {"quotes": [undated]}}                        # 连 fetched_at 都没有
        data = ehm.build_market_data(bare, self.root, exported_at="2026-07-20T09:00:00+08:00")
        self.assertIsNone(data["fetched_at"])
        self.assertEqual(data["generated_at"], "2026-07-20")   # 导出时刻也归一；reader 要非空才显示

    def test_generated_at_utc_fetch_time_converts_to_beijing_date(self) -> None:
        # r4 A-M10：北京 0-8 点导出时 UTC 抓取时刻还在前一天傍晚——标签不得标成前一天
        snap = {"schema_version": 1, "fetched_at": "2026-12-11T20:30:00+00:00",   # = 北京 12-12 04:30
                "payload": {"quotes": [_quote("600000.SH", tradeDate="not-a-date")],
                            "meta": {"quotes": {"state": "ok"}}}}
        data = ehm.build_market_data(snap, self.root, exported_at="2026-12-12T04:35:00+08:00")
        self.assertEqual(data["generated_at"], "2026-12-12")

    def test_spark_broken_alone_leaves_series_break_trace(self) -> None:
        # r4 A-M7：spark 独断断裂（断裂在 spark 窗内、各窗口切片之外）——spark 清空+序列断裂留痕，
        # 未跨断裂的窗口照常出数
        closes = [100.0, 100.0] + [1000.0] * 24           # 断裂在 p[1]→p[2]，5D/20D/MA20 切片都碰不到
        _write_series(self.root / "market/series/600000.SH.jsonl", _bars(26, closes))
        row = ehm.build_row(_quote("600000.SH", price=1000.0), ehm.prior_closes(self.root, "600000.SH", AS_OF), AS_OF)
        self.assertEqual(row["spark"], [])
        self.assertIn(ehm.SERIES_BREAK_NOTE, row["source"])
        self.assertIsNotNone(row["chg_5D"])
        self.assertIsNotNone(row["chg_1M"])

    def test_seam_break_with_short_prior_leaves_scale_note(self) -> None:
        # r4 A-M7：序列只有 1 根 + 快照价差一个量级——窗口全空，接缝留痕分支仍要出 SCALE_NOTE
        _write_series(self.root / "market/series/600000.SH.jsonl", _bars(1))
        row = ehm.build_row(_quote("600000.SH", price=1000.0), ehm.prior_closes(self.root, "600000.SH", AS_OF), AS_OF)
        self.assertIn(ehm.SCALE_NOTE, row["source"])
        self.assertEqual(row["spark"], [])

    def test_scale_guard_covers_pool_wide_max_adjacent_ratio(self) -> None:
        # r4 A-M4：全池复算最大合法相邻比 1.9895（512000.SH 除息步）——2.5 守卫必须盖过它（余量 1.26 倍）
        self.assertGreater(ehm.SCALE_MISMATCH_RATIO, 1.9895)

    def test_raw_fetch_output_and_wrapper_both_accepted(self) -> None:
        quotes = [_quote("600000.SH")]
        raw = {"quotes": quotes, "movers": [], "earnings": [], "meta": {"fetched_at": "2025-06-30T09:00:00+00:00"}}
        wrapped = ehm.build_market_data(_wrapper(quotes), self.root)
        direct = ehm.build_market_data(raw, self.root)
        self.assertEqual(wrapped["rows"], direct["rows"])
        self.assertEqual(direct["fetched_at"], "2025-06-30T09:00:00+00:00")
        self.assertEqual([row["ticker"] for row in ehm.build_market_data({"unexpected": 1}, self.root)["rows"]], [])

    def test_output_only_carries_whitelisted_row_keys(self) -> None:
        row = ehm.build_market_data(_wrapper([_quote("600000.SH")]), self.root)["rows"][0]
        self.assertEqual(set(row), {"ticker", "name", "market", "category", "as_of", "source", "price",
                                    "chg_1D", "chg_5D", "chg_1M", "chg_3M", "ma20_dev", "ma60_dev", "spark"})


class HubReaderContractTests(unittest.TestCase):
    """跨语言契约：hub-ui/lib/market-reader.ts 消费的每个字段，导出侧都给（有意不给的列在白名单）。"""

    # reader 认、导出侧有意不提供：symbol/tradeDate/change_pct 是 reader 的别名兜底；
    # weight_pct/pnl_pct 本仓没有仓位数据源（portfolio/holdings.csv 未建）；ok 仅无效行携带；
    # data.quotes / data.meta 是 reader 认的 fetch 原始输出形态，本导出走 rows / 顶层字段
    INTENTIONALLY_ABSENT = {"symbol", "tradeDate", "change_pct", "weight_pct", "pnl_pct", "ok", "quotes", "meta"}

    def test_every_field_reader_consumes_is_produced(self) -> None:
        source = (REPO_ROOT / "hub-ui/lib/market-reader.ts").read_text(encoding="utf-8")
        normalize = source[source.index("export function normalizeMarket"):source.index("export async function readMarket")]
        consumed = set(re.findall(r"\brow\.([A-Za-z_]\w*)", normalize)) | set(re.findall(r"\bdata\.([A-Za-z_]\w*)", normalize))
        consumed |= {f"chg_{key}" for key in re.findall(r"\['1D', '5D', '1M', '3M'\]", normalize)
                     for key in ("1D", "5D", "1M", "3M")}
        self.assertIn("chg_3M", consumed)   # 阳性对照：正则确实抓到了 reader 的字段
        self.assertIn("ma60_dev", consumed)
        sample = ehm.build_market_data(_wrapper([_quote("600000.SH"), _quote("^GSPC", market="INDEX")]),
                                       Path("/nonexistent"), exported_at="2025-07-01T00:00:00+08:00")
        produced = set(sample) | set(sample["rows"][0]) | set(sample["rows"][1])
        self.assertEqual(consumed - self.INTENTIONALLY_ABSENT - produced, set())

    def test_ts_read_point_targets_the_exported_path(self) -> None:
        # r4 A-M8：读取点路径此前零锁——I1 原故障=写落点≠读落点，Python 侧有锁、TS 侧没有；
        # TS 读取点改路径时这发先红（与导出器缺省输出同名同位）
        source = (REPO_ROOT / "hub-ui/lib/market-reader.ts").read_text(encoding="utf-8")
        self.assertIn("'output/daily-watch/market-data.json'", source)
        self.assertIn(ehm.OUTPUT_NAME, source)   # 阳性对照：导出器输出名就在 TS 源里

    def test_produced_types_match_what_reader_accepts(self) -> None:
        rows = [_quote("600000.SH"), _quote("NEW.SZ", price=None), _quote("018387.OF", price=1.2746)]
        data = ehm.build_market_data(_wrapper(rows), Path("/nonexistent"), exported_at="2025-07-01T00:00:00+08:00")
        self.assertIsInstance(data["rows"], list)
        self.assertIsInstance(data["benchmarks"], dict)
        self.assertIsInstance(data["source_ok"], bool)
        self.assertTrue(data["generated_at"])  # reader：非空字符串才显示
        for row in data["rows"]:
            self.assertTrue(row["ticker"] and row["name"])
            for key in ("as_of", "source"):
                self.assertTrue(row[key] is None or isinstance(row[key], str))
            for key in ("price", "chg_1D", "chg_5D", "chg_1M", "chg_3M", "ma20_dev", "ma60_dev"):
                self.assertTrue(row[key] is None or isinstance(row[key], float), msg=f"{row['ticker']} {key}")
            self.assertIsInstance(row["spark"], list)
            self.assertTrue(all(isinstance(point, float) for point in row["spark"]))


class ExportCliTests(unittest.TestCase):
    """latest_snapshot / export_hub_market / main：落点、原子写、退出码。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.daily = self.root / "data/market/daily"

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _snapshot(self, day: str, ticker: str) -> Path:
        self.daily.mkdir(parents=True, exist_ok=True)
        path = self.daily / f"{day}.json"
        path.write_text(json.dumps(_wrapper([_quote(ticker)]), ensure_ascii=False), encoding="utf-8")
        return path

    def test_latest_snapshot_picks_max_date_and_ignores_other_names(self) -> None:
        self.assertIsNone(ehm.latest_snapshot(self.root / "data"))
        self._snapshot("2026-01-02", "600000.SH")
        self._snapshot("2026-01-05", "600001.SH")
        (self.daily / "notes.json").write_text("{}", encoding="utf-8")
        (self.daily / "2026-01-06.jsonl").write_text("{}", encoding="utf-8")  # 非 .json 不认
        (self.daily / "notes.json").unlink()
        self.assertEqual(ehm.latest_snapshot(self.root / "data").name, "2026-01-05.json")

    def test_export_writes_reports_dir_with_latest_snapshot(self) -> None:
        self._snapshot("2026-01-02", "600000.SH")
        self._snapshot("2026-01-05", "600001.SH")
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            target = ehm.export_hub_market(self.root)
        self.assertEqual(target, self.root / "output/daily-watch/market-data.json")
        data = json.loads(target.read_text(encoding="utf-8"))
        self.assertEqual(data["rows"][0]["ticker"], "600001.SH")
        self.assertEqual(data["generated_at"], AS_OF)
        self.assertEqual(data["snapshot"], "data/market/daily/2026-01-05.json")
        self.assertEqual(sorted(path.name for path in target.parent.iterdir()), ["market-data.json"])  # 无 .tmp 残留
        self.assertIn("1 行", stderr.getvalue())

    def test_export_without_snapshot_returns_none_and_writes_nothing(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            self.assertIsNone(ehm.export_hub_market(self.root))
        self.assertFalse((self.root / "output").exists())
        self.assertIn("没有日快照", stderr.getvalue())

    def test_export_honors_snapshot_and_output_overrides_and_fixed_path_in_legacy_workspace(self) -> None:
        self._snapshot("2026-01-02", "600000.SH")
        self._snapshot("2026-01-05", "600001.SH")
        with contextlib.redirect_stderr(io.StringIO()):
            chosen = ehm.export_hub_market(self.root, snapshot_path=self.daily / "2026-01-02.json")
        self.assertEqual(json.loads(chosen.read_text(encoding="utf-8"))["rows"][0]["ticker"], "600000.SH")
        custom = self.root / "elsewhere/board.json"
        with contextlib.redirect_stderr(io.StringIO()):
            ehm.export_hub_market(self.root, output=custom)
        self.assertTrue(custom.is_file())
        # I-1（2026-12-10 max 评审 r3 席 A）：旧工作区（有 daily-watchlist-reports/）的日报落在旧目录，
        # 但 hub-ui reader 硬编码只读 output/daily-watch/market-data.json——看板快照的落点不跟旧目录走，
        # 否则写成功而页面永远读不到、无告警。旧目录不被写入。
        (self.root / "daily-watchlist-reports").mkdir()
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            legacy = ehm.export_hub_market(self.root)
        self.assertEqual(legacy, self.root / "output/daily-watch/market-data.json")
        self.assertTrue(legacy.is_file())
        self.assertEqual(list((self.root / "daily-watchlist-reports").iterdir()), [])
        self.assertIn("看板行情快照固定写 output/daily-watch/market-data.json", stderr.getvalue())

    def test_bad_snapshot_file_raises_instead_of_writing_garbage(self) -> None:
        self.daily.mkdir(parents=True)
        (self.daily / "2026-01-02.json").write_text("[1, 2]", encoding="utf-8")
        with self.assertRaises(ValueError):
            ehm.export_hub_market(self.root)
        self.assertFalse((self.root / "output/daily-watch/market-data.json").exists())

    def test_cli_bad_snapshot_exits_one_with_readable_error(self) -> None:
        # M-3：坏快照此前 CLI 直接甩 ValueError traceback。一行可读错误 + exit 1；文件不落、无 traceback
        self.daily.mkdir(parents=True)
        for content in ("{torn", "[1, 2]"):
            (self.daily / "2026-01-02.json").write_text(content, encoding="utf-8")
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(ehm.main(["--workspace-root", str(self.root)]), 1)
                self.assertEqual(ehm.main(["--workspace-root", str(self.root), "--stdout"]), 1)
            self.assertIn("看板行情导出失败", err.getvalue())
            self.assertNotIn("Traceback", err.getvalue())
        self.assertFalse((self.root / "output").exists())

    def test_cli_stdout_prints_json_without_writing(self) -> None:
        self._snapshot("2026-01-02", "600000.SH")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = ehm.main(["--workspace-root", str(self.root), "--stdout"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(buf.getvalue())["rows"][0]["ticker"], "600000.SH")
        self.assertFalse((self.root / "output").exists())

    def test_cli_default_writes_and_prints_summary(self) -> None:
        self._snapshot("2026-01-02", "600000.SH")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            rc = ehm.main(["--workspace-root", str(self.root)])
        self.assertEqual(rc, 0)
        summary = json.loads(buf.getvalue())
        self.assertEqual(summary["rows"], 1)
        self.assertEqual(summary["generated_at"], AS_OF)
        self.assertEqual(summary["market_data_path"],
                         str((self.root / "output/daily-watch/market-data.json").resolve()))

    def test_cli_without_snapshot_exits_one(self) -> None:
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(ehm.main(["--workspace-root", str(self.root)]), 1)
            self.assertEqual(ehm.main(["--workspace-root", str(self.root), "--stdout"]), 1)


class ReportHookTests(unittest.TestCase):
    """日报主流程接线：持久化钩子之后导出；失败隔离；stdout 契约不变。"""

    def _run_main(self, root: Path) -> tuple[int, dict]:
        """与 test_daily_report_table_shape.MainJsonShapeCountTests 同款 patch（不碰网络与真实 workspace）。"""
        buf = io.StringIO()
        report_path = root / "report.md"

        def fake_build_report(*_args, **_kwargs):
            report_path.write_text("| a | b |\n|---|---|---|\n| 1 | 2 |\n", encoding="utf-8")
            return report_path

        argv = sys.argv
        sys.argv = ["generate_daily_report.py"]
        try:
            with patch.object(gdr, "find_workspace_root", return_value=root), \
                    patch.object(gdr, "resolve_config_dir", return_value=root), \
                    patch.object(gdr, "load_env_file", return_value={}), \
                    patch.object(gdr, "load_config", return_value={"hypothesis_tracking": {"enabled": False}}), \
                    patch.object(gdr, "load_template", return_value="# t"), \
                    patch.object(gdr, "run_json_script", return_value={}), \
                    patch.object(gdr, "fetch_macro_or_degrade", return_value=({}, None)), \
                    patch.object(gdr, "_persist_market_data_hook"), \
                    patch.object(gdr, "build_report", side_effect=fake_build_report), \
                    contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
                rc = gdr.main()
        finally:
            sys.argv = argv
        return rc, json.loads(buf.getvalue())

    def test_report_source_wires_export_after_persist_hook(self) -> None:
        source = (REPO_ROOT / "tools/daily-watch/scripts/generate_daily_report.py").read_text(encoding="utf-8")
        persist = source.index("_persist_market_data_hook(market_data, macro_meta=macro_meta)")
        export = source.index("_export_hub_market_hook(workspace_root)")
        self.assertLess(persist, export)
        self.assertIn("def _export_hub_market_hook(", source)

    def test_main_exports_market_data_from_persisted_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            daily = root / "data/market/daily"
            daily.mkdir(parents=True)
            (daily / "2026-01-02.json").write_text(json.dumps(_wrapper([_quote("600000.SH")])), encoding="utf-8")
            rc, payload = self._run_main(root)
            target = root / "output/daily-watch/market-data.json"
            self.assertEqual(rc, 0)
            self.assertEqual(set(payload), {"report_path", "table_shape_issues"})  # stdout 契约不变
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["rows"][0]["ticker"], "600000.SH")

    def test_main_without_snapshot_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rc, payload = self._run_main(root)
            self.assertEqual(rc, 0)
            self.assertEqual(payload["table_shape_issues"], 0)
            self.assertFalse((root / "output").exists())

    def test_export_failure_never_blocks_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stderr = io.StringIO()
            argv = sys.argv
            sys.argv = ["generate_daily_report.py"]

            def fake_build_report(*_args, **_kwargs):
                path = root / "report.md"
                path.write_text("| a | b |\n|---|---|---|\n| 1 | 2 |\n", encoding="utf-8")
                return path

            try:
                with patch.object(gdr, "find_workspace_root", return_value=root), \
                        patch.object(gdr, "resolve_config_dir", return_value=root), \
                        patch.object(gdr, "load_env_file", return_value={}), \
                        patch.object(gdr, "load_config", return_value={"hypothesis_tracking": {"enabled": False}}), \
                        patch.object(gdr, "load_template", return_value="# t"), \
                        patch.object(gdr, "run_json_script", return_value={}), \
                        patch.object(gdr, "fetch_macro_or_degrade", return_value=({}, None)), \
                        patch.object(gdr, "_persist_market_data_hook"), \
                        patch.object(gdr, "build_report", side_effect=fake_build_report), \
                        patch.object(ehm, "export_hub_market", side_effect=RuntimeError("boom")), \
                        contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(stderr):
                    rc = gdr.main()
            finally:
                sys.argv = argv
            self.assertEqual(rc, 0)
            self.assertIn("hub market export failed (report continues): boom", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
