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
            self.assertIn("**报警（近两行 2 日确认）**",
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
            self.assertIn("正常", utc.format_tip_canary_section(st2))

    def test_empty_degrades(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            st = utc.tip_canary_state(Path(tmp))
            self.assertEqual(st["state"], "empty")
            self.assertIn("序列为空", utc.format_tip_canary_section(st))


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
