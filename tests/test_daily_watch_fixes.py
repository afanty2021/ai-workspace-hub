"""Regression tests for the daily-watch bug-fix batch.

Covers:
- B2: hypothesis_tracking.enabled / auto_writeback are honored (pure logic)
- B3: related-ticker extraction supports CN/HK/dotted/single-letter tickers
- B4: fallback sources only strip known market suffixes (BRK.B stays intact)
- B5: yfinance symbol mapping (.SH -> .SS)
- B8: tolerant certainty parsing + frontmatter YAML error handling
- #9: focus_areas.exclude is enforced
- #12: evidence-timeline entries insert before a trailing horizontal rule
"""

from __future__ import annotations

import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import yaml

from _test_paths import REPO_ROOT  # noqa: F401 (also sets up sys.path)

from fetch_market_data import strip_market_suffix, to_yfinance_symbol  # noqa: E402
from generate_daily_report import (  # noqa: E402
    append_to_date_block,
    build_hypothesis_section,
    extract_related_tickers,
    hypothesis_settings,
    load_env_file,
    matches_focus_area,
    write_signal_evidence,
)
from sync_hypothesis import (  # noqa: E402
    extract_frontmatter,
    format_certainty_bar,
    parse_certainty,
    read_hypothesis_files,
)


class HypothesisSettingsTests(unittest.TestCase):
    """B2: enabled / auto_writeback config gating."""

    def test_defaults_are_enabled_and_writeback(self) -> None:
        self.assertEqual(hypothesis_settings({}), (True, True))
        self.assertEqual(hypothesis_settings({"hypothesis_tracking": {}}), (True, True))

    def test_enabled_false_is_respected(self) -> None:
        config = {"hypothesis_tracking": {"enabled": False}}
        self.assertEqual(hypothesis_settings(config), (False, True))

    def test_auto_writeback_false_is_respected(self) -> None:
        config = {"hypothesis_tracking": {"auto_writeback": False}}
        self.assertEqual(hypothesis_settings(config), (True, False))

    def test_non_mapping_config_falls_back_to_defaults(self) -> None:
        self.assertEqual(
            hypothesis_settings({"hypothesis_tracking": "yes"}), (True, True)
        )

    def test_report_section_says_writeback_skipped_when_disabled(self) -> None:
        hypotheses = [
            {
                "id": "H1",
                "title": "测试假设",
                "certainty": 80,
                "status": "观察",
                "tickers": {"NVDA"},
            }
        ]
        signals = [
            {
                "hypothesis_id": "H1",
                "hypothesis_title": "测试假设",
                "signal_type": "mover",
                "ref": "NVDA",
                "display": "- H1 `测试假设` <- NVDA +5.00%",
                "summary": "NVDA +5.00%",
                "auto_writeback": True,
            }
        ]
        disabled = build_hypothesis_section(
            hypotheses, signals, {"hypothesis_tracking": {"auto_writeback": False}}
        )
        self.assertIn("auto_writeback` 已关闭", disabled)
        self.assertNotIn("已将本地可确认信号自动回写", disabled)

        enabled = build_hypothesis_section(
            hypotheses, signals, {"hypothesis_tracking": {"auto_writeback": True}}
        )
        self.assertIn("登记到 `evidence/`", enabled)

    def test_theme_only_signal_does_not_claim_writeback(self) -> None:
        hypotheses = [
            {
                "id": "H1",
                "title": "主题假设",
                "certainty": 65,
                "status": "active",
                "tickers": {"IFX.DE"},
            }
        ]
        signals = [
            {
                "hypothesis_id": "H1",
                "hypothesis_title": "主题假设",
                "signal_type": "theme",
                "ref": "AI 与数据中心",
                "display": "- 命中主题",
                "summary": "主题匹配",
                "auto_writeback": False,
            }
        ]
        section = build_hypothesis_section(hypotheses, signals, {})
        self.assertIn("等待网页核验", section)
        self.assertNotIn("已将本地可确认信号自动回写", section)


class RelatedTickerExtractionTests(unittest.TestCase):
    """B3: ticker patterns in the 关联标的 table."""

    CONTENT = "\n".join(
        [
            "# H1: 测试假设",
            "",
            "## 关联标的",
            "",
            "| 公司 | 角色 | 主题 |",
            "|------|------|------|",
            "| 601857.SH | 核心标的 | 油气 |",
            "| 0700.HK | 核心标的 | 互联网 |",
            "| BRK.B | 对照 | 保险 |",
            "| IFX.DE | 核心标的 | AI 电源 |",
            "| F | 对照 | 汽车 |",
            "| NVDA | 核心标的 | AI |",
            "| Apple | 公司名不该被当 ticker | 硬件 |",
            "| 中石油 | 中文名不该被当 ticker | 油气 |",
            "| GPU SUPPLY | 普通词组不该被当 ticker | AI |",
            "",
            "## 证据时间线",
        ]
    )

    def test_cn_hk_dotted_and_single_letter_tickers_are_extracted(self) -> None:
        tickers = extract_related_tickers(self.CONTENT)
        self.assertEqual(
            tickers,
            {"601857.SH", "0700.HK", "BRK.B", "IFX.DE", "F", "NVDA"},
        )

    def test_mixed_case_words_are_not_tickers(self) -> None:
        tickers = extract_related_tickers(self.CONTENT)
        self.assertNotIn("APPLE", tickers)
        self.assertNotIn("Apple", tickers)


class SuffixHandlingTests(unittest.TestCase):
    """B4 + B5: fallback symbol normalization."""

    def test_known_market_suffixes_are_stripped(self) -> None:
        self.assertEqual(strip_market_suffix("601857.SH"), "601857")
        self.assertEqual(strip_market_suffix("000001.SZ"), "000001")
        self.assertEqual(strip_market_suffix("0700.HK"), "0700")
        self.assertEqual(strip_market_suffix("005930.KS"), "005930")

    def test_share_class_suffixes_are_preserved(self) -> None:
        # Stripping BF.B -> BF would query a different listed company.
        self.assertEqual(strip_market_suffix("BRK.B"), "BRK.B")
        self.assertEqual(strip_market_suffix("BF.B"), "BF.B")
        self.assertEqual(strip_market_suffix("AAPL"), "AAPL")

    def test_yfinance_maps_shanghai_suffix(self) -> None:
        self.assertEqual(to_yfinance_symbol("601857.SH"), "601857.SS")
        self.assertEqual(to_yfinance_symbol("000001.SZ"), "000001.SZ")
        self.assertEqual(to_yfinance_symbol("0700.HK"), "0700.HK")
        self.assertEqual(to_yfinance_symbol("AAPL"), "AAPL")


class CertaintyParsingTests(unittest.TestCase):
    """B8: tolerant certainty parsing and YAML error handling."""

    def test_parse_certainty_accepts_common_shapes(self) -> None:
        self.assertEqual(parse_certainty(75), 75)
        self.assertEqual(parse_certainty(75.6), 75)
        self.assertEqual(parse_certainty("80"), 80)
        self.assertEqual(parse_certainty("80%"), 80)
        self.assertEqual(parse_certainty(" 80 % "), 80)

    def test_parse_certainty_rejects_junk_without_crashing(self) -> None:
        self.assertIsNone(parse_certainty(None))
        self.assertIsNone(parse_certainty("high"))
        self.assertIsNone(parse_certainty(True))

    def test_format_certainty_bar_uses_tolerant_parsing(self) -> None:
        self.assertEqual(format_certainty_bar("80%"), "🟢 80%")
        self.assertEqual(format_certainty_bar(50), "🟡 50%")
        self.assertEqual(format_certainty_bar(10), "🔴 10%")
        self.assertEqual(format_certainty_bar(None), "—")
        self.assertEqual(format_certainty_bar("junk"), "—")

    def test_invalid_frontmatter_yaml_returns_empty_dict(self) -> None:
        content = "---\nfoo: [1, 2\n---\n\n# H1: 测试\n"
        self.assertEqual(extract_frontmatter(content, source="H1.md"), {})

    def test_one_bad_file_does_not_break_the_scan(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hypothesis_dir = Path(tmp)
            (hypothesis_dir / "H1.md").write_text(
                "---\ncertainty: 80\nstatus: 观察\n---\n\n# H1: 好文件\n",
                encoding="utf-8",
            )
            (hypothesis_dir / "H2.md").write_text(
                "---\ncertainty: [broken\n---\n\n# H2: 坏 frontmatter\n",
                encoding="utf-8",
            )
            data = read_hypothesis_files(hypothesis_dir)
            self.assertEqual(set(data), {"H1", "H2"})
            self.assertEqual(data["H1"]["certainty"], 80)
            self.assertIsNone(data["H2"]["certainty"])


class FocusAreaExcludeTests(unittest.TestCase):
    """#9: focus_areas.exclude is enforced."""

    AREA = {
        "name": "AI 与数据中心",
        "keywords": ["AI", "GPU"],
        "exclude": ["airline"],
    }

    def test_matching_hypothesis_without_excluded_keyword(self) -> None:
        hypothesis = {"title": "AI capex", "content": "GPU demand keeps rising."}
        self.assertTrue(matches_focus_area(hypothesis, self.AREA))

    def test_excluded_keyword_blocks_the_match(self) -> None:
        hypothesis = {
            "title": "AI capex",
            "content": "GPU demand, but mostly about airline routes.",
        }
        self.assertFalse(matches_focus_area(hypothesis, self.AREA))

    def test_required_any_still_applies(self) -> None:
        area = {**self.AREA, "required_any": ["inference"]}
        hypothesis = {"title": "AI capex", "content": "GPU demand keeps rising."}
        self.assertFalse(matches_focus_area(hypothesis, area))


class TimelineInsertionTests(unittest.TestCase):
    """#12: new date blocks insert before a trailing horizontal rule."""

    def test_new_date_block_goes_before_trailing_rule(self) -> None:
        section_body = (
            "\n### 2026-01-01\n\n- 🟡 **[old]** - 旧证据\n\n---\n\n"
        )
        updated = append_to_date_block(section_body, "2026-07-05", "- 🟡 **[new]** - 新证据")
        self.assertIn("### 2026-07-05", updated)
        self.assertLess(
            updated.index("### 2026-07-05"),
            updated.rindex("---"),
            "new date block should sit before the trailing horizontal rule",
        )
        # Existing content preserved.
        self.assertIn("### 2026-01-01", updated)
        self.assertIn("旧证据", updated)

    def test_existing_date_block_is_appended_in_place(self) -> None:
        section_body = "\n### 2026-07-05\n\n- 🟡 **[a]** - 证据一\n\n---\n\n"
        updated = append_to_date_block(section_body, "2026-07-05", "- 🟡 **[b]** - 证据二")
        self.assertEqual(updated.count("### 2026-07-05"), 1)
        self.assertIn("证据二", updated)
        self.assertLess(updated.index("证据二"), updated.rindex("---"))

    def test_section_without_rule_appends_at_end(self) -> None:
        section_body = "\n### 2026-01-01\n\n- 🟡 **[old]** - 旧证据\n"
        updated = append_to_date_block(section_body, "2026-07-05", "- 🟡 **[new]** - 新证据")
        self.assertIn("### 2026-07-05", updated)
        self.assertLess(updated.index("### 2026-01-01"), updated.index("### 2026-07-05"))


class MissingEnvFileTests(unittest.TestCase):
    """B1: missing env file degrades to a warning instead of crashing."""

    def test_missing_env_file_returns_empty_mapping(self) -> None:
        missing = Path(tempfile.gettempdir()) / "definitely-missing-daily-watch.env"
        self.assertFalse(missing.exists())
        self.assertEqual(load_env_file(missing), {})


class SignalEvidenceTimingTests(unittest.TestCase):
    """4c write_signal_evidence 三时点（spec §2.1/C6）：observed=业务时点≠登记日，
    available=收盘即可得（A 股 15:00+08:00；美股按美东 16:00 当期偏移换算），recorded 带时区。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    @staticmethod
    def _signal(**over: dict) -> dict:
        base = {"hypothesis_id": "H1", "signal_type": "mover", "ref": "600276.SH",
                "summary": "600276.SH 今日涨跌幅 +8.00%", "auto_writeback": True,
                "observed_trade_date": "2026-11-02", "market": "CN"}
        base.update(over)
        return base

    def _write(self, signal: dict, date_text: str = "2026-11-03") -> tuple[dict, str]:
        path, created = write_signal_evidence(
            self.root, date_text, signal, "output/daily-watch/2026-11/2026-11-03.md")
        self.assertTrue(created)
        text = path.read_text(encoding="utf-8")
        fm_block = text.split("---")[1]
        return yaml.safe_load(fm_block), text

    def test_cn_mover_observed_is_trade_date_not_report_date(self) -> None:
        fm, text = self._write(self._signal())
        self.assertEqual(fm["observed_at"], "2026-11-02")  # 业务时点（quote tradeDate）≠ 报告日
        self.assertEqual(fm["available_at"], "2026-11-02T15:00:00+08:00")  # A 股收盘
        self.assertNotIn("时点注记", text)  # 口径明确时不留注记

    def test_us_est_close_conversion(self) -> None:
        # spec §2.1 样板：美东 11-02（EST）16:00 收盘 = 北京 11-03 05:00
        fm, _ = self._write(self._signal(ref="NVDA", market="US"))
        self.assertEqual(fm["available_at"], "2026-11-03T05:00:00+08:00")

    def test_us_edt_close_conversion(self) -> None:
        # 夏令时同口径：美东 7 月（EDT）16:00 收盘 = 北京次日 04:00
        fm, _ = self._write(self._signal(ref="NVDA", market="US",
                                          observed_trade_date="2026-07-13"))
        self.assertEqual(fm["available_at"], "2026-07-14T04:00:00+08:00")

    def test_recorded_at_is_timezone_aware_moment(self) -> None:
        fm, _ = self._write(self._signal())
        self.assertIsNotNone(datetime.fromisoformat(fm["recorded_at"]).tzinfo)

    def test_missing_trade_date_falls_back_with_body_note(self) -> None:
        fm, text = self._write(self._signal(observed_trade_date=None, market=""))
        self.assertEqual(fm["observed_at"], "2026-11-03")  # 回退报告日
        self.assertIn("时点注记", text)
        self.assertIn("回退报告日", text)
        self.assertIn("A 股 15:00+08:00 保守填写", text)  # 市场判定不了 → A 股口径+注记

    def test_known_market_no_note_unknown_market_noted(self) -> None:
        _, cn_text = self._write(self._signal(market="CN"))
        self.assertNotIn("时点注记", cn_text)
        _, kr_text = self._write(self._signal(ref="000660.KS", market="KR",
                                              observed_trade_date="2026-11-02"))
        self.assertIn("无法判定收盘口径", kr_text)

    def test_earnings_uses_disclosure_date(self) -> None:
        fm, _ = self._write(self._signal(signal_type="earnings", ref="NVDA", market="US",
                                          observed_trade_date="2026-10-29"))
        self.assertEqual(fm["observed_at"], "2026-10-29")

    def test_second_write_is_dedup_no_overwrite(self) -> None:
        signal = self._signal()
        path1, created1 = write_signal_evidence(
            self.root, "2026-11-03", signal, "output/daily-watch/2026-11/2026-11-03.md")
        path2, created2 = write_signal_evidence(
            self.root, "2026-11-03", signal, "output/daily-watch/2026-11/2026-11-03.md")
        self.assertTrue(created1)
        self.assertFalse(created2)
        self.assertEqual(path1, path2)

    def test_report_call_order_macro_before_persist_hook(self) -> None:
        # 4c 调用序：fetch_macro_data 在 persist hook 之前（宏观降级清单才能进 data-close）；
        # 实施评审 #1 后宏观抓取收进 fetch_macro_or_degrade（失败降级不连坐 hook），
        # 断言锚点随之更新为 main 内的三步调用序
        source = (REPO_ROOT / "tools/daily-watch/scripts/generate_daily_report.py"
                  ).read_text(encoding="utf-8")
        market_call = source.index('run_json_script(workspace_root, "fetch_market_data.py")')
        macro_call = source.index("macro_data, macro_meta = fetch_macro_or_degrade(workspace_root,")
        hook_call = source.index("_persist_market_data_hook(market_data, macro_meta=macro_meta)")
        self.assertLess(market_call, macro_call)
        self.assertLess(macro_call, hook_call)


class DegradationReasonMaskingTests(unittest.TestCase):
    """I1（12-09 评审 r2）：降级链 reason 的凭据查询串必须单点掩码。

    落盘面此前已 fail-closed（save_daily_snapshot/_append_prepared 整 payload
    脱敏），缺口在 stdout JSON 的 meta.quotes.degradations[].reason 副本——
    修复=_note_fetch_failure 入口过 sanitize_secrets。"""

    def test_note_fetch_failure_masks_reason_at_entry(self) -> None:
        import fetch_market_data as fmd

        buf: list[tuple[str, str, str]] = []
        fmd._DEG_LOCAL.failures = buf
        try:
            fmd._note_fetch_failure(
                "AAPL", "finnhub", "conn fail: http://x/quote?token=SECRET9&a=1")
        finally:
            fmd._DEG_LOCAL.failures = None
        self.assertEqual(
            buf, [("AAPL", "finnhub", "conn fail: http://x/quote?token=***&a=1")])

    def test_chain_degradation_reason_masked_end_to_end(self) -> None:
        import fetch_market_data as fmd

        def failing_nasdaq(ticker: str, market: str):
            fmd._note_fetch_failure(
                ticker, "nasdaq", "boom: http://x/hist?token=SECRET9&a=1")
            return None

        degs: list[dict] = []
        quote = {"symbol": "^TNX", "price": 4.3, "source": "fred"}
        with patch.object(fmd, "fetch_nasdaq_quote", side_effect=failing_nasdaq), \
             patch.object(fmd, "fetch_nasdaq_index_quote", return_value=None), \
             patch.object(fmd, "fetch_fred_series_quote", return_value=quote), \
             patch.object(fmd, "fetch_eastmoney_global_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_global_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_global_quote", return_value=None), \
             patch.object(fmd, "fetch_cnbc_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_bond_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_quote", return_value=None):
            result = fmd.fetch_fallback_quote(
                {"ticker": "^TNX", "market": "INDEX"}, {"DISABLE_MOOTDX": "1"}, degs)
        self.assertEqual(result, quote)
        self.assertNotIn("SECRET9", str(degs))
        self.assertIn("token=***", degs[0]["reason"])


class FallbackDegradationMetaTests(unittest.TestCase):
    """4b meta.quotes.degradations：降级链每环结构化收集 {ticker, source_tried, reason, fallback}。"""

    def test_chain_collects_failed_steps_with_fallback_attribution(self) -> None:
        import fetch_market_data as fmd

        degs: list[dict] = []
        quote = {"symbol": "^TNX", "price": 4.3, "source": "fred"}
        with patch.object(fmd, "fetch_nasdaq_quote", return_value=None), \
             patch.object(fmd, "fetch_nasdaq_index_quote", return_value=None), \
             patch.object(fmd, "fetch_fred_series_quote", return_value=quote), \
             patch.object(fmd, "fetch_eastmoney_global_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_global_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_global_quote", return_value=None), \
             patch.object(fmd, "fetch_cnbc_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_bond_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_quote", return_value=None):
            result = fmd.fetch_fallback_quote(
                {"ticker": "^TNX", "market": "INDEX"}, {"DISABLE_MOOTDX": "1"}, degs)
        self.assertEqual(result, quote)
        # 链序（2026-11-05 重排 + 2026-11-26 扩环）：东财环球（实时）在 FRED
        # （T+1）之前；实时备用 CNBC -> 新浪 globalbd 插在 FRED 前。
        self.assertEqual(
            [(d["ticker"], d["source_tried"], d["reason"], d["fallback"]) for d in degs],
            [("^TNX", "nasdaq", "returned no data", "nasdaq-index"),
             ("^TNX", "nasdaq-index", "returned no data", "eastmoney-global"),
             ("^TNX", "eastmoney-global", "returned no data", "sina-global"),
             ("^TNX", "sina-global", "returned no data", "tencent-global"),
             ("^TNX", "tencent-global", "returned no data", "cnbc"),
             ("^TNX", "cnbc", "returned no data", "sina-bond"),
             ("^TNX", "sina-bond", "returned no data", "fred")])

    def test_eastmoney_global_hits_before_fred_for_tnx(self) -> None:
        # ^TNX 实时优先：东财环球命中时 FRED（T+1）不该被触发
        import fetch_market_data as fmd

        degs: list[dict] = []
        quote = {"symbol": "^TNX", "price": 4.87, "source": "eastmoney-global"}
        with patch.object(fmd, "fetch_nasdaq_quote", return_value=None), \
             patch.object(fmd, "fetch_nasdaq_index_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_global_quote", return_value=quote), \
             patch.object(fmd, "fetch_fred_series_quote") as mock_fred:
            result = fmd.fetch_fallback_quote(
                {"ticker": "^TNX", "market": "INDEX"}, {"DISABLE_MOOTDX": "1"}, degs)
        self.assertEqual(result, quote)
        # 东财之前的失败环照常记录；东财命中后链停止，FRED 不再被试
        self.assertEqual(
            [(d["source_tried"], d["fallback"]) for d in degs],
            [("nasdaq", "nasdaq-index"), ("nasdaq-index", "eastmoney-global")])
        mock_fred.assert_not_called()

    def test_inner_exception_reason_is_captured(self) -> None:
        # fetcher 内部吞掉的异常原因（_note_fetch_failure）优先于笼统 "returned no data"
        import fetch_market_data as fmd

        def failing_nasdaq(ticker: str, market: str):
            fmd._note_fetch_failure(ticker, "nasdaq", "connection timed out")
            return None

        degs: list[dict] = []
        with patch.object(fmd, "fetch_nasdaq_quote", side_effect=failing_nasdaq), \
             patch.object(fmd, "fetch_nasdaq_index_quote", return_value=None), \
             patch.object(fmd, "fetch_fred_series_quote",
                          return_value={"symbol": "^TNX", "price": 4.3, "source": "fred"}), \
             patch.object(fmd, "fetch_eastmoney_global_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_global_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_global_quote", return_value=None), \
             patch.object(fmd, "fetch_cnbc_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_bond_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_quote", return_value=None):
            fmd.fetch_fallback_quote({"ticker": "^TNX", "market": "INDEX"},
                                     {"DISABLE_MOOTDX": "1"}, degs)
        self.assertEqual(degs[0]["reason"], "connection timed out")

    def test_gated_sources_do_not_count_as_tried(self) -> None:
        # finnhub/eod/yfinance 未配 key/flag → 不在链上，不产生降级条目
        import fetch_market_data as fmd

        degs: list[dict] = []
        with patch.object(fmd, "fetch_nasdaq_quote", return_value=None), \
             patch.object(fmd, "fetch_nasdaq_index_quote", return_value=None), \
             patch.object(fmd, "fetch_fred_series_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_global_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_global_quote", return_value=None), \
             patch.object(fmd, "fetch_eastmoney_quote", return_value=None), \
             patch.object(fmd, "fetch_tencent_quote", return_value=None), \
             patch.object(fmd, "fetch_sina_quote", return_value=None):
            result = fmd.fetch_fallback_quote({"ticker": "ZZZZ", "market": "US"},
                                              {"DISABLE_MOOTDX": "1"}, degs)
        self.assertIsNone(result)
        tried = {d["source_tried"] for d in degs}
        self.assertNotIn("finnhub", tried)
        self.assertNotIn("yfinance", tried)
        self.assertEqual(degs[-1]["fallback"], "none")  # 末环 exhausted
        for d in degs[:-1]:
            self.assertNotEqual(d["fallback"], "none")


if __name__ == "__main__":
    unittest.main()
