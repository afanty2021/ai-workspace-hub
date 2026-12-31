"""update_cross_asset_history 单测（Q-20261109-04 C1）：全封闭不联网。

覆盖：klines 解析（7 列/坏行/amount 指纹）、beg 增量判定（浅 series 全窗口）、
batch 档权威覆盖快照行、节流重试的请求侧效果（mock 计数）、
Nasdaq 历史主源（^SOX/^IXIC 深度受限与预算迁移的票级覆盖：解析/合流/东财降级/main 分发）、
新浪全球期货日线主源（XAUUSD=X 无东财 secid + HG00Y 带东财降级：JSONP 解析/合流/
无降级 fail/降级 ×100 scale）、
腾讯 ifzq / 中证官网 / FRED 主源（Q-20261225-02 全做：解析/链式降级/源链分发）。
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch

import _test_paths  # noqa: F401
import update_cross_asset_history as ucah


def _kline_response(klines: list[str]) -> MagicMock:
    mock = MagicMock()
    mock.raise_for_status.return_value = None
    mock.json.return_value = {"data": {"klines": klines}}
    return mock


def _nasdaq_response(rows: list[dict]) -> MagicMock:
    mock = MagicMock()
    mock.raise_for_status.return_value = None
    mock.json.return_value = {"data": {"symbol": "SOX", "totalRecords": len(rows),
                                       "tradesTable": {"rows": rows}}}
    return mock


class KlinePriceScaleTests(unittest.TestCase):
    """2026-11-18 HG00Y 修根：push2his kline（美元/磅）入库前 ×100 归一到
    快照口径（美分/磅）；只动 eastmoney-kline 指纹行的价格字段。"""

    @staticmethod
    def _kline_row(**over: float) -> dict:
        base = {"date": "2026-11-17", "open": 5.984, "close": 5.97,
                "high": 6.0185, "low": 5.953, "volume": 16886.0,
                "amount": 0.0, "source": "eastmoney-kline"}
        base.update(over)
        return base

    def test_hg00y_kline_prices_x100(self) -> None:
        row = self._kline_row()
        ucah.apply_kline_price_scale("HG00Y", [row])
        self.assertAlmostEqual(row["close"], 597.0, places=6)
        self.assertAlmostEqual(row["open"], 598.4, places=6)
        self.assertAlmostEqual(row["high"], 601.85, places=6)
        self.assertAlmostEqual(row["low"], 595.3, places=6)
        self.assertEqual(row["volume"], 16886.0)  # 量纲不同不 scale
        self.assertEqual(row["amount"], 0.0)
        self.assertEqual(row["source"], "eastmoney-kline")

    def test_other_ticker_untouched(self) -> None:
        row = self._kline_row()
        ucah.apply_kline_price_scale("^GSPC", [row])
        self.assertEqual(row["close"], 5.97)

    def test_non_kline_source_row_untouched(self) -> None:
        row = self._kline_row(source="nasdaq-historical", volume=None, amount=None)
        ucah.apply_kline_price_scale("HG00Y", [row])
        self.assertEqual(row["close"], 5.97)


class ParseKlinesTests(unittest.TestCase):
    def test_seven_column_row_with_amount_fingerprint(self) -> None:
        rows = ucah.parse_klines(["2026-11-05,9806.31,9011.14,9838.13,8997.39,0,0"])
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["date"], "2026-11-05")
        self.assertEqual(row["close"], 9011.14)  # H1 档案基准日
        self.assertEqual(row["amount"], 0.0)     # 恒非 None = batch 写者指纹
        self.assertEqual(row["source"], "eastmoney-kline")

    def test_short_and_garbage_lines_skipped(self) -> None:
        rows = ucah.parse_klines(["2026-11-05,1,2,3", "bad,line,with,words,not,numbers,here",
                                  "2026-11-06,1.0,2.0,3.0,0.5,10,20"])
        self.assertEqual(len(rows), 1)

    def test_data_null_returns_empty(self) -> None:
        self.assertEqual(ucah.parse_klines([]), [])


class IncrementalBegHealTests(unittest.TestCase):
    """Q-20261123-08：beg 回撤到尾部回看窗内最早的快照源行（补集语义）。

    病灶=限流夜 kline 整批失败后，尾行被次日快照行顶替，beg 越过孤儿日期永不
    重拉（DX 11-12/13/18 孤儿行，账本回放坐实近 10 晚 7 晚失败）。
    """

    @staticmethod
    def _row(d: str, source: str) -> dict:
        return {"date": d, "close": 100.0, "source": source}

    def test_recedes_to_earliest_stale_row(self) -> None:
        rows = [self._row("2024-01-02", "eastmoney-kline"),
                self._row("2026-11-16", "eastmoney-kline"),
                self._row("2026-11-17", "eastmoney-kline"),
                self._row("2026-11-18", "sina"),        # 字面形态（DX 孤儿）
                self._row("2026-11-19", "eastmoney-kline"),
                self._row("2026-11-20", "eastmoney-kline"),
                self._row("2026-11-23", "eastmoney")]   # 无关键词形态（^TNX 快照）
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261118")

    def test_eastmoney_snapshot_row_alone_recedes(self) -> None:
        # 唯一脏行非 sina 且不在尾行——锁「补集语义」本身，防退化成字面白名单/黑名单，
        # 也与尾行锚定区分（脏行后还有收盘行，beg 仍须回撤）
        rows = [self._row("2024-01-02", "eastmoney-kline"),
                self._row("2026-11-22", "eastmoney"),
                self._row("2026-11-24", "eastmoney-kline")]
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261122")

    def test_missing_source_field_counts_as_stale(self) -> None:
        rows = [self._row("2024-01-02", "eastmoney-kline"),
                {"date": "2026-11-19", "close": 100.0},  # source 缺失=快照族
                self._row("2026-11-20", "eastmoney-kline")]
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261119")

    def test_stays_tail_when_all_close_sources(self) -> None:
        # 三族收盘写者指纹换位混排都不触发回撤——kline 到货日不需要重拉
        rows = [self._row("2024-01-02", "eastmoney-kline"),
                self._row("2026-11-19", "nasdaq-historical"),
                self._row("2026-11-20", "sina-global"),
                self._row("2026-11-23", "eastmoney-kline")]
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261123")

    def test_stale_beyond_lookback_ignored(self) -> None:
        # 越窗存量不回拉（batch 档对历史行默认拒改，回拉也白拉）——走显式 --force
        rows = [self._row("2024-01-02", "eastmoney-kline")]
        rows += [self._row(f"2026-11-{d:02d}", "sina") for d in range(1, 9)]
        rows += [self._row(f"2026-11-{d:02d}", "eastmoney-kline") for d in range(10, 26)]
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261125")

    def test_empty_rows_full_window(self) -> None:
        self.assertEqual(ucah.incremental_beg([], "20240101"), "20240101")

    def test_shallow_series_keeps_full_window(self) -> None:
        rows = [self._row("2026-11-22", "sina"), self._row("2026-11-23", "sina")]
        self.assertEqual(ucah.incremental_beg(rows, "20240101"), "20240101")


class UpdateTickerTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _write_series(self, ticker: str, lines: list[str]) -> None:
        # 走真实 io 层格式：快照行 amount=None（钩子指纹）
        target = self.root / "market" / "series"
        target.mkdir(parents=True)
        (target / f"{ticker}.jsonl").write_text("".join(lines), encoding="utf-8")

    @patch("update_cross_asset_history.requests.get", return_value=_kline_response([
        "2026-11-05,9806.31,9011.14,9838.13,8997.39,0,0",
        "2026-11-06,9495.21,9390.25,9627.26,9221.35,0,0",
    ]))
    def test_batch_overwrites_snapshot_same_day(self, mock_get) -> None:
        # 快照钩子先写过 11-06 盘中值（amount=None、close=9500.0 盘中）
        self._write_series("^SOX", [
            '{"date": "2026-11-05", "close": 9011.14, "volume": null, "amount": null, "source": "eastmoney"}\n',
            '{"date": "2026-11-06", "close": 9500.0, "volume": null, "amount": null, "source": "eastmoney"}\n',
        ])
        self.assertEqual(ucah.update_ticker(self.root, "^SOX", "251.SOX", force=True), "written")
        lines = (self.root / "market" / "series" / "^SOX.jsonl").read_text(
            encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        import json
        last = json.loads(lines[-1])
        self.assertEqual(last["close"], 9390.25)   # 收盘权威覆盖盘中 9500
        self.assertIsNotNone(last["amount"])       # batch 指纹写入
        # beg 参数=force 时从窗口起点（不传 today 依赖的具体值，只断言不是尾行增量）
        beg = mock_get.call_args.kwargs["params"]["beg"]
        self.assertNotEqual(beg, "20261106")

    @patch("update_cross_asset_history.requests.get", return_value=_kline_response([
        "2026-11-09,102.25,102.21,102.29,102.20,0,0",
    ]))
    def test_incremental_beg_is_tail_when_covered(self, mock_get) -> None:
        # series 首行早于窗口起点（历史完整）→ 增量模式，beg=尾行日（含当天覆盖）
        self._write_series("DX-Y.NYB", [
            '{"date": "2024-01-02", "close": 101.0, "amount": 0.0, "source": "eastmoney-kline"}\n'
            '{"date": "2026-11-06", "close": 102.30, "amount": 0.0, "source": "eastmoney-kline"}\n',
        ])
        ucah.update_ticker(self.root, "DX-Y.NYB", "100.UDI", backfill_days=800)
        beg = mock_get.call_args.kwargs["params"]["beg"]
        self.assertEqual(beg, "20261106")

    @patch("update_cross_asset_history.requests.get", return_value=_kline_response([
        "2026-11-18,103.5,103.76,103.9,103.4,0,0",
        "2026-11-19,103.76,103.94,103.98,103.59,0,0",
        "2026-11-20,103.94,103.84,103.96,103.7,0,0",
    ]))
    def test_batch_heals_orphan_snapshot_row(self, mock_get) -> None:
        # Q-20261123-08 端到端：限流夜孤儿行（sina 11-18）被回撤重拉的官方收盘愈合；
        # 当日快照行（sina 11-23，kline 尚无该日）原样保留——自愈与「美股未收」解耦
        self._write_series("DX-Y.NYB", [
            '{"date": "2024-01-02", "close": 101.0, "amount": 0.0, "source": "eastmoney-kline"}\n',
            '{"date": "2026-11-16", "close": 103.58, "amount": 0.0, "source": "eastmoney-kline"}\n',
            '{"date": "2026-11-17", "close": 103.58, "amount": 0.0, "source": "eastmoney-kline"}\n',
            '{"date": "2026-11-18", "open": 103.5625, "high": 103.8589, "low": 103.537, '
            '"close": 103.7557, "volume": null, "amount": null, "source": "sina"}\n',
            '{"date": "2026-11-19", "close": 103.94, "amount": 0.0, "source": "eastmoney-kline"}\n',
            '{"date": "2026-11-20", "close": 103.84, "amount": 0.0, "source": "eastmoney-kline"}\n',
            '{"date": "2026-11-23", "close": 103.8573, "volume": null, "amount": null, "source": "sina"}\n',
        ])
        self.assertEqual(ucah.update_ticker(self.root, "DX-Y.NYB", "100.UDI"), "written")
        self.assertEqual(mock_get.call_args.kwargs["params"]["beg"], "20261118")  # 回撤到孤儿行
        import json
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "DX-Y.NYB.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        self.assertEqual(len(rows), 7)
        healed = next(r for r in rows if r["date"] == "2026-11-18")
        self.assertEqual(healed["source"], "eastmoney-kline")  # 官方收盘口径胜出
        self.assertEqual(healed["close"], 103.76)
        self.assertIsNotNone(healed["amount"])                 # batch 写者指纹
        tail = rows[-1]
        self.assertEqual((tail["date"], tail["source"]), ("2026-11-23", "sina"))  # 未到货不动

    @patch("update_cross_asset_history.requests.get", return_value=_kline_response([
        "2026-11-09,102.25,102.21,102.29,102.20,0,0",
    ]))
    def test_shallow_series_gets_full_window(self, mock_get) -> None:
        # 浅 series（快照钩子攒几天、首行晚于窗口起点）→ 必须全窗口回补，
        # 不能只拿 1-2 行增量（2026-11-09 首跑实测 bug 的回归锁）。
        # today 注入固定值：原断言用测试侧 date.today() 对拍脚本内 date.today()，
        # 跨午夜窗口（12-31→01-01）会假红（B 席 #32 时间炸弹盘点）
        fake_today = date(2026, 11, 27)
        with patch("update_cross_asset_history.date") as fake_date:
            fake_date.today.return_value = fake_today
            ucah.update_ticker(self.root, "^SOX", "251.SOX", backfill_days=800)
        beg = mock_get.call_args.kwargs["params"]["beg"]
        self.assertEqual(beg[:4], (fake_today - timedelta(days=800)).strftime("%Y"))  # 全窗口起点

    @patch("update_cross_asset_history.requests.get", return_value=_kline_response([]))
    def test_empty_klines_returns_empty(self, mock_get) -> None:
        self.assertEqual(ucah.update_ticker(self.root, "^IXIC", "100.NDX", force=True), "empty")

    def test_tickers_validation_rejects_unknown_ticker(self) -> None:
        # XAUUSD=X 已合法（sina 源族，见 SinaSourceTests）；未知票仍拒绝。
        # 封闭性教训（2026-11-09）：本测试曾裸跑 main——真打新浪+把真实 data root
        # 的 XAUUSD=X 回补了。main 类测试必须 mock 网络与 data root。
        with tempfile.TemporaryDirectory() as tmp:
            with patch("update_cross_asset_history.requests.get",
                       return_value=_kline_response([])), \
                    patch("market_data_io.resolve_data_root", return_value=Path(tmp)):
                with self.assertRaises(SystemExit):
                    ucah.main(["--tickers", "600276.SH"])  # A 股票不属于本脚本


class ThrottleRetryTests(unittest.TestCase):
    def test_retry_once_then_raise(self) -> None:
        import requests as _rq
        with patch("update_cross_asset_history.requests.get",
                   side_effect=_rq.exceptions.ConnectionError("peer closed")) as mock_get, \
                patch("update_cross_asset_history.time.sleep") as mock_sleep:
            with self.assertRaises(RuntimeError):
                ucah.fetch_kline_rows("251.SOX", "20260101")
        self.assertEqual(mock_get.call_count, 2)   # 1 次 + 重试 1 次
        mock_sleep.assert_called()                 # 重试前退避


def _nasdaq_row(day: str, close: str, o: str, h: str, lo: str) -> dict:
    return {"date": day, "close": close, "volume": "--", "open": o, "high": h, "low": lo}


class ParseNasdaqHistoryTests(unittest.TestCase):
    def test_comma_dates_desc_order_and_fingerprint(self) -> None:
        # API 返回新→旧；解析后必须升序（series 文件按日期升序追加）
        rows = ucah.parse_nasdaq_history([
            _nasdaq_row("11/06/2026", "9,390.25", "9,495.21", "9,627.26", "9,221.35"),
            _nasdaq_row("11/05/2026", "9,011.14", "9,806.31", "9,838.13", "8,997.39"),
        ])
        self.assertEqual([r["date"] for r in rows], ["2026-11-05", "2026-11-06"])
        self.assertEqual(rows[0]["close"], 9011.14)  # H1 档案基准日
        self.assertIsNone(rows[0]["volume"])          # 指数 "--" → None
        self.assertIsNone(rows[0]["amount"])          # 无官方成交额
        self.assertEqual(rows[0]["source"], "nasdaq-historical")  # 写者指纹

    def test_bad_rows_skipped(self) -> None:
        rows = ucah.parse_nasdaq_history([
            {"date": "bad/date", "close": "1,0", "volume": "--",
             "open": "1", "high": "1", "low": "1"},
            {"date": "11/06/2026", "close": "", "volume": "--",
             "open": "9,495.21", "high": "9,627.26", "low": "9,221.35"},  # close 缺失
            _nasdaq_row("11/06/2026", "9,390.25", "9,495.21", "9,627.26", "9,221.35"),
        ])
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["date"], "2026-11-06")

    def test_volume_na_sentinel_keeps_valid_row(self) -> None:
        # Nasdaq 对个别交易日（半日市/数据缺口）volume 用 "N/A"——有效 OHLC 行
        # 不得因 volume N/A 整行丢弃（评审 M-1：哨兵元组曾缺 N/A 家族，
        # float("N/A") 抛 ValueError 会静默吞掉该日 SOX）
        rows = ucah.parse_nasdaq_history([
            {"date": "11/27/2025", "close": "9,000.00", "volume": "N/A",
             "open": "9,100.00", "high": "9,150.00", "low": "8,950.00"},
        ])
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["volume"])
        self.assertEqual(rows[0]["close"], 9000.00)


class NasdaqSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        target = self.root / "market" / "series"
        target.mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_nasdaq_source_fills_gap_and_preserves_same_day_provenance(self) -> None:
        # 东财浅历史（首行 2026-07）+ Nasdaq 全窗 → gap 合流；
        # 同日行 batch 合并 None 字段跳过 → eastmoney 的 amount 指纹保留
        (self.root / "market" / "series" / "^SOX.jsonl").write_text(
            '{"date": "2026-07-06", "close": 12900.14, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n'
            '{"date": "2026-11-06", "close": 9390.25, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n',
            encoding="utf-8")
        fake_today = date(2026, 11, 27)  # today 注入（B 席 #32：跨午夜窗口不 flaky）
        # r7 I3 窗起覆盖闸：浅 seed（首行 2026-07）+深窗 beg 需源回窗起当日行
        # （09/18/2024=fake_today−800d），否则单行样张会被判「深度不足」降级东财
        # ——真实 Nasdaq API 带 fromdate 全窗返回，此行即该形态的样张锚
        with patch("update_cross_asset_history.requests.get", return_value=_nasdaq_response([
            _nasdaq_row("09/18/2024", "12,900.14", "12,950.21", "13,000.26", "12,850.35"),
            _nasdaq_row("11/06/2026", "9,390.25", "9,495.21", "9,627.26", "9,221.35"),
            _nasdaq_row("11/05/2026", "9,011.14", "9,806.31", "9,838.13", "8,997.39"),
        ])) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date:
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "^SOX", "251.SOX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        params = mock_get.call_args.kwargs["params"]
        self.assertEqual(params["assetclass"], "index")
        self.assertEqual(params["todate"], fake_today.isoformat())
        self.assertEqual(params["fromdate"][:4],
                         (fake_today - timedelta(days=800)).strftime("%Y"))  # 全窗起点
        import json
        lines = (self.root / "market" / "series" / "^SOX.jsonl").read_text(
            encoding="utf-8").splitlines()
        by_date = {json.loads(ln)["date"]: json.loads(ln) for ln in lines}
        self.assertEqual(by_date["2026-11-05"]["source"], "nasdaq-historical")  # gap 合流
        kept = by_date["2026-11-06"]
        # 同日行：batch 权威写者按设计覆盖 source（与快照→eastmoney-kline 同机制）；
        # nasdaq 无官方量额（None）→ 东财的 volume/amount 保留
        self.assertEqual(kept["source"], "nasdaq-historical")
        self.assertEqual(kept["amount"], 0.0)
        self.assertEqual(kept["volume"], 0.0)

    def test_nasdaq_failure_falls_back_to_eastmoney(self) -> None:
        # Nasdaq 两次全炸 → 降级东财 klines（浅历史强于无）
        import requests as _rq
        self._exc = _rq.exceptions.ConnectionError("nasdaq down")
        (self.root / "market" / "series" / "^SOX.jsonl").write_text(
            '{"date": "2026-11-06", "close": 9390.25, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n',
            encoding="utf-8")
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[self._exc, self._exc,
                                _kline_response(["2026-11-06,9495.21,9390.25,9627.26,9221.35,0,0"])]) as mock_get, \
                patch("update_cross_asset_history.time.sleep"):
            status = ucah.update_ticker(self.root, "^SOX", "251.SOX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(mock_get.call_count, 3)  # nasdaq×2（含重试）+ 东财×1
        import json
        last = json.loads((self.root / "market" / "series" / "^SOX.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["source"], "eastmoney-kline")

    def test_nasdaq_empty_response_degrades_with_warning(self) -> None:
        # 200 + data:null（典型反爬形态）不算异常但等于主源失效——必须留痕
        # 再降级（评审 M-2：静默降级会让 ^SOX 长期退化回浅历史而无人察觉）
        (self.root / "market" / "series" / "^SOX.jsonl").write_text(
            '{"date": "2026-11-06", "close": 9390.25, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n',
            encoding="utf-8")
        empty = MagicMock()
        empty.raise_for_status.return_value = None
        empty.json.return_value = {"data": None}
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[empty, _kline_response(["2026-11-06,9495.21,9390.25,9627.26,9221.35,0,0"])]) as mock_get, \
                contextlib.redirect_stderr(captured):
            status = ucah.update_ticker(self.root, "^SOX", "251.SOX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(mock_get.call_count, 2)  # 空成功不重试 + 东财×1
        self.assertIn("Nasdaq 历史返回空", captured.getvalue())

class ParseSinaGlobalHistoryTests(unittest.TestCase):
    def test_jsonp_wrapper_strip_sort_and_fingerprint(self) -> None:
        # 真实外壳：/*<script>*/\nvar t=([...]);；API 新→旧返回，解析后升序
        payload = ('/*<script>location.href=\'//sina.com\';</script>*/\nvar t=('
                   '[{"date":"2026-11-06","open":"4087.480","high":"4106.790","low":"4028.270",'
                   '"close":"4070.750","volume":"0","position":"0","s":"0.000"},'
                   '{"date":"2026-11-05","open":"4064.100","high":"4146.770","low":"4057.760",'
                   '"close":"4124.030","volume":"0","position":"0","s":"0.000"}]);')
        rows = ucah.parse_sina_global_history(payload)
        self.assertEqual([r["date"] for r in rows], ["2026-11-05", "2026-11-06"])
        # 11-06 全 OHLC 与快照行逐位一致（同源族同日切口径的实证锚点）
        self.assertEqual(rows[1]["close"], 4070.75)
        self.assertEqual(rows[1]["open"], 4087.48)
        self.assertIsNone(rows[1]["volume"])   # 现货无量，与快照行 volume null 一致
        self.assertIsNone(rows[1]["amount"])
        self.assertEqual(rows[1]["source"], "sina-global")

    def test_wrapper_missing_or_garbage_returns_empty(self) -> None:
        self.assertEqual(ucah.parse_sina_global_history("var t=[];"), [])
        self.assertEqual(ucah.parse_sina_global_history("not jsonp at all"), [])
        self.assertEqual(ucah.parse_sina_global_history('var t=([{"date":"bad","open":"x"}]);'), [])


class SinaSourceTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "market" / "series").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _sina_mock(self) -> MagicMock:
        # 直接返回响应 mock（patch(return_value=X) 语义=get() 返回 X 本体，
        # 不再触发一层调用——多包一层会让 resp.text 变 child mock）。
        # 首行 2020-01-02 在 800 天回补窗外：必须被 fetch 的窗口过滤剔除
        # （评审 I-2——删过滤后 API 全史会一次性吞入，靠 len==3 锁住）
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.text = ('/*<script>*/\nvar t=('
                  '[{"date":"2026-11-05","open":"4064.100","high":"4146.770","low":"4057.760",'
                  '"close":"4124.030","volume":"0","position":"0","s":"0.000"},'
                  '{"date":"2026-11-06","open":"4087.480","high":"4106.790","low":"4028.270",'
                  '"close":"4070.750","volume":"0","position":"0","s":"0.000"},'
                  '{"date":"2026-11-09","open":"4066.570","high":"4134.070","low":"4054.250",'
                  '"close":"4128.750","volume":"0","position":"0","s":"0.000"},'
                  '{"date":"2020-01-02","open":"1520.000","high":"1530.000","low":"1510.000",'
                  '"close":"1525.000","volume":"0","position":"0","s":"0.000"}]);')
        return resp

    def test_sina_source_fills_gap_and_overwrites_snapshot_day(self) -> None:
        # 快照钩子行（sina 实时、volume null）+ 新浪日线全窗 → gap 合流；
        # 同日 batch 权威覆盖 source（与东财/Nasdaq 族同机制）。
        # r7 复查 M9 告警断言：浅 seed（首行晚于窗起）下本发实走 M1 全窗源接受
        # 路径（首行 2026-11-05 晚于窗起=窗内无该源数据）——告警断言钉住实际
        # 触发路径，防测试名与路径漂移无人察觉（B 席时钟盘点观察条落地）
        (self.root / "market" / "series" / "XAUUSD=X.jsonl").write_text(
            '{"date": "2026-11-06", "open": 4087.48, "high": 4106.79, "low": 4028.27, '
            '"close": 4070.75, "volume": null, "amount": null, "source": "sina"}\n',
            encoding="utf-8")
        fake_today = date(2026, 11, 27)  # today 注入（r8 M-9：真钟下窗起随日历漂移，
        # 2029-01-13 恰落样张首行=「接受 3 行」断言单日假红；对齐其他用例的注入惯例）
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   return_value=self._sina_mock()) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date, \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")):
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "XAUUSD=X", "",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(mock_get.call_args.kwargs["params"], {"symbol": "XAU"})
        self.assertIn("接受 3 行", captured.getvalue())
        self.assertNotIn("降级", captured.getvalue())
        import json
        lines = (self.root / "market" / "series" / "XAUUSD=X.jsonl").read_text(
            encoding="utf-8").splitlines()
        by_date = {json.loads(ln)["date"]: json.loads(ln) for ln in lines}
        self.assertEqual(len(lines), 3)
        self.assertEqual(by_date["2026-11-05"]["source"], "sina-global")  # gap 合流
        self.assertEqual(by_date["2026-11-06"]["source"], "sina-global")  # 同日权威覆盖
        self.assertEqual(by_date["2026-11-09"]["close"], 4128.75)         # 新尾行

    def test_sina_failure_without_secid_is_fail(self) -> None:
        # XAUUSD=X 无东财 secid → 新浪炸后如实计 fail（不假装降级、不空请求）
        import requests as _rq
        with patch("update_cross_asset_history.requests.get",
                   side_effect=_rq.exceptions.ConnectionError("sina down")) as mock_get, \
                patch("update_cross_asset_history.time.sleep"):
            status = ucah.update_ticker(self.root, "XAUUSD=X", "",
                                        backfill_days=800)
        self.assertEqual(status, "fail")
        self.assertEqual(mock_get.call_count, 2)  # 1 次 + 重试 1 次，未再打东财

    def test_main_accepts_xau_ticker_and_dispatches_sina(self) -> None:
        # --tickers 白名单扩新浪族；分发走 symbol 参数（非东财 klt）
        with patch("update_cross_asset_history.requests.get",
                   return_value=self._sina_mock()) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "XAUUSD=X"])
        self.assertEqual(mock_get.call_args.kwargs["params"], {"symbol": "XAU"})
        with self.assertRaises(SystemExit):
            ucah.main(["--tickers", "600276.SH"])

    def test_main_rejects_empty_tickers_string(self) -> None:
        # r8 M-10：--tickers ""（空串）旧 `if args.tickers` 判 falsy 静默放成全量
        # 14 票真网络请求——空串与空格/尾逗号/未知票同口径 fail-loud exit 2
        with patch("update_cross_asset_history.requests.get") as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            with self.assertRaises(SystemExit) as ctx:
                ucah.main(["--tickers", ""])
        self.assertEqual(ctx.exception.code, 2)
        mock_get.assert_not_called()  # 白名单校验先于任何请求


    def test_main_dispatch_routes_sox_to_nasdaq_and_tnx_to_fred(self) -> None:
        # main 按 HISTORY_SOURCE_CHAINS 分发：^SOX 出 Nasdaq index 参数、^TNX 出
        # FRED id 参数（Q-20261225-02）（resolve_data_root 在 main 内局部 import
        # → patch 源模块 market_data_io）。r7 I3 窗起覆盖闸后，空 series 深窗下
        # 单行样张=浅返回会沿链降级——mock 走 side_effect〔主源浅返回→东财样张〕，
        # 分发断言取 call_args_list[0]（首调=主源）。
        with patch("update_cross_asset_history.requests.get", side_effect=[
                _nasdaq_response([
                    _nasdaq_row("11/06/2026", "9,390.25", "9,495.21", "9,627.26", "9,221.35"),
                ]),
                _kline_response(["2026-11-10,1,2,3,4,0,0"]),
        ]) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "^SOX"])
        self.assertIn("assetclass", mock_get.call_args_list[0].kwargs["params"])
        fred_resp = MagicMock()
        fred_resp.raise_for_status.return_value = None
        fred_resp.text = "DATE,VALUE\n2026-11-06,4.64\n"
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[fred_resp,
                                _kline_response(["2026-11-10,1,2,3,4,0,0"])]) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "^TNX"])
        self.assertEqual(mock_get.call_args_list[0].kwargs["params"]["id"], "DGS10")

    def test_gspc_dji_tencent_primary_with_eastmoney_secid_fallback(self) -> None:
        # Q-20261225-02：^GSPC/^DJI 主源迁腾讯 usINX/usDJI，东财 secid 降为链尾
        # 兜底——原 max 评审 I-1 的 secid 锁（100.SPX/100.DJIA；100.DJI/100.SP500
        # 无效）改由降级路径锁定。--throttle 0 避免双票间真睡 3 秒。
        tc_empty = MagicMock()
        tc_empty.raise_for_status.return_value = None
        tc_empty.json.return_value = {"code": 0, "data": {"day": []}}
        em_gspc = _kline_response(["2026-11-10,7549.94,7520.93,7560.00,7510.00,0,0"])
        em_dji = _kline_response(["2026-11-10,52331.89,52231.89,52400.00,52200.00,0,0"])
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[tc_empty, em_gspc, tc_empty, em_dji]) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "^GSPC,^DJI", "--throttle", "0"])
        em_calls = [c for c in mock_get.call_args_list if "secid" in c.kwargs.get("params", {})]
        tc_calls = [c for c in mock_get.call_args_list
                    if "param" in c.kwargs.get("params", {})]
        self.assertEqual([c.kwargs["params"]["secid"] for c in em_calls],
                         ["100.SPX", "100.DJIA"])  # 降级路径仍锁历史 secid
        # 六字段 param 格式锁（12-25 修复轮实案：误写 7 字段时 API 静默返回空 day
        # 数组不报错——真实请求侧的格式契约，mock 测不出，靠此断言防复发）
        self.assertEqual([c.kwargs["params"]["param"] for c in tc_calls],
                         ["usINX,day,,,320,qfq", "usDJI,day,,,320,qfq"])

    def test_main_dispatch_routes_crude_to_eastmoney_secids(self) -> None:
        # Q-20261126-11：原油历史回补与实时接线同 secid 事实（suggest API 实证
        # 102.CL00Y / 112.B00Y；BZ00Y 无效）。锁 dict 分发防同族漂移；
        # 新浪 GlobalFuturesService 不作历史回补源（北京日切 vs 东财美盘日切，
        # 口径不同勿混——见 CROSS_ASSET_HISTORY_SECIDS 内注释）。
        with patch("update_cross_asset_history.requests.get", return_value=_kline_response([
                "2026-11-25,84.09,84.039,84.48,83.80,0,0",
        ])) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "CL=F,BZ=F", "--throttle", "0"])
        secids = [c.kwargs["params"]["secid"] for c in mock_get.call_args_list]
        self.assertEqual(secids, ["102.CL00Y", "112.B00Y"])

    def test_main_accepts_lowercase_ticker_via_upper_normalization(self) -> None:
        # r9 M-4：--tickers 大小写归一（update_cross_asset_history.py:675 `.upper()`）
        # 行为锁——删 .upper() 后小写票从接受变 fail-loud 拒绝（白名单键全大写），
        # 语义静默变化无红。小写 cl=f 归一命中 CL=F 并 dispatch 东财 102.CL00Y。
        # （定稿建议 hg00y，但 HG00Y 主源=sina 链、mock 面重；cl=f 走东财 kline
        # 与 crude 测试同构，锁的是同一 `.upper()` 归一点，等价。）
        with patch("update_cross_asset_history.requests.get",
                   return_value=_kline_response([
                       "2026-11-25,84.09,84.039,84.48,83.80,0,0",
                   ])) as mock_get, \
                patch("market_data_io.resolve_data_root", return_value=self.root):
            ucah.main(["--tickers", "cl=f", "--throttle", "0"])  # 小写→归一 CL=F
        secids = [c.kwargs["params"]["secid"] for c in mock_get.call_args_list]
        self.assertIn("102.CL00Y", secids)  # 归一后命中 CL=F 的东财 secid


class ParseTencentKlineTests(unittest.TestCase):
    """腾讯 ifzq fqkline 解析（Q-20261225-02）：day 列序 [date, open, close, high,
    low, volume]——close 第 2 列，与东财逗号串布局不同，列序错读=OHLC 静默互换。"""

    def test_column_layout_and_fingerprint(self) -> None:
        # 12-24 实测样张：usINX open 7396.35 / close 7430.93 / high 7436.59 / low 7393.87
        payload = {"code": 0, "data": {"usINX": {"day": [
            ["2026-12-24", "7396.35", "7430.93", "7436.59", "7393.87", "1107468737"],
        ]}}}
        rows = ucah.parse_tencent_kline(payload, "usINX")
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["date"], "2026-12-24")
        self.assertEqual(row["open"], 7396.35)
        self.assertEqual(row["close"], 7430.93)   # 第 2 列=close（腾讯布局锁）
        self.assertEqual(row["high"], 7436.59)
        self.assertEqual(row["low"], 7393.87)
        self.assertEqual(row["volume"], 1107468737.0)
        self.assertIsNone(row["amount"])
        self.assertEqual(row["source"], "tencent-kline")

    def test_bad_rows_and_volume_sentinels_skipped(self) -> None:
        payload = {"code": 0, "data": {"hkHSTECH": {"day": [
            ["2026-12-23", "3582.400", "bad", "3600.0", "3500.0", "1"],   # close 坏值
            ["2026-12-24", "1.0", "2.0", "3.0", "0.5", "--"],              # volume 哨兵
        ]}}}
        rows = ucah.parse_tencent_kline(payload, "hkHSTECH")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["volume"])
        self.assertEqual(rows[0]["date"], "2026-12-24")

    def test_empty_and_malformed_payload_return_empty(self) -> None:
        self.assertEqual(ucah.parse_tencent_kline({"code": 0, "data": {"usINX": {"day": []}}}, "usINX"), [])
        self.assertEqual(ucah.parse_tencent_kline({"code": 0, "data": None}, "usINX"), [])

    def test_fetch_param_six_fields_contract(self) -> None:
        # 六字段 `code,day,start,end,count,fq` 契约锁（12-25 修复轮实案：param 误写
        # 7 字段 day,,,,320 时 API 静默返回空 day 数组不报错，mock 语法测不出
        # 真实请求侧格式——对 fetch 函数本体断言防复发）
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {"code": 0, "data": {"usINX": {"day": []}}}
        with patch("update_cross_asset_history.requests.get", return_value=resp) as mock_get:
            ucah.fetch_tencent_kline_rows("usINX", "2026-12-01", "2026-12-24")
        param = mock_get.call_args.kwargs["params"]["param"]
        self.assertEqual(param, "usINX,day,,,320,qfq")
        self.assertEqual(len(param.split(",")), 6)


class ParseCsiIndexPerfTests(unittest.TestCase):
    """中证官网 index-perf 解析（Q-20261225-02）：tradeDate YYYYMMDD→ISO、
    tradingVol（张）不混入 → volume/amount 置 None。"""

    def test_date_conversion_and_none_volume(self) -> None:
        payload = {"code": "200", "data": [{
            "tradeDate": "20261224", "indexCode": "000832", "open": 419.29,
            "high": 420.37, "low": 417.22, "close": 417.92,
            "change": -0.99, "changePct": -0.24,
            "tradingVol": 335468079.0, "tradingValue": 654.61,
        }]}
        rows = ucah.parse_csi_index_perf(payload)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["date"], "2026-12-24")
        self.assertEqual(row["close"], 417.92)   # 与腾讯 sh000832 12-24 逐位一致（探针互证）
        self.assertIsNone(row["volume"])          # tradingVol 单位（张）不混入
        self.assertIsNone(row["amount"])
        self.assertEqual(row["source"], "csi-index")

    def test_bad_rows_skipped_and_empty(self) -> None:
        rows = ucah.parse_csi_index_perf({"data": [
            {"tradeDate": "bad", "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0},
            {"tradeDate": "2026ABCD", "open": 1.0, "high": 1.0, "low": 1.0, "close": 1.0},
            # r7 Minor 3：八位非数字形态（isdigit 守卫此前无锁，变异存活 M3b）
            {"tradeDate": "20261223", "open": None, "high": 1.0, "low": 1.0, "close": 1.0},
            {"tradeDate": "20261224", "open": 1.0, "high": 2.0, "low": 0.5, "close": 1.5},
        ]})
        self.assertEqual([r["date"] for r in rows], ["2026-12-24"])
        self.assertEqual(ucah.parse_csi_index_perf({"data": []}), [])


class ParseFredCsvTests(unittest.TestCase):
    """FRED fredgraph.csv 解析（Q-20261225-02）：单值序列 OHLC 平铺、缺测 "." 跳过、
    percent 制零换算（与东财快照同刻度）。"""

    def test_flat_ohlc_and_dot_sentinel(self) -> None:
        text = ("DATE,VALUE\n"
                "2026-12-22,4.58\n"
                "2026-12-23,.\n"       # 缺测（假日/未发布）
                "2026-12-24,4.64\n"
                "not-a-date,oops\n")
        rows = ucah.parse_fred_csv(text)
        self.assertEqual([r["date"] for r in rows], ["2026-12-22", "2026-12-24"])
        row = rows[-1]
        self.assertEqual((row["open"], row["high"], row["low"], row["close"]),
                         (4.64, 4.64, 4.64, 4.64))  # 单值平铺展开
        self.assertIsNone(row["volume"])
        self.assertIsNone(row["amount"])
        self.assertEqual(row["source"], "fred")

    def test_header_only_and_empty_value(self) -> None:
        self.assertEqual(ucah.parse_fred_csv("DATE,VALUE\n"), [])
        self.assertEqual(ucah.parse_fred_csv("DATE,VALUE\n2026-12-24,\n"), [])


class SourceChainTests(unittest.TestCase):
    """Q-20261225-02 源链行为：非东财源失败/空→沿链降级（留痕），东财异常上抛
    （main 计 fail），HG00Y 新浪行不 ×100、东财降级行 ×100。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        (self.root / "market" / "series").mkdir(parents=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_hg00y_sina_failure_degrades_eastmoney_with_x100(self) -> None:
        # 新浪两次全炸 → 东财兜底 → kline 行 ×100 scale（美元/磅→美分/磅）保留
        import requests as _rq
        exc = _rq.exceptions.ConnectionError("sina down")
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[exc, exc,
                                _kline_response(["2026-12-24,5.51,5.52,5.55,5.48,0,0"])]) as mock_get, \
                patch("update_cross_asset_history.time.sleep"):
            status = ucah.update_ticker(self.root, "HG00Y", "101.HG00Y",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        em_calls = [c for c in mock_get.call_args_list
                    if "secid" in c.kwargs.get("params", {})]
        self.assertEqual(em_calls[0].kwargs["params"]["secid"], "101.HG00Y")
        last = json.loads((self.root / "market" / "series" / "HG00Y.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual(last["source"], "eastmoney-kline")
        self.assertAlmostEqual(last["close"], 552.0)  # 5.52 ×100
        self.assertIsNotNone(last["amount"])          # batch 指纹

    def test_hg00y_sina_rows_not_scaled(self) -> None:
        # 新浪美分/磅与序列口径一致——source 指纹过滤保证 ×100 只动 eastmoney-kline 行。
        # r7 I3 窗起覆盖闸：seed 深首行（2024-01-02，窗起之前→series 判「深」、
        # beg=尾行 12-22）+新浪样张补 12-22 行满足「首行==窗起」——单行 seed 会
        # 被浅 series 分支强制全窗 beg，12-23 起的浅返回仍会降级东财
        (self.root / "market" / "series" / "HG00Y.jsonl").write_text(
            '{"date": "2024-01-02", "close": 500.0, "volume": null, "amount": null, "source": "sina-global"}\n'
            '{"date": "2026-12-22", "open": 549.5, "high": 552.0, "low": 548.0, '
            '"close": 550.0, "volume": null, "amount": null, "source": "sina"}\n',
            encoding="utf-8")
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.text = ('/*<script>*/\nvar t=('
                     '[{"date":"2026-12-22","open":"549.500","high":"552.000","low":"548.000",'
                     '"close":"550.000","volume":"0","position":"0","s":"0.000"},'
                     '{"date":"2026-12-23","open":"549.000","high":"553.000","low":"545.000",'
                     '"close":"551.000","volume":"0","position":"0","s":"0.000"},'
                     '{"date":"2026-12-24","open":"550.050","high":"554.800","low":"547.300",'
                     '"close":"551.000","volume":"0","position":"0","s":"0.000"}]);')
        with patch("update_cross_asset_history.requests.get", return_value=resp):
            status = ucah.update_ticker(self.root, "HG00Y", "101.HG00Y",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "HG00Y.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["close"] for r in rows],
                         [500.0, 550.0, 551.0, 551.0])  # 无 ×100（首行=seed 深锚）
        self.assertEqual({r["source"] for r in rows}, {"sina-global"})
        self.assertTrue(all(r["amount"] is None for r in rows))

    def test_000832_chain_csi_then_tencent_no_em_on_success(self) -> None:
        # 中证两次全炸 → 腾讯 sh000832 接管（链尾东财不触发=预算零消耗）。
        # r7 I3 窗起覆盖闸：seed 深首行+尾行 12-22 使 beg=12-22，腾讯样张补 12-22
        # 行满足「首行==窗起」（单行 seed 会被浅 series 分支强制全窗 beg，12-23
        # 单行浅返回会降级东财，见 I3 专测）
        import requests as _rq
        exc = _rq.exceptions.ConnectionError("csi down")
        (self.root / "market" / "series" / "000832.jsonl").write_text(
            '{"date": "2024-01-02", "close": 420.0, "volume": null, "amount": null, "source": "csi-index"}\n'
            '{"date": "2026-12-22", "open": 423.4, "high": 424.0, "low": 421.0, '
            '"close": 422.52, "volume": null, "amount": null, "source": "csi-index"}\n',
            encoding="utf-8")
        tc_resp = MagicMock()
        tc_resp.raise_for_status.return_value = None
        tc_resp.json.return_value = {"code": 0, "data": {"sh000832": {"day": [
            ["2026-12-22", "423.440", "422.520", "424.000", "421.950", "2667580"],
            ["2026-12-23", "422.440", "418.900", "423.470", "417.950", "2667580"],
        ]}}}
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[exc, exc, tc_resp]) as mock_get:
            status = ucah.update_ticker(self.root, "000832", "1.000832",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(len(mock_get.call_args_list), 3)  # csi×2 + 腾讯×1，无东财
        last = json.loads((self.root / "market" / "series" / "000832.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["date"], last["close"], last["source"]),
                         ("2026-12-23", 418.9, "tencent-kline"))

    def test_tnx_fred_primary_flat_rows_no_em(self) -> None:
        # r7 I3 窗起覆盖闸：seed 深首行+尾行 12-22 使 beg=12-22，FRED 样张补
        # 12-22 行满足「首行==窗起」（单行 seed 会被浅 series 分支强制全窗 beg）
        (self.root / "market" / "series" / "^TNX.jsonl").write_text(
            '{"date": "2024-01-02", "close": 4.20, "volume": null, "amount": null, "source": "fred"}\n'
            '{"date": "2026-12-22", "open": 4.58, "high": 4.58, "low": 4.58, '
            '"close": 4.58, "volume": null, "amount": null, "source": "fred"}\n',
            encoding="utf-8")
        fred_resp = MagicMock()
        fred_resp.raise_for_status.return_value = None
        fred_resp.text = ("DATE,VALUE\n2026-12-22,4.58\n2026-12-23,4.58\n2026-12-24,4.64\n")
        with patch("update_cross_asset_history.requests.get",
                   return_value=fred_resp) as mock_get:
            status = ucah.update_ticker(self.root, "^TNX", "171.US10Y",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(len(mock_get.call_args_list), 1)  # FRED 单请求，无东财
        self.assertEqual(mock_get.call_args.kwargs["params"]["id"], "DGS10")
        last = json.loads((self.root / "market" / "series" / "^TNX.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["date"], last["close"], last["source"]),
                         ("2026-12-24", 4.64, "fred"))

    def test_eastmoney_primary_exception_propagates_as_fail_semantics(self) -> None:
        # 无替代源票（NQ00Y 链=("eastmoney",)）：东财炸=异常上抛（main 计 fail），
        # 不得被链循环吞成 empty——限流夜的失败可见性依赖此语义
        import requests as _rq
        with patch("update_cross_asset_history.requests.get",
                   side_effect=_rq.exceptions.ConnectionError("push2his wall")), \
                patch("update_cross_asset_history.time.sleep"):
            with self.assertRaises(RuntimeError):
                ucah.update_ticker(self.root, "NQ00Y", "103.NQ00Y", backfill_days=800)

    def test_new_close_sources_do_not_trigger_beg_recede(self) -> None:
        # 六族收盘写者指纹：腾讯/中证/FRED 行与东财/Nasdaq/新浪混排都不触发回撤
        rows = [{"date": "2024-01-02", "close": 1.0, "source": "eastmoney-kline"},
                {"date": "2026-12-22", "close": 1.0, "source": "tencent-kline"},
                {"date": "2026-12-23", "close": 1.0, "source": "csi-index"},
                {"date": "2026-12-24", "close": 1.0, "source": "fred"}]
        self.assertEqual(ucah.incremental_beg(rows, "20240601"), "20261224")
        for tag in ("tencent-kline", "csi-index", "fred"):
            self.assertIn(tag, ucah.KLINE_CLOSE_SOURCES)

    def test_chain_table_covers_all_tickets(self) -> None:
        # 链表完整性：每条链的源都有 symbol 表条目；尾=eastmoney 的票 secid 必在
        for ticker, chain in ucah.HISTORY_SOURCE_CHAINS.items():
            for source in chain:
                table = {"nasdaq": ucah.NASDAQ_HISTORY_SYMBOLS,
                         "sina": ucah.SINA_HISTORY_SYMBOLS,
                         "tencent": ucah.TENCENT_HISTORY_SYMBOLS,
                         "csi": ucah.CSI_HISTORY_INDICES,
                         "fred": ucah.FRED_HISTORY_SERIES}.get(source)
                if table is not None:
                    self.assertIn(ticker, table, f"{ticker} 缺 {source} symbol 条目")
            if chain[-1] == "eastmoney":
                self.assertIn(ticker, ucah.CROSS_ASSET_HISTORY_SECIDS)

    def test_ixic_chain_nasdaq_tencent_eastmoney(self) -> None:
        # ^IXIC 三级链锁（12-25 晚补：nasdaq 域拒连+东财预算墙双败实案的对冲路），
        # 防未来误删中段腾讯兜底
        self.assertEqual(ucah.HISTORY_SOURCE_CHAINS.get("^IXIC"),
                         ("nasdaq", "tencent", "eastmoney"))

    # ── r7 max 评审修复波（12-26 用户拍板「按报告处置建议全修」）──────────

    def test_tnx_fred_failure_degrades_to_eastmoney_secid_171us10y(self) -> None:
        # r7 C1+Minor 8 一发两用：FRED 三连败抛原始 requests.ConnectionError
        # （_get_with_retry 契约=全败抛原异常，链循环只接 RuntimeError——不包裹
        # 则异常直穿、东财尾腿零调用，A 席探针护栏下复现）；修复后东财接管，
        # secid=171.US10Y（该值锁随 9836d7b 测试改写丢失，此处补回）。
        # r7 复查 M3：capture log 锁降级留痕面——含「历史失败」且不含「历史返回空」
        #（撤 C1 包裹改吞异常→无「历史失败」立红；撤 `not errored` 守卫→双报立红）。
        # r7 复查 M6：fred URL 计数==3 锁 _get_with_retry 尝试次数
        #（_RETRY_ATTEMPTS 3→2 时 fred 只耗 2 发、东财腿重试吸收剩余 side_effect
        # 不可见，B 席 M15 变异存活实证——本断言立红）
        import requests as _rq
        exc = _rq.exceptions.ConnectionError("fred edge down")
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[exc, exc, exc,
                                _kline_response(["2026-12-24,5.02,5.0357,5.04,5.01,0,0"])]) as mock_get, \
                patch("update_cross_asset_history.time.sleep"), \
                patch("update_us_liquidity.time.sleep"), \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")):
            status = ucah.update_ticker(self.root, "^TNX", "171.US10Y",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        fred_calls = [c for c in mock_get.call_args_list
                      if "id" in c.kwargs.get("params", {})]
        self.assertEqual(len(fred_calls), 3)  # _RETRY_ATTEMPTS=3
        self.assertIn("历史失败", captured.getvalue())
        self.assertNotIn("历史返回空", captured.getvalue())
        em_calls = [c for c in mock_get.call_args_list
                    if "secid" in c.kwargs.get("params", {})]
        self.assertEqual(em_calls[0].kwargs["params"]["secid"], "171.US10Y")
        last = json.loads((self.root / "market" / "series" / "^TNX.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["date"], last["close"], last["source"]),
                         ("2026-12-24", 5.0357, "eastmoney-kline"))

    def test_default_history_tickers_dedup_and_main_smoke(self) -> None:
        # r7 I1：HG00Y 两表共有（东财降级位+新浪主源位），裸拼接曾致默认票单
        # 15 条/14 唯一——全量轮新浪双请求、ok 双计、新浪失败夜东财双倍预算。
        # helper 锁去重+覆盖；main 级烟测锁票数（fail=14=唯一票数，裸拼接回退=15）
        tickers = ucah.default_history_tickers()
        self.assertEqual(len(tickers), len(set(tickers)))
        self.assertEqual(tickers.count("HG00Y"), 1)
        self.assertEqual(
            sorted(tickers),
            sorted({**ucah.CROSS_ASSET_HISTORY_SECIDS, **ucah.SINA_HISTORY_SYMBOLS}))
        # r7 复查 M4：保序半边锁——dict 序=push2his 预算队头优先级，改 list(set())
        # 乱序去重时本断言立红（B 席 B5 变异存活实证）
        self.assertEqual(
            tickers,
            list(dict.fromkeys(
                list(ucah.CROSS_ASSET_HISTORY_SECIDS) + list(ucah.SINA_HISTORY_SYMBOLS))))
        import requests as _rq
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   side_effect=_rq.exceptions.ConnectionError("offline")), \
                patch("update_cross_asset_history.time.sleep"), \
                patch("update_us_liquidity.time.sleep"), \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")), \
                patch("market_data_io.resolve_data_root", return_value=self.root), \
                patch("batch_ledger.open_batch", return_value=None), \
                patch("batch_ledger.close_batch"):
            rc = ucah.main(["--throttle", "0"])
        self.assertEqual(rc, 1)  # 全员 fail → 非零退出（失败可见语义）
        self.assertIn("'fail': 14", captured.getvalue())
        self.assertNotIn("'fail': 15", captured.getvalue())

    def test_chain_table_exact_and_roster_covered(self) -> None:
        # r7 I2：链表完整性此前只遍历已存在链条——删某票条目后 .get(ticker,
        # ("eastmoney",)) 兜底仍全绿（变异 M8 存活形态）。反向覆盖+全表精确链序
        # 一次锁死；链条演进须随测试同笔改。不变量：链条键 ⊆ roster，且无链票
        # =恰好 5 张无低门槛替代源的 secid 票（默认 ("eastmoney",) 走 secid 表）
        roster = {**ucah.CROSS_ASSET_HISTORY_SECIDS, **ucah.SINA_HISTORY_SYMBOLS}
        self.assertTrue(set(ucah.HISTORY_SOURCE_CHAINS) <= set(roster))
        no_chain = set(roster) - set(ucah.HISTORY_SOURCE_CHAINS)
        self.assertEqual(no_chain, {"NQ00Y", "DX-Y.NYB", "HG=F", "CL=F", "BZ=F"})
        for ticker in no_chain:
            self.assertIn(ticker, ucah.CROSS_ASSET_HISTORY_SECIDS)  # 默认链可达东财
        self.assertEqual(ucah.HISTORY_SOURCE_CHAINS, {
            "^IXIC": ("nasdaq", "tencent", "eastmoney"),
            "^GSPC": ("tencent", "eastmoney"),
            "^DJI": ("tencent", "eastmoney"),
            "^SOX": ("nasdaq", "eastmoney"),
            "^TNX": ("fred", "eastmoney"),
            "HSTECH": ("tencent", "eastmoney"),
            "000832": ("csi", "tencent", "eastmoney"),
            "HG00Y": ("sina", "eastmoney"),
            "XAUUSD=X": ("sina",),
        })

    def test_hstech_tencent_primary_success_no_em(self) -> None:
        # r7 I2：HSTECH 此前零行为测试（只在腾讯解析样张里出现过）——主源腾讯
        # 成功即收笔、东财尾腿零调用。today 注入使窗起=2024-10-17，样张首行对齐
        # （r7 I3 覆盖闸：首行==窗起才收笔）
        fake_today = date(2026, 12, 26)
        tc_resp = MagicMock()
        tc_resp.raise_for_status.return_value = None
        tc_resp.json.return_value = {"code": 0, "data": {"hkHSTECH": {"day": [
            ["2024-10-17", "2000.00", "2010.00", "2020.00", "1990.00", "1"],
            ["2026-12-24", "3600.00", "3621.78", "3640.00", "3590.00", "1"],
        ]}}}
        with patch("update_cross_asset_history.requests.get",
                   return_value=tc_resp) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date:
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "HSTECH", "124.HSTECH",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(len(mock_get.call_args_list), 1)  # 东财零调用
        self.assertEqual(mock_get.call_args.kwargs["params"]["param"],
                         "hkHSTECH,day,,,320,qfq")
        last = json.loads((self.root / "market" / "series" / "HSTECH.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["date"], last["close"], last["source"]),
                         ("2026-12-24", 3621.78, "tencent-kline"))

    def test_hstech_tencent_empty_degrades_to_eastmoney(self) -> None:
        # r7 I2：HSTECH 空返回降级腿（原零行为测试的另一半）
        tc_empty = MagicMock()
        tc_empty.raise_for_status.return_value = None
        tc_empty.json.return_value = {"code": 0, "data": {"hkHSTECH": {"day": []}}}
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[tc_empty,
                                _kline_response(["2026-12-24,3600.0,3621.78,3640.0,3590.0,0,0"])]) as mock_get:
            status = ucah.update_ticker(self.root, "HSTECH", "124.HSTECH",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        em_calls = [c for c in mock_get.call_args_list
                    if "secid" in c.kwargs.get("params", {})]
        self.assertEqual(em_calls[0].kwargs["params"]["secid"], "124.HSTECH")

    def test_tencent_shallow_rows_fall_through_to_eastmoney(self) -> None:
        # r7 I3 修根锁：腾讯 usINX 全史仅 1 行（12-26 直连实测）——非空即断链曾让
        # --force/新建深窗回补被静默截断（A 席探针复现：东财 0 调用、只落 1 行）。
        # 浅返回（首行晚于窗起）必须弃浅数据降级东财全窗。today 注入使窗起
        # =2024-10-17，腾讯样张 12-24 单行→深度不足→东财 2024-10-17 起全窗接管
        fake_today = date(2026, 12, 26)
        tc_one = MagicMock()
        tc_one.raise_for_status.return_value = None
        tc_one.json.return_value = {"code": 0, "data": {"usINX": {"day": [
            ["2026-12-24", "7396.35", "7430.93", "7436.59", "7393.87", "1107468737"],
        ]}}}
        em_full = _kline_response([
            "2024-10-17,7300.0,7350.0,7400.0,7290.0,0,0",
            "2026-12-24,7396.35,7430.93,7436.59,7393.87,0,0",
        ])
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[tc_one, em_full]) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date:
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "^GSPC", "100.SPX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        em_calls = [c for c in mock_get.call_args_list
                    if "secid" in c.kwargs.get("params", {})]
        self.assertEqual([c.kwargs["params"]["secid"] for c in em_calls], ["100.SPX"])
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "^GSPC.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        self.assertEqual([r["date"] for r in rows], ["2024-10-17", "2026-12-24"])
        self.assertEqual({r["source"] for r in rows}, {"eastmoney-kline"})

    def test_shallow_source_cannot_block_stale_snapshot_heal(self) -> None:
        # r7 I3 第二形态（协调者核查探针实证）：腾讯断两晚→快照行占位→beg 回撤
        # （Q-20261123-08），腾讯恢复但只回最新 1 行时，旧代码非空即收笔=快照行
        # 永不愈合。修复后浅返回降级东财，12-21/12-22 快照行被官方收盘覆盖
        (self.root / "market" / "series" / "^GSPC.jsonl").write_text(
            '{"date": "2024-01-02", "close": 4800.0, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n'
            '{"date": "2026-12-21", "close": 7500.0, "volume": null, "amount": null, "source": "tencent"}\n'
            '{"date": "2026-12-22", "close": 7510.0, "volume": null, "amount": null, "source": "tencent"}\n',
            encoding="utf-8")
        tc_one = MagicMock()
        tc_one.raise_for_status.return_value = None
        tc_one.json.return_value = {"code": 0, "data": {"usINX": {"day": [
            ["2026-12-24", "7426.35", "7436.59", "7440.00", "7420.00", "1"],
        ]}}}
        em_heal = _kline_response([
            "2026-12-21,7410.0,7420.0,7430.0,7400.0,0,0",
            "2026-12-22,7415.0,7425.0,7435.0,7405.0,0,0",
            "2026-12-24,7425.0,7435.0,7445.0,7415.0,0,0",
        ])
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[tc_one, em_heal]):
            status = ucah.update_ticker(self.root, "^GSPC", "100.SPX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "^GSPC.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        by_date = {r["date"]: r for r in rows}
        self.assertEqual(by_date["2026-12-21"]["source"], "eastmoney-kline")  # 快照行愈合
        self.assertEqual(by_date["2026-12-22"]["close"], 7425.0)
        self.assertEqual((rows[-1]["date"], rows[-1]["source"]), ("2026-12-24", "eastmoney-kline"))

    # ── r7 复查修复波（12-26 用户拍板「Important/Minor 全修」）──────────────

    def test_fred_phantom_gap_accepts_rows_without_eastmoney(self) -> None:
        # r7 复查 M1 修根锁：东财快照钩子给美股票打的 bare 行用北京日戳——幻影
        # 日期（ET 12-25 圣诞休市）永无 K 线/FRED 行。全窗源（fred）首行晚于窗起
        # =窗起至首行间无该源数据（假日/幻影），接受写入、东财零调用——旧逻辑判
        # 「深度不足」每夜弃 fred 数据降级东财（约 15 夜/每次美东假日，预算初衷
        # 相反）。seed 三行：12-25 bare 行落回看窗 → beg 锚定幻影日（生产实态）
        (self.root / "market" / "series" / "^TNX.jsonl").write_text(
            '{"date": "2024-01-02", "close": 4.20, "volume": null, "amount": null, "source": "fred"}\n'
            '{"date": "2026-12-24", "close": 4.64, "volume": null, "amount": null, "source": "fred"}\n'
            '{"date": "2026-12-25", "close": 4.64, "volume": null, "amount": null, "source": "eastmoney"}\n',
            encoding="utf-8")
        fred_resp = MagicMock()
        fred_resp.raise_for_status.return_value = None
        fred_resp.text = "DATE,VALUE\n2026-12-28,4.40\n"
        fake_today = date(2026, 12, 30)  # to_iso 需 ≥ 12-28（fred 本地窗过滤含新行）
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   return_value=fred_resp) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date, \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")):
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "^TNX", "171.US10Y",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(len(mock_get.call_args_list), 1)  # fred 单请求，东财零调用
        self.assertIn("疑似假日/非交易日", captured.getvalue())
        self.assertIn("接受 1 行", captured.getvalue())
        self.assertIn("或该源历史起点晚于窗起", captured.getvalue())  # r9 M-9：r8 M-6 新文案半句锁
        self.assertNotIn("降级", captured.getvalue())
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "^TNX.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        self.assertEqual((rows[-1]["date"], rows[-1]["close"], rows[-1]["source"]),
                         ("2026-12-28", 4.40, "fred"))
        phantom = next(r for r in rows if r["date"] == "2026-12-25")
        self.assertEqual(phantom["source"], "eastmoney")  # 幻影行原样保留（该源日历永无此日期）

    def test_nasdaq_phantom_gap_accepts_rows_without_eastmoney(self) -> None:
        # r8 M-5 成员锁：全窗集合删 nasdaq 时本发立红（席 B B1 变异 0 红——三个
        # 全窗源里 nasdaq 唯一没有「浅返回接受」行为锁的成员，^SOX/^IXIC 幻影夜
        # 退回每夜降级东财将测试全绿）。形态=fred 幻影发的同构：bare 快照尾行锚
        # 定 beg，nasdaq 首行晚于 beg → 接受写入、东财零调用
        (self.root / "market" / "series" / "^SOX.jsonl").write_text(
            '{"date": "2024-01-02", "close": 4800.0, "volume": 0.0, "amount": 0.0, "source": "eastmoney-kline"}\n'
            '{"date": "2026-12-25", "close": 9740.0, "volume": null, "amount": null, "source": "eastmoney"}\n',
            encoding="utf-8")
        fake_today = date(2026, 12, 30)  # to_iso 需 ≥ 12-28（nasdaq 本地窗过滤含新行）
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   return_value=_nasdaq_response([
                       _nasdaq_row("12/28/2026", "9,700.00", "9,750.00", "9,800.00", "9,650.00"),
                   ])) as mock_get, \
                patch("update_cross_asset_history.date") as fake_date, \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")):
            fake_date.today.return_value = fake_today
            status = ucah.update_ticker(self.root, "^SOX", "251.SOX",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        self.assertEqual(len(mock_get.call_args_list), 1)  # nasdaq 单请求，东财零调用
        self.assertIn("疑似假日/非交易日", captured.getvalue())
        self.assertIn("接受 1 行", captured.getvalue())
        self.assertNotIn("降级", captured.getvalue())
        rows = [json.loads(x) for x in (self.root / "market" / "series" / "^SOX.jsonl")
                .read_text(encoding="utf-8").splitlines()]
        self.assertEqual((rows[-1]["date"], rows[-1]["source"]),
                         ("2026-12-28", "nasdaq-historical"))
        phantom = next(r for r in rows if r["date"] == "2026-12-25")
        self.assertEqual(phantom["source"], "eastmoney")  # 幻影行原样保留

    def test_csi_shallow_rows_fall_through_to_tencent(self) -> None:
        # r7 复查 M5：覆盖闸泛化性此前只对腾讯有行为锁（B 席 B2 变异存活——闸只
        # 对 tencent 生效时全绿）。中证腿浅返回（首行晚于窗起）必须同样弃浅降级：
        # csi=深度未证源，不随 M1 全窗源接受语义放宽，维持 I3 严格闸
        (self.root / "market" / "series" / "000832.jsonl").write_text(
            '{"date": "2024-01-02", "close": 420.0, "volume": null, "amount": null, "source": "csi-index"}\n'
            '{"date": "2026-12-22", "close": 422.52, "volume": null, "amount": null, "source": "csi-index"}\n',
            encoding="utf-8")
        csi_one = MagicMock()
        csi_one.raise_for_status.return_value = None
        csi_one.json.return_value = {"code": "200", "data": [{
            "tradeDate": "20261224", "indexCode": "000832", "open": 419.29,
            "high": 420.37, "low": 417.22, "close": 417.92,
            "change": -0.99, "changePct": -0.24,
            "tradingVol": 335468079.0, "tradingValue": 654.61,
        }]}
        tc_resp = MagicMock()
        tc_resp.raise_for_status.return_value = None
        tc_resp.json.return_value = {"code": 0, "data": {"sh000832": {"day": [
            ["2026-12-22", "423.440", "422.520", "424.000", "421.950", "2667580"],
            ["2026-12-23", "422.440", "418.900", "423.470", "417.950", "2667580"],
        ]}}}
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   side_effect=[csi_one, tc_resp]) as mock_get, \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")):
            status = ucah.update_ticker(self.root, "000832", "1.000832",
                                        backfill_days=800)
        self.assertEqual(status, "written")
        em_calls = [c for c in mock_get.call_args_list
                    if "secid" in c.kwargs.get("params", {})]
        self.assertEqual(em_calls, [])  # 腾讯接管后链尾东财零触发
        self.assertIn("深度不足", captured.getvalue())
        self.assertIn("降级 腾讯", captured.getvalue())
        last = json.loads((self.root / "market" / "series" / "000832.jsonl")
                          .read_text(encoding="utf-8").splitlines()[-1])
        self.assertEqual((last["date"], last["close"], last["source"]),
                         ("2026-12-23", 418.9, "tencent-kline"))

    def test_fred_fetch_filters_rows_outside_window(self) -> None:
        # r7 复查 M6（B 席 B6 变异存活实证的残留闭环）：fetch 层窗口过滤必须剔
        # 窗外行——删过滤则 API 侧多余行吞入，本发立红
        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.text = ("DATE,VALUE\n2026-12-19,4.50\n2026-12-22,4.58\n"
                     "2026-12-25,4.70\n")
        with patch("update_cross_asset_history.requests.get",
                   return_value=resp) as mock_get:
            rows = ucah.fetch_fred_series_rows("DGS10", "2026-12-22", "2026-12-24")
        self.assertEqual([r["date"] for r in rows], ["2026-12-22"])
        self.assertEqual(mock_get.call_args.kwargs["params"],
                         {"id": "DGS10", "cosd": "2026-12-22", "coed": "2026-12-24"})

    def test_tickers_whitelist_dedup(self) -> None:
        # r7 复查 M7：--tickers 白名单路径此前不去重（HG00Y,HG00Y 双请求双计 ok，
        # 病理同 I1 默认票单裸拼接）——dict.fromkeys 收口后 fail=1、重复票零双计
        import requests as _rq
        captured = io.StringIO()
        with patch("update_cross_asset_history.requests.get",
                   side_effect=_rq.exceptions.ConnectionError("offline")), \
                patch("update_cross_asset_history.time.sleep"), \
                patch("update_us_liquidity.time.sleep"), \
                patch("update_cross_asset_history.log",
                      side_effect=lambda m: captured.write(str(m) + "\n")), \
                patch("market_data_io.resolve_data_root", return_value=self.root), \
                patch("batch_ledger.open_batch", return_value=None), \
                patch("batch_ledger.close_batch"):
            rc = ucah.main(["--tickers", "HG00Y,HG00Y", "--throttle", "0"])
        self.assertEqual(rc, 1)
        self.assertIn("'fail': 1", captured.getvalue())
        self.assertNotIn("'fail': 2", captured.getvalue())


class CsiConvertibleIndex000832Tests(unittest.TestCase):
    """000832 中证转债接线锁（R20261216-02/Q-20261216-02③，2026-12-16）：两表同
    secid + 只走东财 kline——mootdx/TDX 的 000832 是另一只指数（12-16 实测 level
    ~1136 ≠ CSI 428），禁入影子序列。"""

    def test_history_table_entry(self) -> None:
        self.assertEqual(ucah.CROSS_ASSET_HISTORY_SECIDS.get("000832"), "1.000832")

    def test_history_chain_primary_is_csi(self) -> None:
        # Q-20261225-02：主源迁中证官网（发行方权威），secid 条目降为链尾兜底
        self.assertEqual(ucah.HISTORY_SOURCE_CHAINS.get("000832"),
                         ("csi", "tencent", "eastmoney"))

    def test_realtime_table_entry_identical(self) -> None:
        import fetch_market_data as fmd
        self.assertEqual(fmd.EASTMONEY_GLOBAL_SYMBOLS.get("000832"),
                         ucah.CROSS_ASSET_HISTORY_SECIDS.get("000832"))

    def test_forbidden_in_core_indices_shadow_guard(self) -> None:
        # r5 A-M11：影子序列防护第三层（前两层=清单制 _CORE_INDICES+裸码禁入
        # _cn_quote_symbol）此前无测试锁——未来误把 000832 加进核心指数清单直接红
        # （TDX 同码是另一只指数，level ~1136 ≠ CSI 428）
        # r6 I-3 实修（2026-12-25）：初版断言 `assertNotIn("000832", ums._CORE_INDICES)`
        # 系空锁——清单元素是 dict，字符串与 dict 永不相等恒绿（席 A 变异 M9 零杀）；
        # 改取 code 字段列表后 M9 形态立红（本会话变异复验）。
        import update_market_series as ums
        self.assertNotIn("000832", [d.get("code") for d in ums._CORE_INDICES])


if __name__ == "__main__":
    unittest.main()
