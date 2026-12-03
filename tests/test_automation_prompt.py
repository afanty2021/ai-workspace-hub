"""automation_prompt 单测（2026-12-03，CronList 截断同族第 3 次复发后的修根件）。

全封闭：用临时 sqlite 仿 automations 表，不碰用户真实的 tasks-index.sqlite。
覆盖：导出逐字节一致与元数据摘要、WAL 未落盘数据也读得到（拷 db+wal 边车的理由）、
连续读取一致才采信、id/库/表结构缺失的退出码、verify 的逐字节比对与首个差异定位、标题核对。
"""

from __future__ import annotations

import contextlib
import io
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "system" / "scripts"))

import automation_prompt as ap  # noqa: E402

PROMPT_A = "工作目录 /x。每交易日早 8:35生成**盘前日报**。\n\n【简报】中文 ≤9 行：①②③\n"
PROMPT_B = "B 档 prompt"


def _make_db(path: Path, *, with_prompt_column: bool = True) -> None:
    columns = ("automation_id text primary key, title text, cron_expr text, "
               + ("prompt text, " if with_prompt_column else "")
               + "enabled int, lifecycle_status text, run_count int, updated_at int")
    con = sqlite3.connect(path)
    con.execute(f"create table automations ({columns})")
    if with_prompt_column:
        con.execute("insert into automations values (?,?,?,?,?,?,?,?)",
                    ("automation-a", "盘前日报", "35 8 * * 1-5", PROMPT_A, 1, "active", 16, 1796258101943))
        con.execute("insert into automations values (?,?,?,?,?,?,?,?)",
                    ("automation-b", "盘后批量", "10 18 * * *", PROMPT_B, 1, "active", 30, 1))
    else:
        con.execute("insert into automations values (?,?,?,?,?,?,?)",
                    ("automation-a", "盘前日报", "35 8 * * 1-5", 1, "active", 16, 1))
    con.commit()
    con.close()


class _Base(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.db = self.tmp / "tasks-index.sqlite"
        _make_db(self.db)

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = ap.main(list(argv))
        return code, out.getvalue(), err.getvalue()


class ExportTests(_Base):
    def test_export_writes_exact_prompt_and_prints_metadata(self) -> None:
        out = self.tmp / "nested" / "prompt.txt"
        code, _, err = self.run_cli("--db", str(self.db), "export", "--id", "automation-a", "--out", str(out))
        self.assertEqual(code, 0, err)
        self.assertEqual(out.read_bytes(), PROMPT_A.encode("utf-8"))
        self.assertIn("cron=35 8 * * 1-5", err)
        self.assertIn("enabled=1", err)
        self.assertIn(f"prompt_chars={len(PROMPT_A)}", err)

    def test_unknown_id_exit_2(self) -> None:
        code, _, err = self.run_cli("--db", str(self.db), "export", "--id", "automation-zzz",
                                    "--out", str(self.tmp / "p.txt"))
        self.assertEqual(code, 2)
        self.assertIn("automation-zzz", err)
        self.assertFalse((self.tmp / "p.txt").exists())

    def test_missing_db_exit_2(self) -> None:
        code, _, err = self.run_cli("--db", str(self.tmp / "nope.sqlite"), "export", "--id", "automation-a",
                                    "--out", str(self.tmp / "p.txt"))
        self.assertEqual(code, 2)
        self.assertIn("库不存在", err)

    def test_file_that_is_not_a_database_exit_2(self) -> None:
        bogus = self.tmp / "bogus.sqlite"
        bogus.write_bytes(b"this is not sqlite at all" * 100)
        code, _, err = self.run_cli("--db", str(bogus), "export", "--id", "automation-a",
                                    "--out", str(self.tmp / "p.txt"))
        self.assertEqual(code, 2)
        self.assertIn("automations 表失败", err)

    def test_schema_without_prompt_column_exit_2(self) -> None:
        other = self.tmp / "other.sqlite"
        _make_db(other, with_prompt_column=False)
        code, _, err = self.run_cli("--db", str(other), "export", "--id", "automation-a",
                                    "--out", str(self.tmp / "p.txt"))
        self.assertEqual(code, 2)
        self.assertIn("prompt", err)

    def test_reads_committed_wal_frames_that_are_not_checkpointed(self) -> None:
        # 在用库以 WAL 模式写入且不 checkpoint：主文件里还是旧值，新值只在 -wal 里
        writer = sqlite3.connect(self.db)
        self.addCleanup(writer.close)
        writer.execute("pragma journal_mode=wal")
        writer.execute("pragma wal_autocheckpoint=0")
        writer.execute("update automations set prompt=? where automation_id='automation-a'", ("WAL 里的新值\n",))
        writer.commit()
        self.assertTrue(Path(str(self.db) + "-wal").is_file())
        record = ap.load_automation(self.db, "automation-a")
        self.assertEqual(record["prompt"], "WAL 里的新值\n")
        # 真库未被本脚本改动：写连接仍持有旧快照之外的锁不受影响，主文件 mtime 不因读取而变
        before = self.db.stat().st_mtime_ns
        ap.load_automation(self.db, "automation-a")
        self.assertEqual(self.db.stat().st_mtime_ns, before)


class StabilityTests(_Base):
    @staticmethod
    def _rec(tag: str) -> dict[str, object]:
        return {"automation_id": "automation-a", "title": "t", "prompt": f"p-{tag}", "updated_at": tag}

    def test_two_consecutive_identical_reads_are_accepted(self) -> None:
        reads = [self._rec("1"), self._rec("2"), self._rec("2"), self._rec("9")]
        with patch.object(ap, "_read_once", side_effect=reads) as mock:
            record = ap.load_automation(self.db, "automation-a")
        self.assertEqual(record["prompt"], "p-2")
        self.assertEqual(mock.call_count, 3)

    def test_never_stable_raises(self) -> None:
        reads = [self._rec("1"), self._rec("2"), self._rec("3"), self._rec("4")]
        with patch.object(ap, "_read_once", side_effect=reads), self.assertRaises(RuntimeError) as ctx:
            ap.load_automation(self.db, "automation-a")
        self.assertIn("不一致", str(ctx.exception))


class VerifyTests(_Base):
    def _expect(self, text: str) -> Path:
        path = self.tmp / "expect.txt"
        path.write_text(text, encoding="utf-8")
        return path

    def test_identical_exit_0_with_title(self) -> None:
        argv = ("--db", str(self.db), "verify", "--id", "automation-a", "--expect", str(self._expect(PROMPT_A)),
                "--expect-title", "盘前日报")
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 0, err)
        self.assertIn("一致", err)

    def test_single_character_drift_is_located(self) -> None:
        index = PROMPT_A.index("9")  # 简报行数 9 被抄回 8
        drifted = PROMPT_A[:index] + "8" + PROMPT_A[index + 1:]
        argv = ("--db", str(self.db), "verify", "--id", "automation-a", "--expect", str(self._expect(drifted)))
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 1)
        self.assertIn(f"首个差异在第 {index} 个字符", err)
        self.assertIn("期望长度", err)

    def test_truncated_expectation_is_a_mismatch(self) -> None:
        argv = ("--db", str(self.db), "verify", "--id", "automation-a", "--expect", str(self._expect(PROMPT_A[:20])))
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 1)
        self.assertIn(f"首个差异在第 20 个字符（期望长度 20，实际长度 {len(PROMPT_A)}）", err)

    def test_title_mismatch_exit_1(self) -> None:
        argv = ("--db", str(self.db), "verify", "--id", "automation-a", "--expect", str(self._expect(PROMPT_A)),
                "--expect-title", "旧标题")
        code, _, err = self.run_cli(*argv)
        self.assertEqual(code, 1)
        self.assertIn("标题不一致", err)

    def test_missing_expect_file_exit_2(self) -> None:
        code, _, err = self.run_cli("--db", str(self.db), "verify", "--id", "automation-a",
                                    "--expect", str(self.tmp / "nope.txt"))
        self.assertEqual(code, 2)
        self.assertIn("对照文件不存在", err)


if __name__ == "__main__":
    unittest.main()
