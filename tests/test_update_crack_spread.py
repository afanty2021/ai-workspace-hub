"""update_crack_spread 单测（Q-20261128-04 能源腿，2026-11-28）：全封闭不联网。

覆盖：3-2-1 换算（字面量锁 26.4）、三腿日期交集缺腿可见、$/gal→$/bbl 单位断裂
毒行拒收、价差毒带两侧、幂等 skip、0 行可算上抛、main 退出码（I-1 fail loud）、
常量字面量锁（PAT-20261128-05：改常量必须红）、kind 登记契约。
"""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import _test_paths  # noqa: F401
import update_crack_spread as ucs


def _legs(rb: dict[str, float], ho: dict[str, float], cl: dict[str, float]) -> dict:
    return {"rb": rb, "ho": ho, "cl": cl}


class ComputeTests(unittest.TestCase):
    def test_unit_conversion_literal(self) -> None:
        # (2×2.50 + 2.60)×42 − 3×80.00 = 319.2−240=79.2 → /3 = 26.4（字面量锁）
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 2.50}, {"2026-01-05": 2.60}, {"2026-01-05": 80.00}))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["value"], 26.4)
        self.assertEqual(rows[0]["date"], "2026-01-05")
        self.assertEqual(diag["missing"], [])
        self.assertEqual(diag["poisoned"], [])

    def test_missing_leg_visible_not_written(self) -> None:
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 2.50, "2026-01-06": 2.50},
            {"2026-01-05": 2.60, "2026-01-06": 2.60},
            {"2026-01-05": 80.00}))  # cl 缺 01-06
        self.assertEqual([r["date"] for r in rows], ["2026-01-05"])
        self.assertEqual(len(diag["missing"]), 1)
        self.assertIn("cl", diag["missing"][0]["reason"])

    def test_unit_break_poison(self) -> None:
        # rb=100.0 落 $/bbl 量级带（20~150）=$/gal 源断裂特征，拒收可见
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 100.0}, {"2026-01-05": 2.60}, {"2026-01-05": 80.00}))
        self.assertEqual(rows, [])
        self.assertEqual(len(diag["poisoned"]), 1)
        self.assertIn("单位断裂", diag["poisoned"][0]["reason"])

    def test_band_poison_cl(self) -> None:
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 2.50}, {"2026-01-05": 2.60}, {"2026-01-05": 500.0}))
        self.assertEqual(rows, [])
        self.assertIn("越毒带", diag["poisoned"][0]["reason"])

    def test_crack_band_both_sides(self) -> None:
        # 上越带：(2×4.50+5.00)×42−3×25 = 588−75=513 → /3=171 > 80
        _, hi = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 4.50}, {"2026-01-05": 5.00}, {"2026-01-05": 25.0}))
        self.assertEqual(len(hi["poisoned"]), 1)
        self.assertIn("crack=171.0", hi["poisoned"][0]["reason"])
        # 下越带：(2×0.60+0.60)×42−3×100 = 75.6−300 → /3≈-74.8 < -20
        _, lo = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 0.60}, {"2026-01-05": 0.60}, {"2026-01-05": 100.0}))
        self.assertEqual(len(lo["poisoned"]), 1)

    def test_unit_break_band_edges_are_closed(self) -> None:
        # C05（2026-11-30 评审 B-M1 恰等族）：单位断裂带 [20,150] 闭区间——
        # 恰 20/150 拒收且原因是「单位断裂」；开区间变异下原因漂成「越毒带」
        for gal in (20.0, 150.0):
            _, diag = ucs.compute_crack_rows(_legs(
                {"2026-01-05": gal}, {"2026-01-05": 2.60}, {"2026-01-05": 80.00}))
            self.assertEqual(len(diag["poisoned"]), 1, gal)
            self.assertIn("单位断裂", diag["poisoned"][0]["reason"], gal)

    def test_leg_bands_edges_are_closed(self) -> None:
        # C06：三腿毒带闭区间——恰在下/上沿的腿照收（开区间变异=拒收，此处须红）
        rows, _ = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 0.5}, {"2026-01-05": 2.00}, {"2026-01-05": 60.00}))
        self.assertEqual([r["value"] for r in rows], [-18.0])   # rb 下沿 0.5
        rows, _ = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 2.50}, {"2026-01-05": 5.5}, {"2026-01-05": 80.00}))
        self.assertEqual([r["value"] for r in rows], [67.0])    # ho 上沿 5.5
        rows, _ = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 1.00}, {"2026-01-05": 1.00}, {"2026-01-05": 20.00}))
        self.assertEqual([r["value"] for r in rows], [22.0])    # cl 下沿 20
        rows, _ = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 5.00}, {"2026-01-05": 4.00}, {"2026-01-05": 200.00}))
        self.assertEqual([r["value"] for r in rows], [-4.0])    # cl 上沿 200

    def test_crack_band_edges_are_closed(self) -> None:
        # C09：价差毒带 [-20,80] 闭区间——恰 ±沿的派生值照收（开区间变异=拒）
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 3.00}, {"2026-01-05": 2.00}, {"2026-01-05": 32.00}))
        self.assertEqual([r["value"] for r in rows], [80.0])    # 336−96=240/3
        self.assertEqual(diag["poisoned"], [])
        rows, diag = ucs.compute_crack_rows(_legs(
            {"2026-01-05": 1.00}, {"2026-01-05": 1.00}, {"2026-01-05": 62.00}))
        self.assertEqual([r["value"] for r in rows], [-20.0])   # 126−186=−60/3
        self.assertEqual(diag["poisoned"], [])


class ConstantLiteralLockTests(unittest.TestCase):
    """常量字面量锁（I-10/B-M-B1 同族）：改常量必须改测试，防自引用夹具自绿。"""

    def test_bands_are_literals(self) -> None:
        self.assertEqual(ucs.GAL_TO_BBL, 42.0)
        self.assertEqual(ucs.RB_GAL_BAND, (0.5, 5.0))
        self.assertEqual(ucs.HO_GAL_BAND, (0.5, 5.5))
        self.assertEqual(ucs.CL_BBL_BAND, (20.0, 200.0))
        self.assertEqual(ucs.UNIT_BREAK_BAND, (20.0, 150.0))
        self.assertEqual(ucs.CRACK_BBL_BAND, (-20.0, 80.0))

    def test_symbols_and_series_literals(self) -> None:
        self.assertEqual((ucs.RB_SYMBOL, ucs.HO_SYMBOL, ucs.CL_SYMBOL),
                         ("RB=F", "HO=F", "CL=F"))
        self.assertEqual(ucs.CRACK_SERIES, "us-321-crack")
        self.assertEqual(ucs.CRACK_SOURCE_TAG, "yfinance-rbf-hof-clf")


class UpdateTests(unittest.TestCase):
    def _good_legs(self) -> dict:
        return _legs(
            {"2026-09-01": 2.00, "2026-11-20": 2.50},
            {"2026-09-01": 2.00, "2026-11-20": 2.60},
            {"2026-09-01": 80.00, "2026-11-20": 80.00})
        # 09-01 行：(2×2.00+2.00)×42−3×80 = 252−240=12 → /3=4.0
        # 11-20 行：26.4；42d 基期取 ≤11-20−42d=10-09 → 09-01 行 → chg_42d=+22.4

    def test_writes_and_registers(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes",
                      return_value=self._good_legs()):
            stats = ucs.update_crack(Path(tmp), days=120)
            self.assertEqual(stats["imported"], 2)
            self.assertEqual(stats["last_value"], 26.4)
            self.assertEqual(stats["chg_42d"], 22.4)
            registry = json.loads((Path(tmp) / "custom" / "registry.json").read_text())
            self.assertIn("us-321-crack", registry)
            lines = (Path(tmp) / "custom" / "us-321-crack.jsonl").read_text().splitlines()
            self.assertEqual(json.loads(lines[-1])["value"], 26.4)
            self.assertEqual(json.loads(lines[-1])["unit"], "美元/桶")

    def test_idempotent_rerun_skips(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes",
                      return_value=self._good_legs()):
            ucs.update_crack(Path(tmp), days=120)
            stats = ucs.update_crack(Path(tmp), days=120)
        self.assertEqual(stats["imported"], 0)
        self.assertEqual(stats["skipped"], 2)

    def test_zero_rows_raises(self) -> None:
        disjoint = _legs({"2026-01-05": 2.50}, {"2026-01-06": 2.60},
                         {"2026-01-07": 80.00})
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes", return_value=disjoint):
            with self.assertRaises(RuntimeError):
                ucs.update_crack(Path(tmp), days=30)

    def test_all_poisoned_raises(self) -> None:
        boom = _legs({"2026-01-05": 100.0}, {"2026-01-05": 100.0},
                     {"2026-01-05": 80.00})
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes", return_value=boom):
            with self.assertRaises(RuntimeError):
                ucs.update_crack(Path(tmp), days=30)

    def test_empty_legs_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes",
                      return_value={"rb": {}, "ho": {}, "cl": {}}):
            with self.assertRaises(RuntimeError):
                ucs.update_crack(Path(tmp), days=30)


class MainPlumbingTests(unittest.TestCase):
    """argparse → main → update_crack 的参数透传（评审 B-I2 同族：G19–G23/C30/C52）。"""

    _STATS = {"imported": 1, "skipped": 0, "poisoned": 0, "missing": 0, "last_date": "2026-11-20",
              "last_value": 26.4, "last_legs": (2.5, 2.6, 80.0), "chg_42d": None, "chg_42d_pct": None}

    def test_days_and_force_pass_through(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("market_data_io.resolve_data_root", return_value=Path(tmp)), \
                patch("update_crack_spread.update_crack", return_value=dict(self._STATS)) as uc, \
                patch("sys.stdout"):
            self.assertEqual(ucs.main([]), 0)
            self.assertEqual(uc.call_args.kwargs["days"], 500)      # 缺省 500
            self.assertFalse(uc.call_args.kwargs["repair"])         # 不带 --force=不修
            self.assertEqual(ucs.main(["--days", "77", "--force"]), 0)
            self.assertEqual(uc.call_args.kwargs["days"], 77)       # --days 透传，不写死
            self.assertTrue(uc.call_args.kwargs["repair"])          # --force 透传到修复通道

    def test_out_of_range_days_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("market_data_io.resolve_data_root", return_value=Path(tmp)):
            for bad in ("0", "801"):
                with self.assertRaises(SystemExit) as cm:
                    ucs.main(["--days", bad])
                self.assertEqual(cm.exception.code, 2)

    def test_main_force_overwrites_seeded_bad_row(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            RepairChannelTests()._seed_bad(root)
            legs = UpdateTests._good_legs(self)
            with patch("market_data_io.resolve_data_root", return_value=root), \
                    patch("update_crack_spread.fetch_product_closes", return_value=legs), \
                    patch("sys.stdout"):
                self.assertEqual(ucs.main(["--days", "120", "--force"]), 0)
            last = json.loads((root / "custom" / "us-321-crack.jsonl").read_text().splitlines()[-1])
            self.assertEqual((last["date"], last["value"]), ("2026-11-20", 26.4))


class LedgerVisibilityTests(unittest.TestCase):
    """B-M4/C26-C29（2026-11-30 评审）：账本可见性四锁——sink 记痕、记源条件、
    零写入不记源、毒行进 missing，全部断言在 run-log data-close 行上。"""

    @staticmethod
    def _close_lines(root: Path) -> list[dict]:
        log_path = root / ".state" / "run-log.jsonl"
        return [json.loads(x) for x in log_path.read_text(encoding="utf-8").splitlines()
                if json.loads(x).get("type") == "data-close"]

    def _run(self, root: Path) -> int:
        with patch("market_data_io.resolve_data_root", return_value=root), \
                patch("update_crack_spread.fetch_product_closes",
                      return_value=UpdateTests._good_legs(self)), \
                patch("sys.stdout"):
            return ucs.main(["--days", "120"])

    def test_success_run_records_sink_and_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:            # 断言在 with 内
            root = Path(tmp)
            self.assertEqual(self._run(root), 0)
            closes = self._close_lines(root)
            self.assertEqual(len(closes), 1)
            row = closes[-1]
            self.assertEqual(row["sources_used"],
                             [ucs.CRACK_SOURCE_TAG])          # C28 恒空变异在此红
            # C26 sink 记痕（账本 data_targets 按 path 去重取最晚锚）
            self.assertEqual(len(row["data_targets"]), 1)
            entry = row["data_targets"][0]
            self.assertTrue(entry["path"].endswith("custom/us-321-crack.jsonl"),
                            entry)
            self.assertEqual(entry["anchor_date"], "2026-11-20")
            self.assertEqual(row["missing"], [])

    def test_zero_import_run_records_no_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(self._run(root), 0)
            self.assertEqual(self._run(root), 0)               # 幂等二跑全 skip
            closes = self._close_lines(root)
            self.assertEqual(len(closes), 2)
            self.assertEqual(closes[-1]["sources_used"],
                             [])                                # C27：零写入日不记源

    def test_poison_run_records_missing(self) -> None:
        legs = UpdateTests._good_legs(self)
        for key in ("rb", "ho", "cl"):                          # 交集日才判毒行
            legs[key]["2026-11-21"] = {"rb": 100.0, "ho": 2.60, "cl": 80.00}[key]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("market_data_io.resolve_data_root", return_value=root), \
                    patch("update_crack_spread.fetch_product_closes",
                          return_value=legs), \
                    patch("sys.stdout"):
                self.assertEqual(ucs.main(["--days", "120"]), 0)
            closes = self._close_lines(root)
            self.assertEqual(len(closes), 1)
            self.assertEqual(len(closes[-1]["missing"]), 1)     # C29：毒行进 missing
            self.assertEqual(closes[-1]["missing"][0]["item"], ucs.CRACK_SERIES)
            self.assertIn("poisoned=1", closes[-1]["missing"][0]["reason"])


class _FakeFrame:
    def __init__(self, pairs: list[tuple[str, float | None]]) -> None:
        import pandas as pd

        self._frame = pd.DataFrame(
            {"Close": [p[1] for p in pairs]},
            index=pd.DatetimeIndex([p[0] for p in pairs]))

    def iterrows(self):  # 模拟 yfinance 返回结构（真 DataFrame，逐行 try 走真路径）
        return self._frame.iterrows()


class FetchTests(unittest.TestCase):
    def test_filters_nonfinite_and_formats_dates(self) -> None:
        fake = SimpleNamespace(Ticker=lambda _sym: MagicMock(
            history=lambda **_kw: _FakeFrame(
                [("2026-11-26", 2.4951), ("2026-11-27", float("nan")),
                 ("2026-11-28", None)])))
        with patch.dict(sys.modules, {"yfinance": fake}):
            out = ucs.fetch_product_closes(30)
        self.assertEqual(out["rb"], {"2026-11-26": 2.4951})
        self.assertEqual(out["ho"], {"2026-11-26": 2.4951})
        self.assertEqual(out["cl"], {"2026-11-26": 2.4951})


class MainTests(unittest.TestCase):
    def _good_legs(self) -> dict:
        return UpdateTests._good_legs(self)

    def test_main_success_and_ledger_kind_registered(self) -> None:
        import run_archive

        self.assertIn("batch-crack-spread", run_archive.KINDS)
        with tempfile.TemporaryDirectory() as tmp, \
                patch("market_data_io.resolve_data_root", return_value=Path(tmp)), \
                patch("update_crack_spread.fetch_product_closes",
                      return_value=self._good_legs()):
            code = ucs.main(["--days", "120"])
            # 断言须在 with 内：TemporaryDirectory 退出即清理（兄弟测试同口径）
            self.assertEqual(code, 0)
            self.assertTrue((Path(tmp) / "custom" / "us-321-crack.jsonl").exists())

    def test_main_nonzero_when_fetch_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("market_data_io.resolve_data_root", return_value=Path(tmp)), \
                patch("update_crack_spread.fetch_product_closes",
                      return_value={"rb": {}, "ho": {}, "cl": {}}):
            self.assertEqual(ucs.main(["--days", "30"]), 1)

    def test_main_nonzero_when_zero_computable(self) -> None:
        disjoint = _legs({"2026-01-05": 2.50}, {"2026-01-06": 2.60},
                         {"2026-01-07": 80.00})
        with tempfile.TemporaryDirectory() as tmp, \
                patch("market_data_io.resolve_data_root", return_value=Path(tmp)), \
                patch("update_crack_spread.fetch_product_closes", return_value=disjoint):
            self.assertEqual(ucs.main(["--days", "30"]), 1)


def _et(iso: str) -> datetime:
    return datetime.fromisoformat(iso).replace(tzinfo=ZoneInfo("America/New_York"))


class SettlementGateTests(unittest.TestCase):
    """结算闸门（2026-11-30 评审 A-I3/D-I2）：CME 能源期货近 23 小时连续交易，
    ET 结算确认线之前的末根 bar 是进行中的动态值，当收盘写死=永久假读数。"""

    def test_settlement_constants_are_literals(self) -> None:
        self.assertEqual(ucs.CRACK_TZ, "America/New_York")
        self.assertEqual(ucs.CRACK_SETTLE_CONFIRM, "18:00")

    def test_tail_dropped_before_confirm_line(self) -> None:
        closes = {"2026-11-27": 2.4951, "2026-11-30": 2.50}
        for iso in ("2026-11-30T02:00:00", "2026-11-30T10:00:00", "2026-11-30T17:59:59"):
            out = ucs._drop_unsettled_tail(dict(closes), _et(iso), "x")
            self.assertEqual(list(out), ["2026-11-27"], iso)

    def test_tail_kept_from_confirm_line_and_after(self) -> None:
        closes = {"2026-11-27": 2.4951, "2026-11-30": 2.50}
        for iso in ("2026-11-30T18:00:00", "2026-11-30T23:59:59", "2026-12-01T09:00:00"):
            self.assertEqual(ucs._drop_unsettled_tail(dict(closes), _et(iso), "x"), closes, iso)

    def test_future_dated_tail_dropped_in_beijing_daytime(self) -> None:
        # 北京周二 10:00 = ET 周一 21:00：Globex 周一 18:00 ET 起的新场次 bar 已带周二日期
        closes = {"2026-11-27": 2.4951, "2026-11-30": 2.50, "2026-12-01": 2.51}
        out = ucs._drop_unsettled_tail(dict(closes), _et("2026-11-30T21:00:00"), "x")
        self.assertEqual(list(out), ["2026-11-27", "2026-11-30"])

    def test_empty_and_gate_off(self) -> None:
        self.assertEqual(ucs._drop_unsettled_tail({}, _et("2026-11-30T10:00:00"), "x"), {})
        closes = {"2026-11-30": 2.50}
        self.assertEqual(ucs._drop_unsettled_tail(dict(closes), _et("2026-11-30T10:00:00"), "x",
                                                    gate=False), closes)

    def test_now_none_reads_et_clock(self) -> None:
        with patch("update_crack_spread._now_et", return_value=_et("2026-11-30T10:00:00")) as clk:
            out = ucs._drop_unsettled_tail({"2026-11-30": 2.50}, None, "x")
        clk.assert_called_once()
        self.assertEqual(out, {})

    def test_drop_is_logged(self) -> None:
        with patch("update_crack_spread.log") as lg:
            ucs._drop_unsettled_tail({"2026-11-30": 2.50}, _et("2026-11-30T10:00:00"), "x")
        self.assertTrue(any("丢弃" in str(c.args[0]) for c in lg.call_args_list))

    def test_now_et_is_new_york_wall_clock(self) -> None:
        # 时区锁：不受进程 TZ 影响（子进程 TZ=UTC 下仍返回 ET 墙钟）
        import os
        import subprocess
        code_env = dict(os.environ, TZ="UTC", PYTHONDONTWRITEBYTECODE="1")
        snippet = ("import sys; sys.path.insert(0, %r); import _test_paths; import update_crack_spread as u; "
                   "n = u._now_et(); print(n.tzinfo.key, n.utcoffset())" % (str(Path(__file__).parent),))
        proc = subprocess.run([sys.executable, "-c", snippet], env=code_env, cwd=Path(__file__).parent,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stdout.decode())
        key, *rest = proc.stdout.decode().strip().splitlines()[-1].split()
        offset = " ".join(rest)
        self.assertEqual(key, "America/New_York")
        self.assertIn(offset, {"-1 day, 19:00:00", "-1 day, 20:00:00"})  # UTC−5 冬令 / UTC−4 夏令


class FetchContractTests(unittest.TestCase):
    """取数契约（评审 B-I4）：哪个常量当哪条腿、取数窗实参——夹具按 symbol 返回不同帧。"""

    _FRAMES = {"RB=F": [("2026-11-26", 2.4951), ("2026-11-27", 2.50)],
               "HO=F": [("2026-11-26", 2.60)],
               "CL=F": [("2026-11-26", 80.0)]}

    def _fake(self, frames=None) -> tuple[SimpleNamespace, list]:
        frames = frames or self._FRAMES
        calls: list = []

        def ticker(sym: str) -> SimpleNamespace:
            def history(**kw):
                calls.append((sym, kw))
                return _FakeFrame(frames[sym])
            return SimpleNamespace(history=history)
        return SimpleNamespace(Ticker=ticker), calls

    def test_symbol_mapping_is_pinned(self) -> None:
        fake, _ = self._fake()
        with patch.dict(sys.modules, {"yfinance": fake}), \
                patch("update_crack_spread._now_et", return_value=_et("2026-12-01T10:00:00")):
            out = ucs.fetch_product_closes(30)
        self.assertEqual(out["rb"], {"2026-11-26": 2.4951, "2026-11-27": 2.50})
        self.assertEqual(out["ho"], {"2026-11-26": 2.60})
        self.assertEqual(out["cl"], {"2026-11-26": 80.0})

    def test_history_window_args(self) -> None:
        fake, calls = self._fake()

        class _Today(date):
            @classmethod
            def today(cls):
                return date(2026, 11, 30)
        with patch.dict(sys.modules, {"yfinance": fake}), patch("update_crack_spread.date", _Today), \
                patch("update_crack_spread._now_et", return_value=_et("2026-11-30T19:00:00")):
            ucs.fetch_product_closes(500)
        self.assertEqual([c[0] for c in calls], ["RB=F", "HO=F", "CL=F"])
        for _, kw in calls:
            self.assertEqual(kw["interval"], "1d")
            self.assertFalse(kw["auto_adjust"])
            self.assertEqual(kw["end"], "2026-12-01")       # 今天+1：最新一根不被排除
            self.assertEqual(kw["start"], "2025-07-18")     # 今天+1−(500+1) 日历日

    def test_fetch_applies_settlement_gate(self) -> None:
        frame = [("2026-11-27", 2.50), ("2026-11-30", 2.51)]
        fake, _ = self._fake({s: frame for s in self._FRAMES})
        with patch.dict(sys.modules, {"yfinance": fake}), \
                patch("update_crack_spread._now_et", return_value=_et("2026-11-30T10:00:00")):
            self.assertEqual(ucs.fetch_product_closes(30)["rb"], {"2026-11-27": 2.50})
        with patch.dict(sys.modules, {"yfinance": fake}), \
                patch("update_crack_spread._now_et", return_value=_et("2026-11-30T19:00:00")):
            self.assertEqual(ucs.fetch_product_closes(30)["rb"],
                             {"2026-11-27": 2.50, "2026-11-30": 2.51})


class BaselineAndPoisonControlTests(unittest.TestCase):
    """42 日基线与毒带控制流（评审 B-I4：C07/C16/C18/C19/C20/C21）。"""

    @staticmethod
    def _legs3(values: dict[str, tuple[float, float, float]]) -> dict:
        return {"rb": {d: v[0] for d, v in values.items()},
                "ho": {d: v[1] for d, v in values.items()},
                "cl": {d: v[2] for d, v in values.items()}}

    def test_leg_poison_row_not_written_even_if_crack_would_be_in_band(self) -> None:
        # rb=5.5 越 RB 带；若控制流是 continue，(2×5.5+1.0)×42−3×100=204 → /3=68 落带内会被写
        rows, diag = ucs.compute_crack_rows(_legs({"2026-01-05": 5.5}, {"2026-01-05": 1.0},
                                                 {"2026-01-05": 100.0}))
        self.assertEqual(rows, [])
        self.assertIn("rb=5.5 越毒带", diag["poisoned"][0]["reason"])

    def test_cl_poison_reason_names_the_leg(self) -> None:
        _, diag = ucs.compute_crack_rows(_legs({"2026-01-05": 2.50}, {"2026-01-05": 2.60},
                                               {"2026-01-05": 500.0}))
        self.assertIn("cl=500.0 越毒带", diag["poisoned"][0]["reason"])

    def test_chg_base_is_latest_row_within_42_calendar_days(self) -> None:
        # 11-20 − 42 日 = 10-09（恰等在内）；基期取 ≤10-09 的最后一行 10-09（=12.4），不是窗内最老的 09-01（=4.0）
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes", return_value=self._legs3({
                    "2026-09-01": (2.00, 2.00, 80.0), "2026-10-09": (2.20, 2.20, 80.0),
                    "2026-11-20": (2.50, 2.60, 80.0)})):
            stats = ucs.update_crack(Path(tmp), days=120)
        self.assertEqual(stats["chg_42d"], 14.0)
        self.assertEqual(stats["chg_42d_pct"], 112.9)   # (26.4/12.4−1)×100

    def test_chg_none_when_no_row_in_window_and_on_zero_base(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes", return_value=self._legs3({
                    "2026-10-10": (2.20, 2.20, 80.0), "2026-11-20": (2.50, 2.60, 80.0)})):
            stats = ucs.update_crack(Path(tmp), days=120)   # 10-10 晚于 10-09：窗内无基期行
        self.assertIsNone(stats["chg_42d"])
        self.assertIsNone(stats["chg_42d_pct"])
        with tempfile.TemporaryDirectory() as tmp, \
                patch("update_crack_spread.fetch_product_closes", return_value=self._legs3({
                    "2026-10-09": (2.00, 2.00, 84.0), "2026-11-20": (2.50, 2.60, 80.0)})):
            stats = ucs.update_crack(Path(tmp), days=120)   # 基期恰为 0.0：百分比无定义
        self.assertEqual(stats["chg_42d"], 26.4)
        self.assertIsNone(stats["chg_42d_pct"])


class RepairChannelTests(unittest.TestCase):
    """--force 修复通道（评审 A-I3）：覆盖写 + 申报；不修不动旧行。"""

    def _seed_bad(self, root: Path) -> None:
        from save_custom_data import append_record
        append_record(root, series=ucs.CRACK_SERIES, name=ucs.CRACK_SERIES_NAME,
                      date="2026-11-20", value=99.0, unit="美元/桶", source="x")

    def _last(self, root: Path) -> dict:
        return json.loads((root / "custom" / "us-321-crack.jsonl").read_text().splitlines()[-1])

    def test_update_repair_overwrites_bad_row_and_reports(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_bad(root)
            with patch("update_crack_spread.fetch_product_closes",
                       return_value=UpdateTests._good_legs(self)) as fetch, \
                    patch("update_crack_spread.log") as lg:
                stats = ucs.update_crack(root, days=120, repair=True)
            self.assertFalse(fetch.call_args.kwargs.get("gate", True))   # --force 跳结算闸门
            self.assertEqual((stats["imported"], stats["skipped"]), (2, 0))
            self.assertEqual((self._last(root)["date"], self._last(root)["value"]), ("2026-11-20", 26.4))
            self.assertEqual(len((root / "custom" / "us-321-crack.jsonl").read_text().splitlines()), 2)
            self.assertTrue(any("覆盖写" in str(c.args[0]) and "2026-11-20" in str(c.args[0])
                                for c in lg.call_args_list))

    def test_update_without_repair_leaves_bad_row(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._seed_bad(root)
            with patch("update_crack_spread.fetch_product_closes",
                       return_value=UpdateTests._good_legs(self)) as fetch:
                stats = ucs.update_crack(root, days=120)
            self.assertTrue(fetch.call_args.kwargs.get("gate", True))
            self.assertEqual(stats["skipped"], 1)
            self.assertEqual(self._last(root)["value"], 99.0)


if __name__ == "__main__":
    unittest.main()
