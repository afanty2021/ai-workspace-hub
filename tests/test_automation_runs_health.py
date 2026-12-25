"""automation_runs_health 单测（2026-12-22 D8，r5 X4 修根面）：tmp 库注入，全封闭。
2026-12-25 r6 扩展：launchd 失败状态文件段（I-5/D5）+ 两读一致（M-3）+ sqlite 容错。"""

from __future__ import annotations

import importlib.util
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from _test_paths import REPO_ROOT  # noqa: F401

_spec = importlib.util.spec_from_file_location(
    "automation_runs_health", REPO_ROOT / "system" / "scripts" / "automation_runs_health.py"
)
arh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(arh)


def _mk_db(rows: list[dict]) -> Path:
    p = Path(tempfile.mkdtemp()) / "tasks-index.sqlite"
    con = sqlite3.connect(p)
    con.execute(
        "create table automation_runs (run_id text, automation_id text, trigger text,"
        " outcome text, error text, created_at integer, updated_at integer)"
    )
    now_ms = int(datetime(2026, 12, 22, 8, 0).timestamp() * 1000)
    for i, r in enumerate(rows):
        con.execute(
            "insert into automation_runs values (?,?,?,?,?,?,?)",
            (r.get("run_id", f"r{i}"), r.get("automation_id", "automation-aaaa2222"),
             r.get("trigger", "schedule"), r.get("outcome"), r.get("error"),
             r.get("created_at", now_ms), r.get("updated_at", now_ms)),
        )
    con.commit()
    con.close()
    return p


NOW = datetime(2026, 12, 22, 8, 0)
MS = lambda dt: int(dt.timestamp() * 1000)  # noqa: E731
# launchd 失败文件隔离路径（防真实 data/.state 泄进测试面——今晚起该文件会有真实失败行）
NO_LAUNCHD = Path(tempfile.mkdtemp()) / "no-launchd-failures.jsonl"


class AutomationRunsHealthTests(unittest.TestCase):
    def test_failed_reported_with_error_none_note(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": "failed", "error": None,
             "created_at": MS(NOW - timedelta(hours=5))},
            {"automation_id": "automation-2b56f6a0", "outcome": "succeeded",
             "created_at": MS(NOW - timedelta(hours=6))},
        ])
        lines = arh.scan(db, hours=48, now=NOW, launchd_path=NO_LAUNCHD)
        self.assertIn("failed=1", lines[0])
        self.assertTrue(any("FAILED …1e7fca91" in ln for ln in lines))
        self.assertTrue(any("error=None（无诊断信息）" in ln for ln in lines))
        self.assertFalse(any("2b56f6a0" in ln for ln in lines))  # succeeded 不点名

    def test_stuck_running_over_threshold(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": "running",
             "created_at": MS(NOW - timedelta(hours=41)),
             "updated_at": MS(NOW - timedelta(hours=41))},  # 41h 未推进=卡死
            {"automation_id": "automation-2b56f6a0", "outcome": "running",
             "created_at": MS(NOW - timedelta(minutes=5)),
             "updated_at": MS(NOW - timedelta(minutes=2))},  # 真在跑
        ])
        lines = arh.scan(db, hours=48, now=NOW, launchd_path=NO_LAUNCHD)
        self.assertIn("卡死running=1", lines[0])
        self.assertTrue(any("RUNNING-STUCK …1e7fca91" in ln and "卡死 41h" in ln for ln in lines))
        self.assertFalse(any("2b56f6a0" in ln for ln in lines))

    def test_asleep_counted_and_clean_when_none(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": None,
             "error": "computer_asleep_or_app_not_running",
             "created_at": MS(NOW - timedelta(hours=10))},
            {"automation_id": "automation-2b56f6a0", "outcome": "succeeded",
             "created_at": MS(NOW - timedelta(hours=11))},
        ])
        lines = arh.scan(db, hours=48, now=NOW, launchd_path=NO_LAUNCHD)
        self.assertIn("asleep=1", lines[0])
        self.assertIn("无 failed 无卡死", lines[0])

    def test_outside_window_and_missing_db(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": "failed", "error": None,
             "created_at": MS(NOW - timedelta(hours=49))},  # 窗外
        ])
        lines = arh.scan(db, hours=48, now=NOW, launchd_path=NO_LAUNCHD)
        self.assertIn("全部干净", lines[0])
        with self.assertRaises(FileNotFoundError):
            arh.scan(Path(tempfile.mkdtemp()) / "nope.sqlite", now=NOW, launchd_path=NO_LAUNCHD)
        self.assertEqual(arh.main(["--db", str(Path(tempfile.mkdtemp()) / "nope.sqlite"),
                                   "--launchd-failures", str(NO_LAUNCHD)]), 0)


class LaunchdFailuresSectionTests(unittest.TestCase):
    """r6 I-5/D5：launchd 包装器失败状态文件段（rc≠0 → jsonl → 盘前 f 项扫描面）。"""

    def test_launchd_failures_reported_windowed_and_malformed(self) -> None:
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        good_in = '{"ts":"2026-12-21 18:26:01","slot":"us-liquidity-slot","rc":1,"log":"/x.log"}'
        good_out = '{"ts":"2026-12-19 09:00:00","slot":"qlib-download","rc":2,"log":"/y.log"}'
        bad = "not-json-at-all"
        fd.write_text("\n".join([good_out, good_in, bad]) + "\n", encoding="utf-8")
        lines = arh.scan(_mk_db([]), hours=48, now=NOW, launchd_path=fd)
        self.assertIn("launchd失败=2", lines[0])  # 窗内 1 + 不可解析 1；窗外不计数
        self.assertTrue(any("LAUNCHD-FAIL us-liquidity-slot rc=1" in ln for ln in lines))
        self.assertTrue(any("不可解析行" in ln for ln in lines))
        self.assertFalse(any("qlib-download" in ln for ln in lines))  # 窗外行不点名

    def test_launchd_missing_file_is_silent(self) -> None:
        lines = arh.scan(_mk_db([]), hours=48, now=NOW,
                         launchd_path=Path(tempfile.mkdtemp()) / "none.jsonl")
        self.assertEqual(len(lines), 1)
        self.assertIn("全部干净", lines[0])

    def test_stage_field_shown_when_present(self) -> None:
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        fd.write_text('{"ts":"2026-12-21 18:26:01","slot":"premarket-0835","rc":8,'
                      '"stage":"provider-config-missing","log":"/x.log"}\n', encoding="utf-8")
        lines = arh.scan(_mk_db([]), hours=48, now=NOW, launchd_path=fd)
        self.assertTrue(any("stage=provider-config-missing" in ln for ln in lines))

    def test_two_read_mismatch_noted(self) -> None:
        db = _mk_db([{"automation_id": "automation-1e7fca91", "outcome": "failed",
                      "error": None, "created_at": MS(NOW - timedelta(hours=5))}])
        rows = arh._read_runs_once(db)
        with mock.patch.object(arh, "_read_runs_once", side_effect=[rows[:0], rows]):
            lines = arh.scan(db, hours=48, now=NOW, launchd_path=NO_LAUNCHD)
        self.assertTrue(any("两读不一致" in ln for ln in lines))
        self.assertTrue(any("FAILED …1e7fca91" in ln for ln in lines))  # 以第二读为准

    def test_sqlite_error_exits_zero(self) -> None:
        bad = Path(tempfile.mkdtemp()) / "notadb.sqlite"
        bad.write_bytes(b"this is not a database" * 10)
        self.assertEqual(arh.main(["--db", str(bad),
                                   "--launchd-failures", str(NO_LAUNCHD)]), 0)


if __name__ == "__main__":
    unittest.main()
