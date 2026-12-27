"""update_us_tip_canary 单测（Q-20261209-01 D-A 接线）：全封闭不联网。

覆盖：日历月移位钳制、13612U 手工复算（含月末逢周末 asof）、锚缺失 None、
尺度不变性（除息 retro 调整不改变读数）、写入幂等与 registry 自动注册、
state 防抖（D-B）/月末信号、main 失败路径恒 exit 0 + ledger 两行、kind
白名单契约。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import _test_paths  # noqa: F401
import update_us_tip_canary as utc


def _dense(start: str, days: int, *, base: float = 100.0, step: float = 0.05) \
        -> tuple[list[str], list[float]]:
    """逐日（含周末，仅算口径用）合成序列。"""
    d0 = date.fromisoformat(start)
    dates = [(d0 + timedelta(days=i)).isoformat() for i in range(days)]
    return dates, [base + step * i for i in range(days)]


class MonthShiftTests(unittest.TestCase):
    def test_clamp_and_leap(self) -> None:
        self.assertEqual(utc._month_shift("2026-03-31", 1), "2026-02-28")
        self.assertEqual(utc._month_shift("2024-02-29", 12), "2023-02-28")
        self.assertEqual(utc._month_shift("2026-01-15", 3), "2025-10-15")
        self.assertEqual(utc._month_shift("2026-05-31", 6), "2025-11-30")


class MomentumTests(unittest.TestCase):
    DATES = ["2025-12-08", "2026-01-08", "2026-03-08", "2026-06-08",
             "2026-09-08", "2026-11-08", "2026-11-20", "2026-12-08"]
    CLOSES = [80.0, 105.0, 95.0, 90.0, 100.0, 110.0, 999.0, 100.0]

    def test_exact_value_anchored(self) -> None:
        # E=12-08：r1=100/110-1=-0.090909、r3=100/100-1=0、r6=100/90-1=+0.111111、
        # r12=100/80-1=+0.25 → mean=0.270202/4=0.0675505 → 6.76
        v = utc.momentum_13612u(self.DATES, self.CLOSES, "2026-12-08")
        self.assertEqual(v, 6.76)

    def test_asof_weekend_month_end(self) -> None:
        # E=2026-10-31（周六）：取实际末行 10-30，再以 10-30 推月锚
        dates = ["2025-10-30", "2026-04-30", "2026-07-30", "2026-09-30",
                 "2026-10-30", "2026-11-02"]
        closes = [90.0, 95.0, 98.0, 100.0, 101.0, 103.0]
        # mean=(1/100+1/98+1/95+1/90)/4=0.056498 → 5.65
        v = utc.momentum_13612u(dates, closes, "2026-10-31")
        self.assertEqual(v, 5.65)

    def test_missing_anchor_returns_none(self) -> None:
        # 12m 锚落在首行之前
        self.assertIsNone(utc.momentum_13612u(
            ["2025-12-10", "2026-01-05"], [100.0, 101.0], "2026-01-05"))
        self.assertIsNone(utc.momentum_13612u([], [], "2026-01-05"))

    def test_bad_base_returns_none(self) -> None:
        # 零价放在真正被选中的 -3m 锚（2026-03-08）上：base<=0 → None
        dates = ["2024-06-08", "2025-12-08", "2026-03-08", "2026-05-08",
                 "2026-06-08"]
        closes = [90.0, 100.0, 0.0, 100.0, 101.0]
        self.assertIsNone(utc.momentum_13612u(dates, closes, "2026-06-08"))


class ScaleInvarianceTests(unittest.TestCase):
    """除息 retro 调整=除息日前整段乘同一常数，比值读数不变（append-only
    落盘漂移稳定的机制注记在模块 docstring）。"""

    def test_uniform_rescale_no_change(self) -> None:
        # 0.5=2^-1 在 IEEE754 下乘法无舍入 → 比值逐位不变（严格相等可锁）
        dates, closes = _dense("2025-01-01", 500)
        base = [utc.momentum_13612u(dates, closes, d) for d in dates]
        scaled = [c * 0.5 for c in closes]
        after = [utc.momentum_13612u(dates, scaled, d) for d in dates]
        self.assertEqual(base, after)


class ComputeRowsTests(unittest.TestCase):
    def test_front_window_skipped_then_monotonic_rows(self) -> None:
        dates, closes = _dense("2025-01-01", 500)
        rows = utc.compute_rows(dates, closes)
        self.assertGreater(len(rows), 100)
        # 首个有效行：2026-01-01 的 -12m 锚恰=2025-01-01（首行本身）
        self.assertEqual(rows[0]["date"], dates[365])
        self.assertTrue(all(r["value"] == r["value"] for r in rows))  # 无 NaN

    def test_too_short_raises(self) -> None:
        dates, closes = _dense("2025-01-01", 10)
        with patch.object(utc, "fetch_tip_closes", return_value=(dates, closes)):
            with self.assertRaises(RuntimeError):
                with tempfile.TemporaryDirectory() as tmp:
                    utc.update_tip(Path(tmp))


class FetchLayerTests(unittest.TestCase):
    def test_yfinance_internal_exception_translated(self) -> None:
        """r6/D12 分诊（12-25 18:25 实案）：yfinance 库内部对限流/降级响应的未防御
        下标以裸消息上抛（'NoneType' object is not subscriptable）——fetch_tip_closes
        须翻译成带层名的 RuntimeError，wrapper 日志才可分层归因。"""
        import sys
        import types

        fake = types.ModuleType("yfinance")

        class _FakeTicker:
            def __init__(self, *args, **kwargs) -> None:  # noqa: ARG002
                pass

            def history(self, *args, **kwargs):
                raise TypeError("'NoneType' object is not subscriptable")

        fake.Ticker = _FakeTicker
        saved = sys.modules.get("yfinance")
        sys.modules["yfinance"] = fake
        try:
            with self.assertRaises(RuntimeError) as ctx:
                utc.fetch_tip_closes()
        finally:
            if saved is not None:
                sys.modules["yfinance"] = saved
            else:
                sys.modules.pop("yfinance", None)
        self.assertIn("yfinance 调用失败", str(ctx.exception))
        self.assertIn("NoneType", str(ctx.exception))
        # r8 M-4：异常链锁——`from exc` 断开（__cause__ 变 None）时本发立红，
        # 日志分层归因要求原始 TypeError 可回溯
        self.assertIsInstance(ctx.exception.__cause__, TypeError)

    def test_local_empty_guard_not_rewrapped_as_yfinance(self) -> None:
        # r8 M-4：try 边界锁——本仓「返回空 K 线」守卫在 try 外，若被移入 try
        # 会被二次包裹成「yfinance 调用失败: yfinance 返回空 K 线」，本仓 bug 被
        # 错记到 yfinance 头上（日志分层归因静默退化）。守卫触发时消息必须仍是
        # 纯本仓文案、__cause__ 为 None
        import sys
        import types

        fake = types.ModuleType("yfinance")

        class _FakeTicker:
            def __init__(self, *args, **kwargs) -> None:  # noqa: ARG002
                pass

            def history(self, *args, **kwargs):
                return None  # yfinance 返回空 → 走本仓守卫分支

        fake.Ticker = _FakeTicker
        saved = sys.modules.get("yfinance")
        sys.modules["yfinance"] = fake
        try:
            with self.assertRaises(RuntimeError) as ctx:
                utc.fetch_tip_closes()
        finally:
            if saved is not None:
                sys.modules["yfinance"] = saved
            else:
                sys.modules.pop("yfinance", None)
        self.assertIn("返回空 K 线", str(ctx.exception))
        self.assertNotIn("yfinance 调用失败", str(ctx.exception))
        self.assertIsNone(ctx.exception.__cause__)


class WritePathTests(unittest.TestCase):
    def _fixture(self) -> tuple[list[str], list[float]]:
        return _dense("2026-01-01", 60)  # 短窗：配合 MONTHS=(1,) 假口径

    def test_import_idempotent_and_registry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(utc, "MONTHS", (1,)), \
                 patch.object(utc, "fetch_tip_closes", return_value=self._fixture()):
                first = utc.update_tip(root)
                second = utc.update_tip(root)
            self.assertGreater(first["imported"], 0)
            self.assertEqual(first["imported"], second["skipped"])
            self.assertEqual(second["imported"], 0)
            rows = [json.loads(x) for x in
                    (root / "custom" / "us-tip-canary.jsonl").read_text(
                        encoding="utf-8").splitlines() if x.strip()]
            self.assertEqual(len(rows), first["imported"])
            reg = json.loads((root / "custom" / "registry.json").read_text(
                encoding="utf-8"))
            self.assertEqual(reg["us-tip-canary"]["unit"], "%")
            self.assertEqual(rows[0]["source"], "yfinance-tip")


class StateAndFormatTests(unittest.TestCase):
    def _seed(self, root: Path, rows: list[tuple[str, float]]) -> None:
        for d, v in rows:
            utc.append_record(root, series=utc.SERIES, name=utc.SERIES_NAME,
                              date=d, value=v, unit="%", source=utc.SOURCE_TAG)

    def test_alarm_2d_and_monthly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-11-27", -0.3), ("2026-11-30", -1.0),
                              ("2026-12-01", -0.8)])
            st = utc.tip_canary_state(root)
            self.assertTrue(st["alarm"] and st["alarm_2d"])
            self.assertEqual(st["monthly"], {"date": "2026-11-30", "value": -1.0})
            self.assertIn("**报警（最近两行防抖确认）**",
                          utc.format_tip_canary_section(st))

    def test_single_day_alarm_pending_and_normal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 末行首破零：前两行皆正 → 报警但 2 日未确认
            self._seed(root, [("2026-11-27", 0.3), ("2026-11-30", 1.0),
                              ("2026-12-01", -0.5)])
            st = utc.tip_canary_state(root)
            self.assertTrue(st["alarm"] and not st["alarm_2d"])
            self.assertIn("首日（2 日防抖中", utc.format_tip_canary_section(st))
            self._seed(root, [("2026-12-02", 0.9)])
            st2 = utc.tip_canary_state(root)
            self.assertFalse(st2["alarm"])
            # 12-09 评审 r2 I3 直锁：alarm=False 且前值 ≤0 时 alarm_2d 必须为
            # False——去掉 alarm_now 前置门的变异曾被 assertIn("正常") 假锁
            # （「正常」由月末信号片段满足，verdict 出处未被断言）。
            self.assertFalse(st2["alarm_2d"])

    def test_alarm_2d_requires_two_rows(self) -> None:
        # 前置门另一腿：单行序列（prev_v=None）即使首行报警也不得判 2 日确认
        with tempfile.TemporaryDirectory() as tmp:
            self._seed(Path(tmp), [("2026-12-01", -0.5)])
            st = utc.tip_canary_state(Path(tmp))
            self.assertTrue(st["alarm"])
            self.assertFalse(st["alarm_2d"])

    def test_monthly_boundary_month_start_last_row(self) -> None:
        # 12-09 评审 r2 同批零锁（A 席 M6）：末行恰为月初行时，月末信号必须
        # 取上一个日历月的最后一行，而不是月初行自己。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-11-30", -1.0), ("2026-12-01", 0.5)])
            st = utc.tip_canary_state(root)
            self.assertEqual(st["monthly"], {"date": "2026-11-30", "value": -1.0})
            self._seed(root, [("2026-12-02", 0.6)])
            st2 = utc.tip_canary_state(root)
            self.assertEqual(st2["monthly"], {"date": "2026-11-30", "value": -1.0})

    def test_monthly_missing_when_no_prior_month(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-12-01", 0.5)])
            st = utc.tip_canary_state(root)
            self.assertIsNone(st["monthly"])
            self.assertIn("月末信号暂缺", utc.format_tip_canary_section(st))

    def test_empty_degrades(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            st = utc.tip_canary_state(Path(tmp))
            self.assertEqual(st["state"], "empty")
            self.assertIn("序列为空", utc.format_tip_canary_section(st))


class RenderDegradeTests(unittest.TestCase):
    """render_tip_canary_section 降级契约（同 ERP/货币ETF 段语义；12-09 评审
    r2 同批零锁 A 席 M11：日报段 `except Exception` 收窄的变异此前无锁）。"""

    def test_state_failure_degrades_not_crashes(self) -> None:
        from generate_daily_report import render_tip_canary_section

        with patch("update_us_tip_canary.tip_canary_state",
                   side_effect=RuntimeError("series boom")):
            text = render_tip_canary_section()
        self.assertIn("TIP 金丝雀读数本轮渲染失败", text)
        self.assertIn("series boom", text)

    def test_format_failure_degrades_not_crashes(self) -> None:
        from generate_daily_report import render_tip_canary_section

        with patch("update_us_tip_canary.format_tip_canary_section",
                   side_effect=RuntimeError("render boom")):
            text = render_tip_canary_section()
        self.assertIn("TIP 金丝雀读数本轮渲染失败", text)
        self.assertIn("render boom", text)

    def test_module_import_failure_degrades_not_crashes(self) -> None:
        from generate_daily_report import render_tip_canary_section

        with patch.dict("sys.modules", {"update_us_tip_canary": None}):
            text = render_tip_canary_section()
        self.assertIn("TIP 金丝雀读数本轮渲染失败", text)
        self.assertIn("update_us_tip_canary.py", text)


class FetchTipClosesTests(unittest.TestCase):
    """fetch_tip_closes fetch 层锁（12-09 评审 r2 m5）：过滤/tz 归一/
    同日多段取末值/回补窗天数，此前零锁。"""

    @staticmethod
    def _hist() -> "object":
        import pandas as pd

        idx = pd.DatetimeIndex(
            ["2026-12-05 09:30-05:00",   # Close=0 → 丢弃
             "2026-12-08 09:30-05:00",   # 同日早段
             "2026-12-08 16:00-05:00",   # 同日晚段 → 取末值
             "2026-12-09 16:00-05:00"]
        )
        return pd.DataFrame({"Close": [0.0, 100.0, 101.5, 102.0]}, index=idx)

    def test_filters_tz_and_same_day_last_wins(self) -> None:
        import sys
        import types

        hist = self._hist()
        seen: dict[str, object] = {}

        class _Ticker:
            def __init__(self, symbol: str) -> None:
                self.symbol = symbol

            def history(self, start=None, interval=None, auto_adjust=None):
                seen["args"] = (start, interval, auto_adjust)
                return hist

        stub = types.ModuleType("yfinance")
        stub.Ticker = _Ticker
        with patch.dict(sys.modules, {"yfinance": stub}):
            dates, closes = utc.fetch_tip_closes(start_days=800)
        self.assertEqual(seen["args"], (
            (date.today() - timedelta(days=800)).isoformat(), "1d", True))
        self.assertEqual(dates, ["2026-12-08", "2026-12-09"])
        self.assertEqual(closes, [101.5, 102.0])

    def test_empty_history_raises(self) -> None:
        import sys
        import types

        class _Ticker:
            def __init__(self, symbol: str) -> None:
                pass

            def history(self, start=None, interval=None, auto_adjust=None):
                return None

        stub = types.ModuleType("yfinance")
        stub.Ticker = _Ticker
        with patch.dict(sys.modules, {"yfinance": stub}):
            with self.assertRaises(RuntimeError):
                utc.fetch_tip_closes()


class ZeroComputableRowsTests(unittest.TestCase):
    """I2（12-09 评审 r2）：取到 ≥MIN_ROWS 行但历史不足 12 个月 → 0 可算行
    必须 raise 进 ledger missing，不得静默成功（imported 0、missing 空、
    exit 0 的停更形态）。"""

    def _short_history(self) -> tuple[list[str], list[float]]:
        dates, closes = _dense("2026-11-01", 40)  # 40 行 ≥ MIN_ROWS=30，无 12 个月锚
        return dates, closes

    def test_update_tip_raises_on_zero_computable_rows(self) -> None:
        dates, closes = self._short_history()
        self.assertGreater(len(dates), utc.MIN_ROWS)
        with tempfile.TemporaryDirectory() as tmp:
            with patch.object(utc, "fetch_tip_closes", return_value=(dates, closes)):
                with self.assertRaises(RuntimeError):
                    utc.update_tip(Path(tmp))

    def test_main_records_missing_and_stays_zero(self) -> None:
        dates, closes = self._short_history()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(utc, "fetch_tip_closes", return_value=(dates, closes)), \
                 patch("market_data_io.resolve_data_root", return_value=root):
                code = utc.main([])
            self.assertEqual(code, 0)  # 仪表级：恒 exit 0
            self.assertFalse((root / "custom" / "us-tip-canary.jsonl").exists())
            lines = (root / ".state" / "run-log.jsonl").read_text(
                encoding="utf-8").splitlines()
            self.assertTrue(any('"missing"' in x and "us-tip-canary" in x
                                for x in lines if x.strip()))


class StaleAndGapAnnotationTests(unittest.TestCase):
    """m1/m2/K3（12-09 评审 r2）：读数截至注记、陈旧标注（>7 天）、
    防抖确认的隔缺口注记（>5 天）。"""

    def _seed(self, root: Path, rows: list[tuple[str, float]]) -> None:
        for d, v in rows:
            utc.append_record(root, series=utc.SERIES, name=utc.SERIES_NAME,
                              date=d, value=v, unit="%", source=utc.SOURCE_TAG)

    def test_stale_annotation_after_threshold(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-11-20", 0.5), ("2026-11-21", 0.4)])
            st = utc.tip_canary_state(root, today=date(2026, 12, 9))
            self.assertEqual(st["stale_days"], 18)
            text = utc.format_tip_canary_section(st)
            self.assertIn("读数截至 2026-11-21", text)  # K3：读数截至注记
            self.assertIn("读数已 18 天未更新，检查 TIP 档账本", text)  # m2

    def test_fresh_data_has_asof_note_but_no_stale_note(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-11-20", 0.5), ("2026-11-21", 0.4)])
            st = utc.tip_canary_state(root, today=date(2026, 11, 24))
            self.assertEqual(st["stale_days"], 3)
            text = utc.format_tip_canary_section(st)
            self.assertIn("读数截至 2026-11-21", text)
            self.assertNotIn("未更新", text)

    def test_gap_note_on_debounced_alarm(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed(root, [("2026-11-20", -0.5), ("2026-12-01", -0.6)])
            st = utc.tip_canary_state(root, today=date(2026, 12, 2))
            self.assertTrue(st["alarm_2d"])
            self.assertEqual(st["gap_days"], 11)
            text = utc.format_tip_canary_section(st)
            self.assertIn("**报警（最近两行防抖确认）**", text)
            self.assertIn("隔 11 日缺口", text)  # m1：防抖语义降级注记
            self.assertNotIn("读数已", text)  # stale_days=1，不触发陈旧


class MainTests(unittest.TestCase):
    """main 惯例对齐 test_us_liquidity：patch market_data_io.resolve_data_root。"""

    def test_fetch_failure_returns_zero_with_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.object(utc, "fetch_tip_closes",
                              side_effect=RuntimeError("网络断")), \
                 patch("market_data_io.resolve_data_root", return_value=root):
                code = utc.main(["--start-days", "30"])
            self.assertEqual(code, 0)  # 仪表级：恒 exit 0
            lines = (root / ".state" / "run-log.jsonl").read_text(
                encoding="utf-8").splitlines()
            self.assertEqual(
                sum("batch-us-tip-canary" in x for x in lines if x.strip()), 2)
            self.assertTrue(any('"missing"' in x and "us-tip-canary" in x
                                for x in lines))

    def test_success_path_writes_and_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dates, closes = _dense("2026-01-01", 60)
            with patch.object(utc, "MONTHS", (1,)), \
                 patch.object(utc, "fetch_tip_closes",
                              return_value=(dates, closes)), \
                 patch("market_data_io.resolve_data_root", return_value=root):
                code = utc.main(["--start-days", "30"])
            self.assertEqual(code, 0)
            self.assertTrue((root / "custom" / "us-tip-canary.jsonl").exists())
            rows = [json.loads(x) for x in
                    (root / ".state" / "run-log.jsonl").read_text(
                        encoding="utf-8").splitlines() if x.strip()]
            closes_rows = [r for r in rows if r.get("type") == "data-close"]
            self.assertEqual(len(closes_rows), 1)
            self.assertTrue(closes_rows[0].get("data_targets"))
            self.assertEqual(closes_rows[0].get("sources_used"), ["yfinance-tip"])


class LedgerKindContractTests(unittest.TestCase):
    """接线契约：batch-us-tip-canary 必须在 run_archive kind 白名单（同族
    2026-11-22 接线首跑前抓获的形态，test_us_liquidity 同款）。"""

    def test_kind_whitelisted(self) -> None:
        import batch_ledger
        run_archive = batch_ledger._load_run_archive()
        self.assertIn("batch-us-tip-canary", run_archive.KINDS)


if __name__ == "__main__":
    unittest.main()
