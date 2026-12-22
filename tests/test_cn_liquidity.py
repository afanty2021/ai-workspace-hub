"""update_cn_liquidity 单测（Q-20261109-04 C3）：全封闭不联网。

覆盖：Shibor datacenter 解析（REPORT_DATE 截断/非数值行剔除/倒序转正序/重试）、
社融 MOFCOM 解析（YYYYMM 与 YYYY-MM 双格式/非数组响应拒绝）、append 幂等 skip。
"""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import _test_paths  # noqa: F401
import update_cn_liquidity as ucl
from save_custom_data import append_record


def _dc_response(rows: list[dict]) -> MagicMock:
    mock = MagicMock()
    mock.raise_for_status.return_value = None
    mock.json.return_value = {"success": True, "result": {"data": rows, "pages": 1}}
    return mock


class ShiborTests(unittest.TestCase):
    @patch("update_cn_liquidity.requests.get",
           return_value=_dc_response([
               {"REPORT_DATE": "2026-11-06 00:00:00", "IR_RATE": 1.346},
               {"REPORT_DATE": "2026-11-05 00:00:00", "IR_RATE": 1.323},
               {"REPORT_DATE": None, "IR_RATE": 1.5},        # 缺日期剔除
               {"REPORT_DATE": "2026-11-04 00:00:00", "IR_RATE": "x"},  # 非数值剔除
           ]))
    def test_parse_and_reorder(self, mock_get) -> None:
        rows = ucl.fetch_shibor_rows("101")
        self.assertEqual([r["date"] for r in rows], ["2026-11-05", "2026-11-06"])
        self.assertEqual(rows[-1]["value"], 1.346)
        # filter 里嵌 indicator 码（URL 编码字面量，同财报日历拼接惯例）
        self.assertIn("INDICATOR_ID%3D%22101%22", mock_get.call_args.args[0])

    def test_success_false_raises(self) -> None:
        bad = MagicMock()
        bad.raise_for_status.return_value = None
        bad.json.return_value = {"success": False}
        with patch("update_cn_liquidity.requests.get", return_value=bad):
            with self.assertRaises(RuntimeError):
                ucl.fetch_shibor_rows("001")

    def test_retry_once_on_network_error(self) -> None:
        import requests as _rq
        good = _dc_response([{"REPORT_DATE": "2026-11-06 00:00:00", "IR_RATE": 1.3}])
        with patch("update_cn_liquidity.requests.get",
                   side_effect=[_rq.ConnectionError("drop"), good]) as mock_get, \
                patch("update_cn_liquidity.time.sleep"):
            rows = ucl.fetch_shibor_rows("001")
        self.assertEqual(len(rows), 1)
        self.assertEqual(mock_get.call_count, 2)


class CnTreasuryTests(unittest.TestCase):
    @patch("update_cn_liquidity.requests.get",
           return_value=_dc_response([
               {"SOLAR_DATE": "2026-11-12 00:00:00", "EMM00166466": 1.6032},
               {"SOLAR_DATE": "2026-11-11 00:00:00", "EMM00166466": 1.6039},
               {"SOLAR_DATE": "bad", "EMM00166466": 1.5},          # 非法日期剔除
               {"SOLAR_DATE": "2026-11-10 00:00:00", "EMM00166466": None},  # 缺值剔除（T+1 空行）
           ]))
    def test_parse_field_and_reorder(self, mock_get) -> None:
        rows = ucl.fetch_cn_treasury_rows("EMM00166466")
        self.assertEqual([r["date"] for r in rows], ["2026-11-11", "2026-11-12"])
        self.assertEqual(rows[-1]["value"], 1.6032)
        url = mock_get.call_args.args[0]
        self.assertIn("RPTA_WEB_TREASURYYIELD", url)
        self.assertIn("EMM00166466", url)  # 期限字段进 columns

    def test_main_cn10y_writes_series_and_ledger(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("update_cn_liquidity.requests.get", return_value=_dc_response(
                    [{"SOLAR_DATE": "2026-11-12 00:00:00", "EMM00166466": 1.6032}])), \
                    patch("market_data_io.resolve_data_root", return_value=root):
                rc = ucl.main(["--only", "cn10y"])
            self.assertEqual(rc, 0)
            rows = [json.loads(line) for line in
                    (root / "custom" / "cn-10y-treasury.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(rows[0]["value"], 1.6032)
            ledger = [json.loads(line) for line in
                      (root / ".state" / "run-log.jsonl").read_text(encoding="utf-8").splitlines()
                      if line.strip()]
            self.assertEqual([r["type"] for r in ledger], ["open", "data-close"])
            self.assertTrue(ledger[1]["data_targets"][0]["path"].endswith(
                "custom/cn-10y-treasury.jsonl"))
            self.assertEqual(ledger[1]["data_targets"][0]["anchor_date"], "2026-11-12")
            self.assertEqual(ledger[1]["sources_used"], ["eastmoney-datacenter"])

    def test_cn10y_failure_fails_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with patch("update_cn_liquidity.update_cn_treasury",
                       side_effect=RuntimeError("dc down")), \
                    patch("market_data_io.resolve_data_root", return_value=Path(tmp)):
                rc = ucl.main(["--only", "cn10y"])
            self.assertEqual(rc, 1)  # 同 Shibor 语义：东财主通道失败=非零（vs 社融降级）


class SocialFinancingTests(unittest.TestCase):
    @patch("update_cn_liquidity.requests.post", return_value=MagicMock(
        json=lambda: [{"date": "202603", "tiosfs": 52240.0},
                      {"date": "2026-04", "tiosfs": 6245.0},
                      {"date": "bad", "tiosfs": 1.0}]))
    def test_parse_both_month_formats(self, mock_post) -> None:
        rows = ucl.fetch_social_financing_rows()
        self.assertEqual([r["period"] for r in rows], ["2026-03", "2026-04"])
        self.assertEqual(rows[0]["value"], 52240.0)

    @patch("update_cn_liquidity.requests.post", return_value=MagicMock(
        json=lambda: {"unexpected": "shape"}))
    def test_non_array_response_rejected(self, mock_post) -> None:
        with self.assertRaises(RuntimeError):
            ucl.fetch_social_financing_rows()


class AppendIdempotencyTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_same_day_append_is_skip_not_overwrite(self) -> None:
        append_record(self.root, series="shibor-1w", name="Shibor 1周",
                      date="2026-11-06", value=1.346, unit="%", source="t")
        stats = ucl._append_many(self.root, series="shibor-1w", name="Shibor 1周",
                                 unit="%", source="t",
                                 items=[{"date": "2026-11-06", "value": 1.999},
                                        {"date": "2026-11-07", "value": 1.35}])
        self.assertEqual(stats, {"imported": 1, "skipped": 1})  # 旧日期 skip 不静默重写
        import json
        rows = [json.loads(x) for x in
                (self.root / "custom" / "shibor-1w.jsonl").read_text(encoding="utf-8").splitlines()]
        self.assertEqual(rows[0]["value"], 1.346)  # 人工/先写值未被覆盖


class MainDegradeTests(unittest.TestCase):
    # main 型测试必须同时 mock resolve_data_root：batch_ledger 接入后 main 会
    # open_batch 写运行账本——裸跑会打真实 data/.state（2026-11-09 实测留过 sentinel）。
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._root = Path(self._tmp.name)

    def test_social_failure_does_not_fail_exit_code(self) -> None:
        # 降级语义：社融（MOFCOM gov 站风险）失败只告警；Shibor 失败才非零
        with patch("update_cn_liquidity.update_shibor"), \
                patch("update_cn_liquidity.update_social_financing",
                      side_effect=RuntimeError("gov down")), \
                patch("market_data_io.resolve_data_root", return_value=self._root):
            rc = ucl.main(["--only", "social"])
        self.assertEqual(rc, 0)
        # 附带锁定：main 落 batch-liquidity 账本两行（open+data-close，missing 含社融）
        ledger = self._root / ".state" / "run-log.jsonl"
        self.assertTrue(ledger.exists())
        rows = [json.loads(line) for line in
                ledger.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual([r["type"] for r in rows], ["open", "data-close"])
        self.assertIn("batch-liquidity", rows[0]["run_id"])
        self.assertEqual(rows[1]["missing"],
                         [{"item": "social-financing", "reason": "gov down"}])

    def test_social_monthly_anchor_gets_day_suffix(self) -> None:
        # 社融月度行 date=YYYY-MM：账本锚须补 -01 才能过 run_archive 行锚定的
        # fromisoformat（max 评审 2026-11-09 I-1——不补则 data-close 整批炸+成孤儿）
        with patch("update_cn_liquidity.requests.post", return_value=MagicMock(
                json=lambda: [{"date": "2026-04", "tiosfs": 6245.0}])), \
                patch("market_data_io.resolve_data_root", return_value=self._root):
            rc = ucl.main(["--only", "social"])
        self.assertEqual(rc, 0)
        rows = [json.loads(line) for line in
                (self._root / ".state" / "run-log.jsonl").read_text(encoding="utf-8").splitlines()
                if line.strip()]
        self.assertEqual([r["type"] for r in rows], ["open", "data-close"])
        target = rows[1]["data_targets"][0]
        self.assertTrue(target["path"].endswith("custom/social-financing.jsonl"))
        self.assertEqual(target["anchor_date"], "2026-04-01")  # YYYY-MM → 月首日锚
        # M-3：实际写入的系列才记源（--only social → 只 mofcom）
        self.assertEqual(rows[1]["sources_used"], ["mofcom"])
        # 闭环：月度锚合法，verify 无孤儿/无未申报（行内 date 不可解析=保守计入）
        import batch_ledger
        report = batch_ledger._load_run_archive().verify_ledger(self._root)
        self.assertEqual(report["orphan_opens"] + report["undeclared"], [])

    def test_shibor_failure_fails_exit_code(self) -> None:
        with patch("update_cn_liquidity.update_shibor",
                   side_effect=RuntimeError("dc down")), \
                patch("update_cn_liquidity.update_social_financing"), \
                patch("market_data_io.resolve_data_root", return_value=self._root):
            rc = ucl.main(["--only", "shibor"])
        self.assertEqual(rc, 1)


class CbValuationTests(unittest.TestCase):
    """转债估值聚合（2026-12-16 接线，R20261216-02/Q-20261216-02②）：集思录 webapi
    免登录口径——过滤/聚合/拉取重试。"""

    def _bond(self, price, parity, prem, ytm) -> dict:
        return {"price": price, "convert_value": parity,
                "premium_rt": prem, "ytm_rt": ytm}

    def test_active_filter(self) -> None:
        bonds = [
            self._bond(118.0, 100.0, 18.0, -1.2),      # 正常 ✓
            self._bond(105.5, 95.0, 11.1, 0.8),        # 正常 ✓
            self._bond(None, 80.0, 30.0, 1.0),         # 无现价剔除
            self._bond(100.0, 100.0, "x", 1.0),        # 溢价率非数值剔除
            self._bond(100.0, 100.0, 999.0, 1.0),      # 溢价率带外剔除（登录墙占位值）
            self._bond(10.0, 50.0, 30.0, 5.0),         # 价格 <20 异常剔除
        ]
        quotes = ucl.active_cb_quotes(bonds)
        self.assertEqual(quotes, [(118.0, 100.0, 18.0, -1.2), (105.5, 95.0, 11.1, 0.8)])

    def test_compute_metrics_median_and_band(self) -> None:
        quotes = [(118.0, 100.0, 18.0, -1.0), (105.5, 95.0, 11.1, 0.5),
                  (130.0, 120.0, 8.3, -0.2),   # 平价 >110 → 不入 band
                  (112.0, 105.0, 6.6, 1.3)]    # band 内
        m = ucl.compute_cb_metrics(quotes, "2026-12-16", n_total=7)
        self.assertEqual(m["date"], "2026-12-16")
        self.assertEqual(m["n"], 4)
        self.assertEqual(m["price_median"], round((112.0 + 118.0) / 2, 4))  # 排序 [105.5,112,118,130] 偶数取中二均
        self.assertEqual(m["premium_median"], round((8.3 + 11.1) / 2, 4))   # [6.6,8.3,11.1,18.0]
        self.assertEqual(m["parity_median"], round((100.0 + 105.0) / 2, 4))
        self.assertEqual(m["ytm_median"], round((-0.2 + 0.5) / 2, 4))
        self.assertEqual(m["premium_band_median"], round(11.1, 4))          # band 三支中位

    def test_compute_metrics_insufficient_sample(self) -> None:
        with self.assertRaises(RuntimeError):
            ucl.compute_cb_metrics([], "2026-12-16", n_total=0)

    @patch("update_cn_liquidity._jsl_post",
           return_value={"code": 200, "data": [{"price": 118.0, "convert_value": 100.0,
                                                "premium_rt": 18.0, "ytm_rt": -1.2}]})
    def test_fetch_cb_bonds(self, mock_post) -> None:
        bonds = ucl.fetch_cb_bonds()
        self.assertEqual(len(bonds), 1)
        self.assertEqual(mock_post.call_count, 1)

    @patch("update_cn_liquidity._jsl_post",
           side_effect=RuntimeError("jisilu webapi code=401（登录墙/限流）"))
    def test_fetch_cb_bonds_failure_propagates(self, mock_post) -> None:
        with self.assertRaises(RuntimeError):
            ucl.fetch_cb_bonds()

    def test_load_jsl_cookie_missing(self) -> None:
        self.assertIsNone(ucl._load_jsl_cookie(Path(tempfile.mkdtemp())))

    def test_load_jsl_cookie_bom_tolerated(self) -> None:
        # r5 A-M6：带 BOM 首行（编辑器保存形态）此前静默 None 且与「未配置」不可区分
        d = Path(tempfile.mkdtemp())
        (d / "jisilu.env").write_bytes("\ufeffCB_JSL_COOKIE=abc123\n".encode("utf-8"))
        self.assertEqual(ucl._load_jsl_cookie(d), "abc123")

    @patch("update_cn_liquidity.time.sleep")
    @patch("update_cn_liquidity.subprocess.run")
    def test_jsl_post_non200_raises_after_retries(self, mock_run, _mock_sleep) -> None:
        # r5 A-M7：_jsl_post 内部失败路径此前零测试锁（两发 fetch 测试整体 mock 掉它）。
        # code!=200（登录墙/限流）→ 退避重试尽 → RuntimeError
        mock_run.return_value = type("P", (), {"returncode": 0, "stdout": '{"code": 401}',
                                               "stderr": ""})()
        with self.assertRaises(RuntimeError) as ctx:
            ucl._jsl_post("https://jisilu.invalid/webapi", None)
        self.assertEqual(mock_run.call_count, 3)
        self.assertIn("登录墙", str(ctx.exception))

    @patch("update_cn_liquidity.time.sleep")
    @patch("update_cn_liquidity.subprocess.run")
    def test_jsl_post_curl_fail_raises(self, mock_run, _mock_sleep) -> None:
        mock_run.return_value = type("P", (), {"returncode": 7, "stdout": "", "stderr": "conn"})()
        with self.assertRaises(RuntimeError):
            ucl._jsl_post("https://jisilu.invalid/webapi", None)

    @patch("update_cn_liquidity.time.sleep")
    @patch("update_cn_liquidity.subprocess.run")
    def test_jsl_post_cookie_header_attached(self, mock_run, _mock_sleep) -> None:
        # 锁「cookie 被带上」：生产疑云=已配置仍按游客口径（r5 X5），机制面首查此项
        mock_run.return_value = type("P", (), {"returncode": 0,
                                               "stdout": '{"code": 200, "data": []}',
                                               "stderr": ""})()
        ucl._jsl_post("https://jisilu.invalid/webapi", "k=v; k2=v2")
        cmd = mock_run.call_args[0][0]
        self.assertIn("Cookie: k=v; k2=v2", cmd)

    @patch("update_cn_liquidity._anchor_trade_date", return_value="2026-12-16")
    @patch("update_cn_liquidity.datetime")
    @patch("update_cn_liquidity.date")
    @patch("update_cn_liquidity.fetch_cb_bonds",
           return_value=[{"price": 118.0, "convert_value": 100.0,
                          "premium_rt": 18.0, "ytm_rt": -1.2}])
    def test_update_cb_valuation_free_tier_guard(self, _mock_fetch, mock_d, mock_dt,
                                                 _mock_anchor, tmp_path=None) -> None:
        # r5 C-1 修复双保险：生产侧单一时间源（now.date()）+ 此处补 mock date。
        # 此前只 mock datetime、闸门比较用真 date.today() → 只在 2026-12-16 当天能过
        # （12-17 起必红，Q-20261220-01 冻结周检四档全红本体）。
        from datetime import date as _d, datetime as _dt
        mock_dt.now.return_value = _dt(2026, 12, 16, 18, 30)  # 收盘后工作日=闸门放行
        mock_d.today.return_value = _d(2026, 12, 16)
        root = Path(tempfile.mkdtemp())
        with self.assertRaises(RuntimeError) as ctx:
            ucl.update_cb_valuation(root)
        self.assertIn("CB_JSL_COOKIE", str(ctx.exception))

    @patch("update_cn_liquidity._load_jsl_cookie", return_value="stale-cookie")
    @patch("update_cn_liquidity._anchor_trade_date", return_value="2026-12-16")
    @patch("update_cn_liquidity.datetime")
    @patch("update_cn_liquidity.fetch_cb_bonds",
           return_value=[{"price": 118.0, "convert_value": 100.0,
                          "premium_rt": 18.0, "ytm_rt": -1.2}])
    def test_update_cb_valuation_cookie_configured_but_guest(self, _mock_fetch, mock_dt,
                                                             _mock_anchor, _mock_ck,
                                                             tmp_path=None) -> None:
        # r5 A-M5：已配置未生效与未配置是两种排障路径，文案必须可区分（生产 12-16 起
        # cookie 已配仍 n=29/30，旧文案一律写「未配置」把排障带偏）
        from datetime import datetime as _dt
        mock_dt.now.return_value = _dt(2026, 12, 16, 18, 30)
        root = Path(tempfile.mkdtemp())
        with self.assertRaises(RuntimeError) as ctx:
            ucl.update_cb_valuation(root)
        msg = str(ctx.exception)
        self.assertIn("CB_JSL_COOKIE", msg)
        self.assertIn("仍按游客口径", msg)


if __name__ == "__main__":
    unittest.main()
