"""automation_runs_health 单测（2026-12-22 D8，r5 X4 修根面）：tmp 库注入，全封闭。"""

from __future__ import annotations

import importlib.util
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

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


class AutomationRunsHealthTests(unittest.TestCase):
    def test_failed_reported_with_error_none_note(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": "failed", "error": None,
             "created_at": MS(NOW - timedelta(hours=5))},
            {"automation_id": "automation-2b56f6a0", "outcome": "succeeded",
             "created_at": MS(NOW - timedelta(hours=6))},
        ])
        lines = arh.scan(db, hours=48, now=NOW)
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
        lines = arh.scan(db, hours=48, now=NOW)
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
        lines = arh.scan(db, hours=48, now=NOW)
        self.assertIn("asleep=1", lines[0])
        self.assertIn("无 failed 无卡死", lines[0])

    def test_outside_window_and_missing_db(self) -> None:
        db = _mk_db([
            {"automation_id": "automation-1e7fca91", "outcome": "failed", "error": None,
             "created_at": MS(NOW - timedelta(hours=49))},  # 窗外
        ])
        lines = arh.scan(db, hours=48, now=NOW)
        self.assertIn("全部干净", lines[0])
        with self.assertRaises(FileNotFoundError):
            arh.scan(Path(tempfile.mkdtemp()) / "nope.sqlite", now=NOW)
        self.assertEqual(arh.main(["--db", str(Path(tempfile.mkdtemp()) / "nope.sqlite")]), 0)


if __name__ == "__main__":
    unittest.main()
