"""FMP v3→stable 端点迁移单测（Q-20261209-01 D-C 换钥匙随迁）：全封闭不联网。

背景：FMP 2025-08-31 起新账户只认 /stable 现行端点，仓内 v3 路径参数式全族
对新户 403、批量 symbol 是付费档特性（402）。覆盖：基址、字段名归一
（changePercentage/marketCap/exchange → v3 下游读取面）、quote 逐只并发退化、
earnings-calendar 连字符拼写 + epsActual/revenueActual 映射、profile 映射、
macro _stable_to_v3_rows、check_setup 自检 URL 与无 /api/v3 残留契约。
"""

from __future__ import annotations

import io
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

import _test_paths  # noqa: F401
import fetch_macro_data as fmd
import fetch_market_data as fm

# 12-09 stable/quote?symbol=NVDA 实测行骨架（字段名即断言对象）
_STABLE_QUOTE_ROW = {
    "symbol": "NVDA", "name": "NVIDIA Corporation", "price": 184.31,
    "changePercentage": 1.31, "change": 2.39, "volume": 37178375,
    "dayLow": 348.16, "dayHigh": 354.6, "open": 350.63,
    "previousClose": 349.46, "timestamp": 1796763601,
    "exchange": "NASDAQ", "marketCap": 5145125410000,
}


class BaseUrlTests(unittest.TestCase):
    def test_base_urls_point_to_stable(self) -> None:
        self.assertEqual(fm.FMP_BASE_URL, "https://financialmodelingprep.com/stable")
        self.assertEqual(fmd.FMP_BASE, "https://financialmodelingprep.com/stable")


class StableToV3Tests(unittest.TestCase):
    def test_quote_row_field_mapping(self) -> None:
        row = fm._stable_to_v3(dict(_STABLE_QUOTE_ROW))
        self.assertEqual(row["changesPercentage"], 1.31)
        self.assertEqual(row["changePercentage"], 1.31)  # 原键保留不删
        self.assertEqual(row["mktCap"], 5145125410000)
        self.assertEqual(row["exchangeShortName"], "NASDAQ")
        self.assertEqual(row["price"], 184.31)

    def test_v3_shaped_row_untouched(self) -> None:
        row = {"symbol": "X", "changesPercentage": 2.0, "mktCap": 5,
               "exchangeShortName": "NMS"}
        out = fm._stable_to_v3(dict(row))
        self.assertEqual(out["changesPercentage"], 2.0)
        self.assertEqual(out["mktCap"], 5)
        self.assertEqual(out["exchangeShortName"], "NMS")
        self.assertNotIn("marketCap", out)

    def test_macro_rows_mapping_and_passthrough(self) -> None:
        rows = fmd._stable_to_v3_rows([dict(_STABLE_QUOTE_ROW), "scalar"])
        self.assertEqual(rows[0]["changesPercentage"], 1.31)
        self.assertEqual(rows[1], "scalar")
        self.assertEqual(fmd._stable_to_v3_rows({"error": "x"}), {"error": "x"})


class QuoteFetchTests(unittest.TestCase):
    def test_single_url_shape_and_normalization(self) -> None:
        captured: dict[str, str] = {}

        def fake_request_json(url: str):
            captured["url"] = url
            return [dict(_STABLE_QUOTE_ROW)]

        with patch("fetch_market_data.request_json", side_effect=fake_request_json):
            rows = fm.fetch_fmp_quote_single("NVDA", "k0")
        self.assertEqual(
            captured["url"], f"{fm.FMP_BASE_URL}/quote?symbol=NVDA&apikey=k0"
        )
        self.assertEqual(rows[0]["changesPercentage"], 1.31)

    def test_non_list_payload_degrades_to_empty(self) -> None:
        with patch("fetch_market_data.request_json",
                   return_value={"Error Message": "x"}):
            self.assertEqual(fm.fetch_fmp_quote_single("NVDA", "k0"), [])

    def test_fan_out_per_ticker(self) -> None:
        calls: list[str] = []

        def fake_single(ticker: str, api_key: str):
            calls.append(ticker)
            return [{"symbol": ticker, "changePercentage": 1.0}]

        with patch("fetch_market_data.fetch_fmp_quote_single",
                   side_effect=fake_single):
            quotes = fm.fetch_fmp_quotes(["NVDA", "AAPL"], "k0", 4)
        self.assertEqual(sorted(calls), ["AAPL", "NVDA"])
        self.assertEqual(len(quotes), 2)

    def test_one_ticker_failure_does_not_kill_others(self) -> None:
        def fake_single(ticker: str, api_key: str):
            if ticker == "BAD":
                raise RuntimeError("boom")
            return [{"symbol": ticker}]

        with patch("fetch_market_data.fetch_fmp_quote_single",
                   side_effect=fake_single):
            quotes = fm.fetch_fmp_quotes(["BAD", "GOOD"], "k0", 2)
        self.assertEqual([q["symbol"] for q in quotes], ["GOOD"])

    def test_empty_and_no_key_short_circuit(self) -> None:
        self.assertEqual(fm.fetch_fmp_quotes([], "k0", 4), [])
        with patch("fetch_market_data.fetch_fmp_quote_single") as mock_single:
            self.assertEqual(fm.fetch_fmp_quotes(["NVDA"], "", 4), [])
        mock_single.assert_not_called()


class EarningsCalendarTests(unittest.TestCase):
    WATCHLIST = {
        "NVDA": {"ticker": "NVDA", "name": "NVIDIA", "market": "US",
                 "category": "科技"},
    }

    def test_stable_path_and_field_mapping(self) -> None:
        captured: dict[str, str] = {}

        def fake_request_json(url: str):
            captured["url"] = url
            return [
                {"symbol": "NVDA", "date": "2026-12-10", "epsActual": 5.01,
                 "epsEstimated": 4.95, "revenueActual": 75000000000,
                 "revenueEstimated": 74897050000},
                {"symbol": "TSLA", "date": "2026-12-11", "epsActual": None,
                 "epsEstimated": 3.0},
            ]

        with patch("fetch_market_data.request_json", side_effect=fake_request_json):
            results = fm.fetch_earnings_calendar("k0", self.WATCHLIST)
        self.assertIn("/earnings-calendar?from=", captured["url"])
        self.assertIn("&to=", captured["url"])
        self.assertIn("apikey=k0", captured["url"])
        self.assertEqual(len(results), 1)  # TSLA 不在 watchlist 被过滤
        row = results[0]
        self.assertEqual(row["ticker"], "NVDA")
        self.assertEqual(row["eps"], 5.01)
        self.assertEqual(row["epsEstimated"], 4.95)
        self.assertEqual(row["revenue"], 75000000000)
        self.assertEqual(row["revenueEstimated"], 74897050000)
        self.assertIsNone(row["time"])  # stable 无 time 字段

    def test_missing_actual_values_degrade_to_none(self) -> None:
        # stable 行无 eps/revenue 键，回落 epsActual/revenueActual（缺 → None）
        with patch("fetch_market_data.request_json", return_value=[
            {"symbol": "NVDA", "date": "2026-12-10"},
        ]):
            results = fm.fetch_earnings_calendar("k0", self.WATCHLIST)
        self.assertIsNone(results[0]["eps"])
        self.assertIsNone(results[0]["revenue"])
        self.assertIsNone(results[0]["time"])


class ProfileTests(unittest.TestCase):
    def test_stable_row_maps_to_normalize_profile(self) -> None:
        stable_row = {
            "symbol": "AAPL", "companyName": "Apple Inc.", "sector": "Technology",
            "industry": "Consumer Electronics", "country": "US",
            "marketCap": 5145125410000, "exchange": "NASDAQ",
        }
        with patch("fetch_market_data.request_json", return_value=[stable_row]):
            rows = fm.fetch_profile("AAPL", "k0")
        profile = fm.normalize_profile(rows[0], "AAPL")
        self.assertEqual(profile["market_cap"], 5145125410000)
        self.assertEqual(profile["cap_label"], "Large")
        self.assertEqual(profile["exchange"], "NASDAQ")
        self.assertEqual(profile["sector"], "Technology")
        self.assertEqual(profile["name"], "Apple Inc.")


class MacroFmpGetTests(unittest.TestCase):
    def test_query_params_and_row_normalization(self) -> None:
        captured: dict = {}

        class FakeResponse:
            def raise_for_status(self) -> None:
                pass

            def json(self):
                return [dict(_STABLE_QUOTE_ROW)]

        def fake_get(url, params=None, timeout=None):
            captured["url"] = url
            captured["params"] = params
            return FakeResponse()

        with patch("fetch_macro_data.FMP_API_KEY", "k0"), \
             patch("fetch_macro_data.requests.get", side_effect=fake_get):
            data = fmd.fmp_get("quote", {"symbol": "^VIX"})
        self.assertEqual(captured["url"], f"{fmd.FMP_BASE}/quote")
        self.assertEqual(captured["params"], {"apikey": "k0", "symbol": "^VIX"})
        self.assertEqual(data[0]["changesPercentage"], 1.31)


class SecretMaskingTests(unittest.TestCase):
    """修根锁定：requests 异常内嵌 URL（apikey/token 明文）不得落 stderr/报告。"""

    def test_sanitize_secrets_masks_key_params_only(self) -> None:
        raw = ("402 Client Error for url: https://financialmodelingprep.com/stable"
               "/quote?apikey=SECRET123&symbol=CLUSD")
        masked = fm.sanitize_secrets(raw)
        self.assertNotIn("SECRET123", masked)
        self.assertIn("apikey=***", masked)
        self.assertIn("symbol=CLUSD", masked)  # 非钥匙参数原样保留

    def test_sanitize_secrets_finnhub_and_eod_shapes(self) -> None:
        self.assertNotIn("TOK9", fm.sanitize_secrets("quote?token=TOK9&s=AAPL"))
        self.assertNotIn("EK7", fm.sanitize_secrets("hist?api_token=EK7&fmt=json"))
        # 连续两个钥匙参数（& 与空格边界）都掩到
        both = fm.sanitize_secrets("u?apikey=K1&token=K2&x=1")
        self.assertNotIn("K1", both)
        self.assertNotIn("K2", both)
        self.assertIn("x=1", both)

    def test_macro_fmp_get_masks_error_output(self) -> None:
        class FakeResponse:
            def raise_for_status(self) -> None:
                raise RuntimeError(
                    "402 for url: https://x/stable/quote?apikey=SECRET123&symbol=VIXY"
                )

        buf = io.StringIO()
        with patch("fetch_macro_data.FMP_API_KEY", "k0"), \
             patch("fetch_macro_data.requests.get", return_value=FakeResponse()), \
             redirect_stderr(buf):
            data = fmd.fmp_get("quote", {"symbol": "VIXY"})
        self.assertIsNone(data)
        self.assertNotIn("SECRET123", buf.getvalue())
        self.assertIn("apikey=***", buf.getvalue())

    def test_fm_log_masks_secrets_on_stderr(self) -> None:
        # F8 锁（12-09 评审 r2 I1 三 sink 零锁）：log() 脱掉 sanitize 接线的
        # 变异此前全量绿——函数级单测不经过 log() 这个真实出口。
        buf = io.StringIO()
        with redirect_stderr(buf):
            fm.log("finnhub failed: http://x/hist?token=SECRET9&a=1")
        err = buf.getvalue()
        self.assertNotIn("SECRET9", err)
        self.assertIn("token=***", err)

    def test_macro_fmp_get_masks_token_shape(self) -> None:
        # F7 锁（12-09 评审 r2 I1 三 sink 零锁）：macro 掩码表去 token= 的
        # 变异此前全量绿——既有 macro 出口测试只打 apikey= 形态。
        class FakeResponse:
            def raise_for_status(self) -> None:
                raise RuntimeError(
                    "boom for url: http://x/stable/hist?token=TOK9&fmt=json"
                )

        buf = io.StringIO()
        with patch("fetch_macro_data.FMP_API_KEY", "k0"), \
             patch("fetch_macro_data.requests.get", return_value=FakeResponse()), \
             redirect_stderr(buf):
            data = fmd.fmp_get("hist", {"symbol": "AAPL"})
        self.assertIsNone(data)
        self.assertNotIn("TOK9", buf.getvalue())
        self.assertIn("token=***", buf.getvalue())


class CheckSetupFmpKeyTests(unittest.TestCase):
    """F9 锁（12-09 评审 r2 I1 三 sink 零锁之三）+m3 抽函数：check_fmp_key
    连接失败路径的异常文本经 secret_mask 掩码后才落 check 输出。"""

    @staticmethod
    def _requests_stub(handler) -> "object":
        import types

        stub = types.ModuleType("requests")
        stub.get = handler
        return stub

    def test_connection_error_output_masked(self) -> None:
        import sys

        import check_setup as cs

        # 真实形态：requests.get 自身抛连接异常，异常字符串内嵌完整 URL
        def _boom(*a, **k):
            raise RuntimeError(
                "conn fail for url: http://x/stable/quote?apikey=EK9&x=1")

        stub = self._requests_stub(_boom)
        with patch.dict(sys.modules, {"requests": stub}):
            ok, msg = cs.check_fmp_key("k0")
        self.assertFalse(ok)
        self.assertIn("连接失败", msg)
        self.assertNotIn("EK9", msg)
        self.assertIn("apikey=***", msg)

    def test_usable_key_reports_price(self) -> None:
        import sys

        import check_setup as cs

        class FakeResponse:
            def raise_for_status(self) -> None:
                pass

            def json(self):
                return [dict(_STABLE_QUOTE_ROW)]

        stub = self._requests_stub(lambda *a, **k: FakeResponse())
        with patch.dict(sys.modules, {"requests": stub}):
            ok, msg = cs.check_fmp_key("k0")
        self.assertTrue(ok)
        self.assertIn("AAPL = $184.31", msg)

    def test_non_list_payload_reports_anomaly(self) -> None:
        import sys

        import check_setup as cs

        class FakeResponse:
            def raise_for_status(self) -> None:
                pass

            def json(self):
                return {"error": "bad"}

        stub = self._requests_stub(lambda *a, **k: FakeResponse())
        with patch.dict(sys.modules, {"requests": stub}):
            ok, msg = cs.check_fmp_key("k0")
        self.assertFalse(ok)
        self.assertIn("返回异常", msg)


class FmpSymbolDomainGateTests(unittest.TestCase):
    """m8（12-09 评审 r2）：FMP 逐只 quote 只服务个股行——INDEX/FUT/FX/
    CMDTY 跨资产腿各有 keyless 专属源，进免费档只会 402 噪音+白耗配额。"""

    @staticmethod
    def _row(ticker: str, market: str) -> dict[str, str]:
        return {"ticker": ticker, "market": market}

    def test_cross_asset_legs_excluded(self) -> None:
        rows = [
            self._row("NVDA", "US"), self._row("TSM", "US"),
            self._row("000660.KS", "KR"),
            self._row("^GSPC", "INDEX"), self._row("^TNX", "INDEX"),
            self._row("NQ00Y", "FUT"), self._row("HG00Y", "CMDTY"),
            self._row("DX-Y.NYB", "FX"), self._row("XAUUSD=X", "CMDTY"),
            self._row("CL=F", "CMDTY"), self._row("BZ=F", "CMDTY"),
            self._row("HSTECH", "INDEX"),
            self._row("600276.SH", "CN"), self._row("00883.HK", "HK"),
            self._row("000300.TDX", "CN"),
        ]
        self.assertEqual(fm.fmp_quote_tickers(rows),
                         ["NVDA", "TSM", "000660.KS"])

    def test_market_field_case_insensitive_and_missing_kept(self) -> None:
        self.assertEqual(
            fm.fmp_quote_tickers([self._row("AAPL", "us"),
                                  self._row("MSFT", "index")]),
            ["AAPL"])  # index 小写同样排除；裸 dict 缺 market 保守保留


class SourceContractTests(unittest.TestCase):
    SCRIPTS = Path(__file__).resolve().parents[1] / "tools/daily-watch/scripts"

    def _source(self, name: str) -> str:
        return (self.SCRIPTS / name).read_text(encoding="utf-8")

    def test_check_setup_uses_stable_single_quote(self) -> None:
        source = self._source("check_setup.py")
        self.assertIn("/stable/quote?symbol=AAPL", source)
        self.assertNotIn("/api/v3/quote/AAPL", source)

    def test_check_setup_masks_connection_errors(self) -> None:
        # 12-09 评审 r2 m3 后：掩码正则单一实现在 secret_mask，check_setup
        # 只 import——内联 re.sub 三份同构之一已删除。
        self.assertIn("from secret_mask import sanitize_secrets",
                      self._source("check_setup.py"))

    def test_no_legacy_base_url_left_in_fmp_scripts(self) -> None:
        for name in ("fetch_market_data.py", "fetch_macro_data.py"):
            self.assertNotIn("financialmodelingprep.com/api/v3",
                             self._source(name), name)


if __name__ == "__main__":
    unittest.main()
