"""save_custom_data 单测。语义与行情层相反：默认拒绝覆盖（spec §5.4）。"""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

from _test_paths import REPO_ROOT  # noqa: F401

import market_data_io as mio  # noqa: E402
import save_custom_data as scd  # noqa: E402

# 无 fcntl 平台（Windows CI）降级无锁（单写者假设），并发防护按设计不存在
# （run_archive 测试同款 skipif 口径）
_NO_FLOCK = getattr(scd, "fcntl", None) is None


class CustomSeriesTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_append_registers_and_records(self) -> None:
        scd.append_record(self.root, series="korea-semi-export", name="韩国半导体出口",
                          date="2026-11-01", period="2026-10", value=275.0,
                          unit="亿美元", source="韩国关税厅 1-20 日初步")
        registry = json.loads((self.root / "custom" / "registry.json").read_text(encoding="utf-8"))
        self.assertEqual(registry["korea-semi-export"]["unit"], "亿美元")
        rows = scd.show_series(self.root, "korea-semi-export")
        self.assertEqual(rows[0]["period"], "2026-10")
        self.assertIn("recorded_at", rows[0])
        self.assertIsNone(rows[0].get("note"))

    def test_duplicate_rejected_unless_overwrite(self) -> None:
        kwargs = dict(series="x", name="X", date="2026-11-01", value=1.0,
                      unit="件", source="s")
        scd.append_record(self.root, **kwargs)
        with self.assertRaises(ValueError):
            scd.append_record(self.root, **dict(kwargs, value=2.0))  # kwargs 已含 value，必须 dict 覆盖而非重复传参
        scd.append_record(self.root, **dict(kwargs, value=2.0), overwrite=True)
        self.assertEqual(scd.show_series(self.root, "x")[-1]["value"], 2.0)
        self.assertEqual(len(scd.show_series(self.root, "x")), 1)  # 覆盖不追加

    def test_append_keeps_file_sorted_by_date(self) -> None:
        # 2026-11-30 评审 L16 补锁：乱序追加后文件按日期升序——show_series(tail=)
        # 与各消费方「末行=最新」的前提全靠这一行 sort
        scd.append_record(self.root, series="srt", name="S", date="2026-01-05",
                          value=5.0, unit="x", source="s")
        scd.append_record(self.root, series="srt", name="S", date="2026-01-02",
                          value=2.0, unit="x", source="s")
        lines = (self.root / "custom" / "srt.jsonl").read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(ln)["date"] for ln in lines],
                         ["2026-01-02", "2026-01-05"])
        self.assertEqual(scd.show_series(self.root, "srt", tail=1)[0]["value"], 5.0)

    def test_load_rows_skips_torn_line_and_warns(self) -> None:
        # 2026-11-28 A-M10 修根（逐行 try）此前零锁——评审 L13：回退成 raise 时
        # 一行坏行炸整段读取。锁：坏行跳过+告警、好行照读。
        path = self.root / "custom" / "trn.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps({"date": "2026-01-01", "value": 1.0}) + "\n"
            + '{"date": "2026-01-02", "val\n'
            + json.dumps({"date": "2026-01-03", "value": 3.0}) + "\n",
            encoding="utf-8")
        with patch("save_custom_data.log") as fake_log:
            rows = scd._load_rows(self.root, "trn")
        self.assertEqual([r["date"] for r in rows], ["2026-01-01", "2026-01-03"])
        self.assertTrue(any("torn" in str(c.args[0]) for c in fake_log.call_args_list))

    def test_load_rows_blank_lines_ignored_without_warning(self) -> None:
        # 评审 L14：空行/纯空白行是文件尾换行常态，不得当 torn 告警（噪声告警）
        path = self.root / "custom" / "blk.jsonl"
        path.parent.mkdir(parents=True)
        path.write_text(
            json.dumps({"date": "2026-01-01", "value": 1.0}) + "\n\n   \n"
            + json.dumps({"date": "2026-01-02", "value": 2.0}) + "\n",
            encoding="utf-8")
        with patch("save_custom_data.log") as fake_log:
            rows = scd._load_rows(self.root, "blk")
        self.assertEqual(len(rows), 2)
        fake_log.assert_not_called()

    def test_series_slug_whitelist_blocks_write_through(self) -> None:
        # I1：series 名零校验时 "../market/series/600276.SH" 会把行情序列文件当
        # custom 序列整文件重写（写穿污染）——与 save_news_snapshot 的 slug 守卫同构
        market = self.root / "market" / "series" / "600276.SH.jsonl"
        market.parent.mkdir(parents=True)
        market.write_text('{"date": "2026-11-02", "close": 71.0}\n', encoding="utf-8")
        for bad in ("../market/series/600276.SH", "UPPER", "a/b", "-lead"):
            with self.assertRaises(ValueError, msg=bad):
                scd.append_record(self.root, series=bad, name="x", date="2026-11-02",
                                  value=1.0, unit="u", source="s")
        self.assertEqual(market.read_text(encoding="utf-8"),
                         '{"date": "2026-11-02", "close": 71.0}\n')  # 行情文件未被碰
        self.assertFalse((self.root / "custom").exists())  # 校验在读 registry 之前，连目录都不建

    def test_nan_inf_value_rejected_before_any_write(self) -> None:
        # NaN 补靶（修错对象后的真靶点）：--value nan 经 argparse type=float 直达这里，
        # json.dumps 默认放行非标 NaN 字面量，一条毒行让 query_market 读整条 series 失败；
        # 校验在读 registry 之前，坏值连目录都不建（与 slug 守卫同位）
        for bad in (float("nan"), float("inf"), float("-inf")):
            with self.assertRaises(ValueError, msg=repr(bad)):
                scd.append_record(self.root, series="x", name="X", date="2026-11-03",
                                  value=bad, unit="件", source="s")
        self.assertFalse((self.root / "custom").exists())

    def test_import_csv_bad_series_name_rejected_whole_batch(self) -> None:
        # Minor②：坏 series 名循环前整批拒绝——旧行为逐行落进 except ValueError 计
        # skipped、退出 0，用户以为导入成功
        csv = self.root / "in.csv"
        csv.write_text("date,value,unit,source\n2026-11-03,1.0,件,s\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            scd.import_csv(self.root, "../market/series/600276.SH", csv)
        self.assertFalse((self.root / "custom").exists())  # 校验在任何写之前

    def test_csv_import_maps_columns_and_skips_existing(self) -> None:
        scd.append_record(self.root, series="x", name="X", date="2026-10-01",
                          value=9.0, unit="件", source="seed")
        csv = self.root / "in.csv"
        csv.write_text("date,period,value,unit,source,note,junk\n"
                       "2026-09-01,2026-09,3.0,件,s1,n1,忽略我\n"
                       "2026-10-01,,9.5,件,s2,,撞已有\n"
                       ",,坏行没日期,,,\n"
                       "2026-08-01,,不是数,件,s3,,\n", encoding="utf-8")
        stats = scd.import_csv(self.root, "x", csv)
        self.assertEqual(stats, {"imported": 1, "skipped": 3})
        rows = {r["date"]: r for r in scd.show_series(self.root, "x")}
        self.assertEqual(rows["2026-10-01"]["value"], 9.0)   # 撞已有跳过，没被改
        self.assertEqual(rows["2026-09-01"]["period"], "2026-09")
        self.assertNotIn("junk", rows["2026-09-01"])         # 其余列忽略

    def test_csv_import_overwrite_updates_existing(self) -> None:
        # --overwrite 路径此前零覆盖：撞已有日期应整行覆盖而非 skipped
        scd.append_record(self.root, series="x", name="X", date="2026-10-01",
                          value=9.0, unit="件", source="seed")
        csv = self.root / "in.csv"
        csv.write_text("date,value,unit,source\n2026-10-01,9.5,件,s2\n", encoding="utf-8")
        stats = scd.import_csv(self.root, "x", csv, overwrite=True)
        self.assertEqual(stats, {"imported": 1, "skipped": 0})
        rows = scd.show_series(self.root, "x")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["value"], 9.5)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_duplicate_append_cli_returns_1_not_traceback(self) -> None:
        # 与 update_finance_snapshots 同款干净收口：ValueError → log + 退出码 1，不出 CLI traceback
        argv = ["append", "--series", "x", "--name", "X", "--date", "2026-11-01",
                "--value", "1.0", "--unit", "件", "--source", "s"]
        with patch.object(mio, "resolve_data_root", return_value=self.root):
            self.assertEqual(scd.main(argv), 0)                    # 首次 append 成功
            self.assertEqual(scd.main(argv), 1)                    # 重复 append 被拒：干净退出 1

    def test_nan_inf_cli_returns_1_no_poison_row(self) -> None:
        # CLI 负样本：--value nan/inf 复用 main 的 ValueError 收口干净退出 1，毒行不落盘
        for bad in ("nan", "inf"):
            argv = ["append", "--series", "x", "--name", "X", "--date", "2026-11-03",
                    "--value", bad, "--unit", "件", "--source", "s"]
            with patch.object(mio, "resolve_data_root", return_value=self.root):
                self.assertEqual(scd.main(argv), 1, msg=bad)
        self.assertFalse((self.root / "custom" / "x.jsonl").exists())

    def test_csv_import_bad_series_cli_returns_1(self) -> None:
        # Minor② CLI 面：csv-import 坏 series 名干净退出 1，不出 traceback
        csv = self.root / "in.csv"
        csv.write_text("date,value,unit,source\n2026-11-03,1.0,件,s\n", encoding="utf-8")
        argv = ["csv-import", "--series", "BAD/NAME", "--file", str(csv)]
        with patch.object(mio, "resolve_data_root", return_value=self.root):
            self.assertEqual(scd.main(argv), 1)


@unittest.skipIf(_NO_FLOCK,
                 "无 fcntl 平台降级无锁（单写者假设），并发防护按设计不存在")
class SeriesLockTests(unittest.TestCase):
    """#33（Q-20261128-03 ④）：append_record 读-改-写收进序列级 flock。

    A 席五轮实证：两进程并发各写 300 行实存 ~305（锁外 check-then-write
    竞态=后写者整文件覆盖前者）。锁文件=custom/.locks/{series}.lock，独立
    于序列文件（序列写入走 tmp+replace 换 inode，锁文件永不替换）。"""

    def test_concurrent_appends_no_lost_rows(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            n_threads, per_thread = 4, 25

            def worker(k: int) -> None:
                for i in range(per_thread):
                    scd.append_record(root, series="lock-demo", name="ld",
                                      date=f"2026-{k + 1:02d}-{i + 1:02d}",
                                      value=float(k * 100 + i), unit="bp",
                                      source="t")

            threads = [threading.Thread(target=worker, args=(k,))
                       for k in range(n_threads)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            rows = scd.show_series(root, "lock-demo")
            self.assertEqual(len(rows), n_threads * per_thread,
                             "并发 append 丢行=锁未生效（#33 病灶复现）")
            self.assertEqual(
                len({r["date"] for r in rows}), n_threads * per_thread)

    def test_registry_not_rewritten_on_subsequent_append(self) -> None:
        # B-M3/L12（2026-11-30 评审）：registry 只在首次注册时写；每次 append
        # 都重写=锁外读-改-写放大。用 mtime_ns 钉住——重写（哪怕内容相同）
        # 时间戳必变，未重写则逐纳秒相等。
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scd.append_record(root, series="reg-demo", name="rd",
                              date="2026-01-01", value=1.0, unit="bp", source="t")
            reg = root / "custom" / "registry.json"
            m0 = reg.stat().st_mtime_ns
            scd.append_record(root, series="reg-demo", name="rd",
                              date="2026-01-02", value=2.0, unit="bp", source="t")
            scd.append_record(root, series="reg-demo", name="rd",
                              date="2026-01-03", value=3.0, unit="bp", source="t")
            self.assertEqual(reg.stat().st_mtime_ns, m0,
                             "registry 在非首次 append 被重写（L12 病灶）")

    def test_lock_file_lives_in_dedicated_locks_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scd.append_record(root, series="lock-demo", name="ld",
                              date="2026-01-01", value=1.0, unit="bp",
                              source="t")
            self.assertTrue((root / "custom" / ".locks" / "lock-demo.lock").exists())
            # 序列目录不混入锁文件残留（*.jsonl 通配消费方不受影响）
            self.assertNotIn(".locks", [p.name for p in (root / "custom").glob("*.jsonl")])

    def test_overwrite_rejection_inside_lock_still_raises(self) -> None:
        # 重复 (series,date) 拒绝语义在锁内保持（异常穿透 contextmanager 不破坏解锁）
        kwargs = dict(series="lock-demo", name="ld", date="2026-01-01",
                      value=1.0, unit="bp", source="t")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scd.append_record(root, **kwargs)
            with self.assertRaises(ValueError):
                scd.append_record(root, **dict(kwargs, value=2.0))
            self.assertEqual(len(scd.show_series(root, "lock-demo")), 1)

    def test_lock_released_after_exception_inside_body(self) -> None:
        # 2026-11-30 评审 L 族补锁：锁内抛异常后锁必须已释放——否则一次重复
        # 写入被拒后，后续所有 append 永久阻塞（finally 解锁块被删时在此红）
        import fcntl
        kwargs = dict(series="lock-demo", name="ld", date="2026-01-01",
                      value=1.0, unit="bp", source="t")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scd.append_record(root, **kwargs)
            with self.assertRaises(ValueError):
                scd.append_record(root, **dict(kwargs, value=2.0))
            with (root / "custom" / ".locks" / "lock-demo.lock").open("a+") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)  # 不抛=锁已释放
        # 正常返回后同样释放
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            scd.append_record(root, **dict(kwargs, date="2026-01-02"))
            with (root / "custom" / ".locks" / "lock-demo.lock").open("a+") as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


class NoFcntlDegradeTests(unittest.TestCase):
    def test_no_fcntl_platform_appends_without_lock(self) -> None:
        # 2026-11-30 评审 L08：`if fcntl is not None` 降级分支——Windows/无 fcntl
        # 平台 append 必须照常落盘（变异 `if True` 会 AttributeError 炸整条写入）
        with tempfile.TemporaryDirectory() as tmp, patch.object(scd, "fcntl", None):
            root = Path(tmp)
            path = scd.append_record(root, series="nofcntl", name="nf",
                                     date="2026-01-01", value=1.0, unit="bp",
                                     source="t")
            self.assertTrue(path.exists())
            self.assertEqual([r["value"] for r in scd.show_series(root, "nofcntl")],
                             [1.0])
            self.assertTrue((root / "custom" / ".locks" / "nofcntl.lock").exists())


if __name__ == "__main__":
    unittest.main()
