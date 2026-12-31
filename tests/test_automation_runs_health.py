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
        # r8 I-2：库缺失不再上抛短路——库侧跳过+汇总注明「库不可用」，launchd 段
        # 无条件执行（「库缺失×jsonl 有行」组合旧版整体吞且 exit 0 静默，席 A 探针
        # 实证 4 条真实失败记录零点名；检出网两个独立数据源解耦）
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        fd.write_text('{"ts":"2026-12-21 18:26:01","slot":"us-liquidity-slot","rc":1,"log":"/x.log"}\n',
                      encoding="utf-8")
        lines = arh.scan(Path(tempfile.mkdtemp()) / "nope.sqlite", now=NOW, launchd_path=fd)
        self.assertIn("launchd失败=1", lines[0])
        self.assertIn("（库不可用）", lines[0])
        self.assertTrue(any("LAUNCHD-FAIL us-liquidity-slot rc=1" in ln for ln in lines))
        self.assertTrue(any("库不可用" in ln for ln in lines))
        self.assertEqual(arh.main(["--db", str(Path(tempfile.mkdtemp()) / "nope.sqlite"),
                                   "--launchd-failures", str(fd)]), 0)

    def test_corrupt_db_still_reports_launchd_failures(self) -> None:
        # r8 I-2 第二形态：库损坏（sqlite3.Error）同样不吞 launchd 段
        bad = Path(tempfile.mkdtemp()) / "notadb.sqlite"
        bad.write_bytes(b"this is not a database" * 10)
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        fd.write_text('{"ts":"2026-12-21 21:01:44","slot":"qlib-download","rc":1,"log":"/y.log"}\n',
                      encoding="utf-8")
        lines = arh.scan(bad, now=NOW, launchd_path=fd)
        self.assertIn("launchd失败=1", lines[0])
        self.assertTrue(any("LAUNCHD-FAIL qlib-download rc=1" in ln for ln in lines))
        self.assertTrue(any("库不可用" in ln for ln in lines))

    def test_corrupt_db_with_empty_launchd_not_clean(self) -> None:
        # r9 M-2：「库损坏×launchd 无行」形态——failed/stuck/launchd_lines 全空时，
        # `or db_error` disjunct 是唯一阻止函数误报「全部干净」的条件（:195）。
        # 删该 disjunct 会令库损坏被静默吞成「全部干净」（检出网静默死亡，I-4 同族）。
        bad = Path(tempfile.mkdtemp()) / "notadb.sqlite"
        bad.write_bytes(b"this is not a database" * 10)
        lines = arh.scan(bad, now=NOW, launchd_path=NO_LAUNCHD)  # NO_LAUNCHD 不存在=launchd 无行
        self.assertTrue(any("库不可用" in ln for ln in lines))
        self.assertFalse(any("全部干净" in ln for ln in lines))


class LaunchdFailuresSectionTests(unittest.TestCase):
    """r6 I-5/D5：launchd 包装器失败状态文件段（rc≠0 → jsonl → 盘前 f 项扫描面）。"""

    def test_launchd_failures_reported_windowed_and_malformed(self) -> None:
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        # 窗（48h，cutoff=12-20 08:00，ts < cutoff 剔除）内两行：12-21 正常行 +
        # **恰在 cutoff 的行**（r8 M-3 锁窗语义：`<`→`<=` 或 hours−ε 均翻红）；
        # **cutoff−1min 行**在窗外（hours+ε 使 cutoff 后移即翻红）——±1min 窗漂移
        # 曾 0 红（席 B H3a-e），夹具按边界方向补行。坏行三形态：非 JSON / JSON
        # 非对象（r8 M-2：rec.get 曾 AttributeError 带栈炸出）/ 缺 ts 字段（H4d：
        # 给假默认时间戳曾 0 红）。空行必须跳过（H4e：计入坏行曾 0 红）。
        good_in = '{"ts":"2026-12-21 18:26:01","slot":"us-liquidity-slot","rc":1,"log":"/x.log"}'
        cut_row = '{"ts":"2026-12-20 08:00:00","slot":"qlib-download","rc":1,"log":"/edge.log"}'
        pre_out = '{"ts":"2026-12-20 07:59:00","slot":"qlib-download","rc":2,"log":"/z.log"}'
        good_out = '{"ts":"2026-12-19 09:00:00","slot":"qlib-download","rc":2,"log":"/y.log"}'
        bad = "not-json-at-all"
        notobj = "[1, 2]"
        nots = '{"slot":"x","rc":1}'  # 缺 ts
        fd.write_text("\n\n".join([good_out, pre_out, "", good_in, cut_row,
                                   "", bad, notobj, nots]) + "\n", encoding="utf-8")
        lines = arh.scan(_mk_db([]), hours=48, now=NOW, launchd_path=fd)
        self.assertIn("launchd失败=5", lines[0])  # 窗内 2 + 不可解析 3；窗外与空行不计数
        self.assertTrue(any("LAUNCHD-FAIL us-liquidity-slot rc=1" in ln for ln in lines))
        self.assertTrue(any("LAUNCHD-FAIL qlib-download rc=1" in ln for ln in lines))
        self.assertEqual(sum("不可解析行" in ln for ln in lines), 3)
        self.assertFalse(any("rc=2" in ln for ln in lines))  # 窗外行不点名（两条 rc=2 均窗外）
        self.assertTrue(any("log=/x.log" in ln for ln in lines))  # r8 M-3/H23：log= 字段显示锁

    def test_unreadable_state_file_flagged_not_crash(self) -> None:
        # r8 M-2：状态文件不可读（chmod 000）点名不炸（恒 exit 0 契约）
        import os
        if os.name != "posix":
            self.skipTest("非 POSIX：chmod 语义不同")
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        fd.write_text('{"ts":"2026-12-21 18:26:01","slot":"x","rc":1}\n', encoding="utf-8")
        os.chmod(fd, 0o000)
        try:
            lines = arh.scan(_mk_db([]), hours=48, now=NOW, launchd_path=fd)
        finally:
            os.chmod(fd, 0o644)
        self.assertTrue(any("状态文件不可读" in ln for ln in lines))

    def test_default_constants_locked(self) -> None:
        # r8 I-4：DEFAULT_LAUNCHD_FAILURES 常量零锁（三种写错全 0 红——写错=生产 f 项
        # 静默「尚无失败记录」，恰复活 r6 I-5 要堵的检出网静默死亡）；
        # r8 I-1：DEFAULT_HOURS=96 锁（48h×Mon-Fri=周五盲窗修根的常量面）
        self.assertEqual(arh.DEFAULT_LAUNCHD_FAILURES,
                         REPO_ROOT / "data" / ".state" / "launchd-failures.jsonl")
        self.assertEqual(arh.DEFAULT_HOURS, 96)

    def test_cli_flags_actually_control_window_and_paths(self) -> None:
        # r8 M-3/H16/H21/H22：main 三旗透传零锁（旧 main 级测试只断言 rc==0，旗子
        # 失效会静默读真实默认路径）；本发 capture stdout 使接线承重——--hours 控制
        # launchd 段窗（H19：scan 不透传 hours 曾 0 红）、--launchd-failures 控制路径
        from contextlib import redirect_stdout
        import io
        fd = Path(tempfile.mkdtemp()) / "launchd-failures.jsonl"
        now_real = datetime.now()
        in_row = (now_real - timedelta(hours=1)).strftime('{"ts":"%Y-%m-%d %H:%M:%S","slot":"in-window","rc":1,"log":"/i.log"}')
        out_row = (now_real - timedelta(hours=6)).strftime('{"ts":"%Y-%m-%d %H:%M:%S","slot":"out-window","rc":1,"log":"/o.log"}')
        fd.write_text(in_row + "\n" + out_row + "\n", encoding="utf-8")
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = arh.main(["--db", str(_mk_db([])), "--hours", "5",
                           "--launchd-failures", str(fd)])
        self.assertEqual(rc, 0)
        out = buf.getvalue()
        self.assertIn("窗口 5h", out)  # --hours 透传（非默认 96）
        self.assertIn("in-window", out)  # 1h 前行在 5h 窗内
        self.assertNotIn("out-window", out)  # 6h 前行在窗外
        self.assertNotIn("qlib-download", out)  # --launchd-failures 透传锁（H16）：旗子失效会读真实默认文件的 qlib 行
        self.assertIn("launchd失败=1", out)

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
