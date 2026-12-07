"""build_valuation_cache 单测（离线）：估值缓存写端 I-2（2026-12-07 评审）——分片/合并/增量/落盘契约。

网络零调用：client 注入假对象；落盘后用真读端 valuation_percentile.load_rows 回读（阳性对照）。
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

from _test_paths import REPO_ROOT

SCRIPTS = REPO_ROOT / "tools" / "daily-watch" / "scripts"
sys.path.insert(0, str(SCRIPTS))

_SPEC = importlib.util.spec_from_file_location("build_valuation_cache", SCRIPTS / "build_valuation_cache.py")
assert _SPEC and _SPEC.loader
BVC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(BVC)

_SPEC_VP = importlib.util.spec_from_file_location("valuation_percentile", SCRIPTS / "valuation_percentile.py")
assert _SPEC_VP and _SPEC_VP.loader
VP = importlib.util.module_from_spec(_SPEC_VP)
_SPEC_VP.loader.exec_module(VP)


class _FakeFrame:
    def __init__(self, records: list[dict]) -> None:
        self._records = records

    def to_dict(self, kind: str) -> list[dict]:
        assert kind == "records"
        return self._records


class _FakeClient:
    """记录调用参数的假 tushare client；窗口→行由 callable 映射给出。"""

    def __init__(self, responder) -> None:
        self.responder = responder
        self.calls: list[tuple[str, str, str]] = []

    def daily_basic(self, ts_code: str, start_date: str, end_date: str, fields: str) -> _FakeFrame:
        self.calls.append((ts_code, start_date, end_date))
        assert fields == BVC.FIELDS  # 表头契约：只取六列
        return _FakeFrame(self.responder(start_date, end_date))


def _rec(day: str, pe: float, close: float = 100.0) -> dict:
    return {"ts_code": "000000.SZ", "trade_date": day, "close": close,
            "total_mv": 10000.0, "pb": pe + 1, "pe_ttm": pe}


class ChunkTests(unittest.TestCase):
    def test_year_chunks_split_and_align(self) -> None:
        chunks = list(BVC.year_chunks("19940101", "20261204"))
        self.assertEqual(chunks[0], ("19940101", "20031231"))
        self.assertEqual(chunks[-1], ("20240101", "20261204"))  # 尾片裁到 end（多拉无害但不必）
        self.assertEqual(chunks[0][1][:4], "2003")  # 10 年一片
        self.assertEqual(len(chunks), 4)  # 1994..2026 = 33 年 → 4 片
        # 首片裁到 start：增量起点不被扩成整年
        self.assertEqual(list(BVC.year_chunks("20261204", "20261204")), [("20261204", "20261204")])

    def test_compact_day_normalizes_iso_and_compact(self) -> None:
        self.assertEqual(BVC.compact_day("2026-12-04"), "20261204")
        self.assertEqual(BVC.compact_day("20261204"), "20261204")

    def test_next_day(self) -> None:
        self.assertEqual(BVC.next_day("20261204"), "20261205")
        self.assertEqual(BVC.next_day("20261130"), "20261201")
        self.assertEqual(BVC.next_day("20261231"), "20270101")


class MergeTests(unittest.TestCase):
    def test_new_overrides_old_and_sorts(self) -> None:
        old = [_rec("20261204", 10.0), _rec("20261203", 9.0)]
        new = [_rec("20261204", 10.5)]  # 同日新值覆盖
        merged = BVC.merge_rows(old, new)
        self.assertEqual([r["trade_date"] for r in merged], ["20261203", "20261204"])
        self.assertEqual(merged[-1]["pe_ttm"], 10.5)

    def test_iso_and_compact_keys_dedupe_together(self) -> None:
        merged = BVC.merge_rows([_rec("2026-12-04", 10.0)], [_rec("20261204", 11.0)])
        self.assertEqual(len(merged), 1)  # 两种写法是同一天，不产生影子行
        self.assertEqual(merged[0]["trade_date"], "20261204")

    def test_legacy_iso_rows_normalized_on_merge(self) -> None:
        # 复查 r2 M-4：存量 ISO 行合并后 trade_date 归一压缩式，文件内单形态
        merged = BVC.merge_rows(
            [_rec("2026-12-03", 9.0), _rec("2026-12-04", 10.0)], [_rec("20261205", 11.0)])
        self.assertEqual([r["trade_date"] for r in merged],
                         ["20261203", "20261204", "20261205"])

    def test_clean_maps_nan_and_none_to_empty(self) -> None:
        nan = float("nan")
        self.assertEqual(BVC._clean(nan), "")
        self.assertEqual(BVC._clean(None), "")
        self.assertEqual(BVC._clean(69.0836), "69.0836")


class BuildTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def _client(self, responder) -> _FakeClient:
        return _FakeClient(responder)

    def test_full_pull_from_empty_cache_writes_reader_compatible_csv(self) -> None:
        client = self._client(lambda a, b: [_rec("20260401", 40.0), _rec("20260402", 41.0)]
                              if b == "20261204" else [])  # 行落在尾片（end 已裁边界）
        stats = BVC.build("000000.SZ", self.root, "20261204", client=client)
        self.assertEqual(stats["rows"], 2)
        self.assertEqual((stats["first"], stats["last"]), ("20260401", "20260402"))
        # 阳性对照：真读端能读回且列齐全
        rows = VP.load_rows(stats["path"])
        self.assertEqual([r["pe_ttm"] for r in rows], ["40.0", "41.0"])

    def test_incremental_pull_starts_next_day_and_dedupes(self) -> None:
        csv_path = self.root / "market" / "valuation" / "000000.SZ.csv"
        csv_path.parent.mkdir(parents=True)
        csv_path.write_text(
            "ts_code,trade_date,close,total_mv,pb,pe_ttm\n"
            "000000.SZ,20261203,99.0,9000.0,10.0,9.0\n", encoding="utf-8")

        seen: list[str] = []

        def respond(a: str, b: str) -> list[dict]:
            seen.append(f"{a}~{b}")
            return [_rec("20261204", 40.0)]  # 窗口内只有末行次日；同日覆盖由 MergeTests 单独锁

        stats = BVC.build("000000.SZ", self.root, "20261204", client=self._client(respond))
        self.assertEqual(seen, ["20261204~20261204"])  # 增量起点 = 末行次日且片边界精确
        self.assertEqual(stats["added"], 1)
        rows = VP.load_rows(csv_path)
        self.assertEqual([r["pe_ttm"] for r in rows], ["9.0", "40.0"])  # 旧 12-03 行不被覆盖

    def test_added_and_refreshed_counted_separately(self) -> None:
        # 复查 r2 M-4：同日刷值计 refreshed、不并入 added
        csv_path = self.root / "market" / "valuation" / "000000.SZ.csv"
        csv_path.parent.mkdir(parents=True)
        csv_path.write_text(
            "ts_code,trade_date,close,total_mv,pb,pe_ttm\n"
            "000000.SZ,20261203,99.0,9000.0,10.0,9.0\n", encoding="utf-8")

        def respond(a: str, b: str) -> list[dict]:
            return [_rec("20261203", 9.5), _rec("20261204", 40.0)]  # 12-03 刷值 + 12-04 新增

        stats = BVC.build("000000.SZ", self.root, "20261204", client=self._client(respond))
        self.assertEqual((stats["added"], stats["refreshed"]), (1, 1))
        rows = VP.load_rows(csv_path)
        self.assertEqual([r["pe_ttm"] for r in rows], ["9.5", "40.0"])  # 刷值与新增都落盘

    def test_cache_already_current_skips_fetch(self) -> None:
        csv_path = self.root / "market" / "valuation" / "000000.SZ.csv"
        csv_path.parent.mkdir(parents=True)
        csv_path.write_text(
            "ts_code,trade_date,close,total_mv,pb,pe_ttm\n"
            "000000.SZ,20261204,99.0,9000.0,10.0,9.0\n", encoding="utf-8")
        client = self._client(lambda a, b: self.fail("已到 end 不应发请求"))
        stats = BVC.build("000000.SZ", self.root, "20261204", client=client)
        self.assertEqual(stats["added"], 0)
        self.assertEqual(stats["refreshed"], 0)  # 复查 r2 M-4：早退分支统计形状齐全
        self.assertIn("无新增", stats["note"])

    def test_force_ignores_cache_and_uses_start_override(self) -> None:
        csv_path = self.root / "market" / "valuation" / "000000.SZ.csv"
        csv_path.parent.mkdir(parents=True)
        csv_path.write_text(
            "ts_code,trade_date,close,total_mv,pb,pe_ttm\n"
            "000000.SZ,20201231,99.0,9000.0,10.0,9.0\n", encoding="utf-8")
        seen: list[str] = []

        def respond(a: str, b: str) -> list[dict]:
            seen.append(a)
            return [_rec("20260105", 40.0)]

        stats = BVC.build("000000.SZ", self.root, "20261204", force=True,
                          start_override="20260101", client=self._client(respond))
        self.assertEqual(seen, ["20260101"])  # --force + --start：不读旧缓存起点
        self.assertEqual(stats["rows"], 1)  # 旧 2020 行被全量重拉覆盖


class CliTests(unittest.TestCase):
    def test_invalid_end_is_hard_error(self) -> None:
        with self.assertRaises(SystemExit) as cm:
            BVC.main(["000000.SZ", "--data-root", "/tmp", "--end", "2026-13-40"])
        self.assertIn("非法日期", str(cm.exception.code))


if __name__ == "__main__":
    unittest.main()
