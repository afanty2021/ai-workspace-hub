"""check_value_reversion_run 的测试锁（2026-12-10 max 评审 r3 C1 对策面，Q-20261210-06）。

钉死五件事：①C1 首案形态（通过行 replay 全 null 而工具照样 exit 0）必须判告警；②健康 / 部分空 / 未刷新 /
0 只通过各归各位（部分空与 0 只通过只记数；指定几只的跑法不记 0 只通过）；③退出码三值与 stdout 单行 JSON 契约
（核验不了=2，不甩 traceback）；④缺省读的就是 hub-ui「信号」页读的那个 run.json；⑤「某个市场整层没数据」
（market_data_missing，2026-12-11 补）的三处——被某一步成片挡下、入围股回放全空、在股票池里整层缺席。估值步的
「历史不足 5 年」也是 missing（新股）但不是取数失败，不得误报。
最后一发拿真实文件对拍夹具的结构（工作区内没有外部工具时跳过）。
"""
from __future__ import annotations

import contextlib
import io
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from _test_paths import REPO_ROOT  # noqa: F401

import check_value_reversion_run as cvr  # noqa: E402

TODAY = "2026-12-10"
# 工具四条规则在取数失败分支写的固定前缀（avr/rules/valuation.py、sector.py、cashflow.py、quality.py）+ 取数报错原文
FETCH = "取不到年报：financials(00700.HK) 取不到：akshare: KeyError: 'REPORT_DATE'"
# 工具对历史太短的股票给的说明（avr/analytics.py metric_view）——status 同样记 missing
SHORT = "PB：历史只有 1.2 年，不足 5 年；周期股，只看 PB"


def _run(passed: int = 27, empty: int = 27, *, universe: int = 350, generated_at: str = "2026-12-10 18:25",
         scope: str = "universe") -> dict:
    """按装机工具 12-10 18:25 那份 run.json 的实测结构缩写：漏斗 + passed / failed / missing / error 四态行。

    empty = 通过行里 replay 为 null 的行数（C1 形态=全空）。通过行都是 A 股；其余行按真实股票池的次序前 300 只
    A 股、后面港股（每 10 只里 1 只 missing、1 只 error），都停在估值步。
    """
    stocks = []
    for i in range(passed):
        stocks.append({"symbol": f"P{i:05d}.SZ", "market": "A", "status": "passed", "stopped_at": None,
                       "replay": None if i < empty else {"trades": 3, "open_position": False}, "holding": False})
    for i in range(universe - passed):
        status = "missing" if i % 10 == 0 else ("error" if i % 10 == 1 else "failed")
        stocks.append({"symbol": f"F{i:05d}.SZ", "market": "A" if i < 300 else "HK", "status": status,
                       "stopped_at": "valuation"})
    return {"mode": "live", "generated_at": generated_at, "as_of": generated_at[:10], "universe_size": universe,
            "scope": scope,
            "funnel": [{"step": "valuation", "title": "估值够低", "entered": universe, "passed": passed + 109,
                        "failed": universe - passed - 129, "missing": 20},
                       {"step": "quality", "title": "赚钱能力稳定", "entered": passed + 9, "passed": passed,
                        "failed": 9, "missing": 0}],
            "finalists": [s["symbol"] for s in stocks if s["status"] == "passed"], "stocks": stocks}


def _mk(*, entered: int, missing: int, summary: str, status: str = "missing", step: str = "cashflow",
        market: str = "HK", finalists: int = 1) -> dict:
    """某市场在某一步进入 entered 只，其中 missing 只以 status 被挡下（那一步的摘要 = summary），其余未过。

    另一个市场照常入围 finalists 只（都带回了回放）——一个市场塌了不算全池 0 只通过，那是另一条记数
    （no_finalists）。行结构照 12-10 实测的 run.json：market / status / stopped_at / steps{步: {passed, summary, metrics}}；
    漏斗每步带 by_market{市场: {entered, passed}}。
    """
    other = "A" if market == "HK" else "HK"
    blocked = missing if status == "missing" else 0
    stocks = []
    for i in range(entered):
        if i < missing:
            verdict = None if status == "missing" else False
            stocks.append({"symbol": f"{i:05d}.{market}", "market": market, "status": status, "stopped_at": step,
                           "steps": {step: {"passed": verdict, "summary": summary, "metrics": {}}}})
        else:
            stocks.append({"symbol": f"{90000 + i}.{market}", "market": market, "status": "failed", "stopped_at": step,
                           "steps": {step: {"passed": False, "summary": "没过：净负债 ÷ 经营现金流 7.99 倍（要求 ≤ 3.0）",
                                            "metrics": {"checks": []}}}})
    for i in range(finalists):
        stocks.append({"symbol": f"P{i:05d}.{other}", "market": other, "status": "passed", "stopped_at": None,
                       "replay": {"trades": 3, "open_position": False}, "holding": False})
    return {"mode": "live", "generated_at": "2026-12-10 18:25", "as_of": "2026-12-10",
            "universe_size": entered + finalists, "scope": "universe",
            "funnel": [{"step": step, "title": "x", "entered": entered + finalists, "passed": finalists,
                        "failed": entered - blocked, "missing": blocked,
                        "by_market": {market: {"entered": entered, "passed": 0},
                                      other: {"entered": finalists, "passed": finalists}}}],
            "finalists": [s["symbol"] for s in stocks if s["status"] == "passed"], "stocks": stocks}


def _replay(*, hk: int = 3, hk_empty: int = 3, a: int = 24, a_empty: int = 0) -> dict:
    """两个市场的入围行：港股 hk 只（其中 hk_empty 只没做出回放）、A 股 a 只（a_empty 只没做出回放）。"""
    stocks = []
    for market, n, empty in (("A", a, a_empty), ("HK", hk, hk_empty)):
        for i in range(n):
            stocks.append({"symbol": f"P{i:05d}.{market}", "market": market, "status": "passed", "stopped_at": None,
                           "replay": None if i < empty else {"trades": 3, "open_position": False}, "holding": False})
    return {"mode": "live", "generated_at": "2026-12-10 18:25", "as_of": "2026-12-10", "universe_size": 350,
            "scope": "universe", "funnel": [], "finalists": [s["symbol"] for s in stocks], "stocks": stocks}


class CheckTest(unittest.TestCase):
    def test_c1_shape_all_passed_replay_null_warns(self):
        result = cvr.check(_run(), TODAY)
        self.assertEqual(result["warnings"], ["replay_all_empty"])   # 整层空只报这一条，不按市场再报一遍
        self.assertFalse(result["ok"])
        self.assertEqual((result["passed"], result["replay_empty"], result["universe"]), (27, 27, 350))
        self.assertEqual(result["notes"], [])
        self.assertNotIn("replay", {c["step"] for c in result["market_missing"]})   # 没有按市场再列出回放层的格子

    def test_healthy_is_ok(self):
        result = cvr.check(_run(empty=0), TODAY)
        self.assertEqual(result["warnings"], [])
        self.assertTrue(result["ok"])
        self.assertEqual(result["replay_empty"], 0)

    def test_part_empty_is_a_note_not_a_warning(self):
        result = cvr.check(_run(passed=3, empty=1), TODAY)
        self.assertEqual(result["warnings"], [])
        self.assertEqual(result["notes"], ["replay_part_empty"])
        self.assertTrue(result["ok"])
        self.assertEqual((result["passed"], result["replay_empty"]), (3, 1))

    def test_not_refreshed_when_generated_at_is_not_today(self):
        result = cvr.check(_run(empty=0, generated_at="2026-12-09 18:25"), TODAY)
        self.assertEqual(result["warnings"], ["not_refreshed"])

    def test_missing_generated_at_counts_as_not_refreshed(self):
        run = _run(empty=0)
        del run["generated_at"]
        result = cvr.check(run, TODAY)
        self.assertEqual(result["warnings"], ["not_refreshed"])
        self.assertIsNone(result["generated_at"])

    def test_no_finalists_is_a_note_only_on_universe_scope(self):
        result = cvr.check(_run(passed=0), TODAY)   # 通过行为空时不判 replay_all_empty
        self.assertEqual((result["warnings"], result["notes"]), ([], ["no_finalists"]))
        self.assertEqual(result["replay_empty"], 0)
        self.assertEqual(cvr.check(_run(passed=0, universe=2, scope="symbols"), TODAY)["notes"], [])

    def test_only_passed_rows_count(self):
        # failed / missing / error 行不带 replay 键——不能被数成「回放空」
        run = _run(empty=0)
        self.assertTrue(all("replay" not in s for s in run["stocks"] if s["status"] != "passed"))
        self.assertEqual(cvr.check(run, TODAY)["replay_empty"], 0)

    def test_funnel_text_shows_where_it_narrows(self):
        self.assertEqual(cvr.check(_run(), TODAY)["funnel"], "估值够低 350→136（缺 20） > 赚钱能力稳定 36→27")
        self.assertEqual(cvr.funnel_text({"funnel": [{"step": "x", "entered": 5, "passed": 5, "missing": 0}]}), "x 5→5")
        self.assertEqual(cvr.funnel_text({}), "")


class MarketMissingTest(unittest.TestCase):
    """某个市场整层没数据（2026-12-11 补）：akshare 再改一次接口时，一个市场会在某一步成片记 missing。

    三处各有一组：① 被某一步成片挡下、② 入围股回放全空、③ 在股票池里整层缺席。
    """

    def test_fetch_failure_wiping_a_market_layer_warns(self):
        result = cvr.check(_mk(entered=14, missing=14, summary=FETCH), TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])
        self.assertFalse(result["ok"])
        self.assertEqual(result["market_missing"],
                         [{"market": "HK", "step": "cashflow", "fetch": 14, "missing": 14, "entered": 14}])

    def test_short_history_missing_is_not_a_data_failure(self):
        # 12-10 实测：A 股 18 只、港股 2 只新股在估值步记 missing（历史不足 5 年）——不是取数失败，不得告警也不记数
        result = cvr.check(_mk(entered=300, missing=18, summary=SHORT, market="A", step="valuation"), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], []))
        self.assertEqual(result["market_missing"][0]["fetch"], 0)

    def test_scattered_fetch_failure_is_only_a_note(self):
        result = cvr.check(_mk(entered=50, missing=2, summary=FETCH, step="valuation"), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], ["fetch_missing:HK/valuation=2"]))
        self.assertTrue(result["ok"])

    def test_four_below_floor_is_a_note_and_five_warns(self):
        self.assertEqual(cvr.check(_mk(entered=50, missing=4, summary=FETCH, step="valuation"), TODAY)["notes"],
                         ["fetch_missing:HK/valuation=4"])
        self.assertIn("market_data_missing", cvr.check(_mk(entered=50, missing=5, summary=FETCH, step="valuation"),
                                                       TODAY)["warnings"])

    def test_one_fetch_failure_is_a_note_even_if_it_is_the_whole_market(self):
        # 「等于全部进入数」从 2 只起算：只有 1 只走到某一步的市场，它取不到也分不出个股波动
        result = cvr.check(_mk(entered=1, missing=1, summary=FETCH), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], ["fetch_missing:HK/cashflow=1"]))

    def test_failed_rows_never_count_even_with_the_marker(self):
        # 只有 missing 行进统计：规则判「没过」的行哪怕摘要里带「取不到」也不算数据缺失
        result = cvr.check(_mk(entered=14, missing=14, summary="没过：取不到", status="failed"), TODAY)
        self.assertEqual((result["warnings"], result["notes"], result["market_missing"]), ([], [], []))

    def test_all_three_rule_prefixes_count_as_fetch_failure(self):
        # 四条规则在取不到时各写各的前缀（avr/rules/valuation.py、sector.py、cashflow.py、quality.py）
        for summary in ("PB：取不到估值数据：valuation(00700.HK, pb) 取不到：akshare: RemoteDisconnected",
                        "取不到行业：profile(00700.HK) 取不到：akshare: KeyError: 'x'",
                        FETCH):
            with self.subTest(summary=summary):
                result = cvr.check(_mk(entered=50, missing=5, summary=summary), TODAY)
                self.assertEqual(result["warnings"], ["market_data_missing"])

    def test_marker_on_a_passed_row_does_not_count(self):
        # sector 规则取不到行业名、但按财报格式判了通过（avr/rules/sector.py）——摘要带「取不到」，行却是 passed
        run = _replay(hk_empty=0)
        for s in run["stocks"]:
            if s["market"] == "HK":
                s["steps"] = {"sector": {"passed": True, "summary": "取不到行业名称，按财报格式判断是普通公司",
                                         "metrics": {}}}
        result = cvr.check(run, TODAY)
        self.assertEqual((result["warnings"], result["notes"], result["market_missing"]), ([], [], []))

    def test_all_entrants_missing_without_marker_still_warns(self):
        # 兜底：上游若改了「取不到」的措辞，一个市场在某一步全军覆没仍要判得出
        result = cvr.check(_mk(entered=50, missing=50, summary="估值数据拿不到（上游换了说法）", step="valuation"), TODAY)
        self.assertIn("market_data_missing", result["warnings"])
        self.assertEqual(result["market_missing"][0]["fetch"], 0)

    def test_small_all_missing_without_marker_stays_silent(self):
        # 兜底也从 5 只起算：两三只新股在某一步全是 missing，不等于整层扫空
        result = cvr.check(_mk(entered=3, missing=3, summary=SHORT, step="valuation"), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], []))

    def test_partial_missing_without_marker_stays_silent(self):
        # 兜底只管全军覆没：不带标记的零星 / 成片缺失（新股、个别字段缺——12-10 实测港股现金流步那 2 只）不告警
        result = cvr.check(_mk(entered=50, missing=20, summary="资本开支数据缺失，算不出自由现金流"), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], []))

    def test_two_is_enough_when_the_whole_market_is_gone(self):
        result = cvr.check(_mk(entered=2, missing=2, summary=FETCH, step="quality"), TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])

    def test_relative_rule_needs_the_funnel_counts(self):
        # 漏斗没记 by_market 时进入数未知（记 0）：相对规则不生效，只剩绝对门槛
        run = _mk(entered=2, missing=2, summary=FETCH)
        del run["funnel"][0]["by_market"]
        result = cvr.check(run, TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], ["fetch_missing:HK/cashflow=2"]))
        self.assertEqual(result["market_missing"][0]["entered"], 0)

    def test_funnel_without_by_market_still_counts_by_absolute_floor(self):
        run = _mk(entered=14, missing=14, summary=FETCH)
        del run["funnel"][0]["by_market"]
        result = cvr.check(run, TODAY)
        self.assertIn("market_data_missing", result["warnings"])
        self.assertEqual(result["market_missing"][0]["entered"], 0)

    def test_no_blocked_rows_gives_empty_detail(self):
        run = _run(empty=0)
        # missing 与 error（r4 B-M5① 起同属被挡下计数面）都清掉才算「没有被挡下的行」
        run["stocks"] = [s for s in run["stocks"] if s["status"] not in ("missing", "error")]
        self.assertEqual(cvr.check(run, TODAY)["market_missing"], [])

    def test_baseline_run_stays_silent(self):
        # 12-10 实测的健康形态：估值步一批新股记 missing（摘要不带「取不到」）——不告警不记数，明细照列
        result = cvr.check(_run(empty=0), TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], []))
        self.assertEqual([(c["market"], c["step"], c["fetch"]) for c in result["market_missing"]],
                         [("A", "valuation", 0), ("HK", "valuation", 0)])

    def test_rows_are_grouped_per_market_and_step(self):
        run = _mk(entered=14, missing=9, summary=FETCH)
        run["stocks"] += [dict(s, symbol=s["symbol"].replace(".HK", ".SZ"), market="A") for s in run["stocks"][:5]]
        result = cvr.check(run, TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])   # 两个市场都塌了也只报一次
        self.assertEqual([(c["market"], c["step"], c["fetch"], c["missing"]) for c in result["market_missing"]],
                         [("A", "cashflow", 5, 5), ("HK", "cashflow", 9, 9)])

    # —— ② 回放层：某个市场的入围股回放全空 ——

    def test_one_markets_finalists_all_without_replay_warns(self):
        # C1 的单市场形态：比如只有港股日线接口坏了，A 股照常——只报「部分空」就成了 note，到不了简报
        for hk in (2, 3):
            with self.subTest(hk=hk):
                result = cvr.check(_replay(hk=hk, hk_empty=hk), TODAY)
                self.assertEqual((result["warnings"], result["notes"]), (["market_data_missing"], ["replay_part_empty"]))
                self.assertEqual(result["market_missing"],
                                 [{"market": "HK", "step": "replay", "fetch": 0, "missing": hk, "entered": hk}])

    def test_global_replay_wipe_is_reported_once_by_replay_all_empty(self):
        result = cvr.check(_replay(a_empty=24), TODAY)
        self.assertEqual(result["warnings"], ["replay_all_empty"])
        self.assertEqual(result["market_missing"], [])

    def test_single_finalist_without_replay_or_a_survivor_is_only_a_note(self):
        # 只有 1 只入围的市场分不出个股波动；市场里还有做出了回放的也不算整层
        for kwargs in ({"hk": 1, "hk_empty": 1}, {"hk": 3, "hk_empty": 2}):
            with self.subTest(kwargs):
                result = cvr.check(_replay(**kwargs), TODAY)
                self.assertEqual((result["warnings"], result["notes"], result["market_missing"]),
                                 ([], ["replay_part_empty"], []))

    # —— ③ 股票池层：某个市场一只都没出现 ——

    def test_a_market_absent_from_the_universe_warns(self):
        # 某个指数的成分股表没取到：工具只记一行日志照常跑完，港股 50 只整层消失、退出码仍是 0
        run = _run(empty=0)
        run["stocks"] = [s for s in run["stocks"] if s["market"] != "HK"]
        result = cvr.check(run, TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])
        self.assertEqual([(c["market"], c["step"]) for c in result["market_missing"]],
                         [("A", "valuation"), ("HK", "universe")])   # 与被挡下的格子合成一份明细
        self.assertEqual(result["market_missing"][-1],
                         {"market": "HK", "step": "universe", "fetch": 0, "missing": 0, "entered": 0})

    def test_absent_market_is_not_judged_outside_universe_scope(self):
        # 指定几只 / 典型公司案例的跑法只跑提到的市场，缺的不算
        for scope in ("symbols", "sample"):
            with self.subTest(scope=scope):
                result = cvr.check(_run(passed=0, universe=2, scope=scope), TODAY)   # 只有两只 A 股
                self.assertEqual(result["warnings"], [])
                self.assertEqual([c["step"] for c in result["market_missing"]], ["valuation"])

    def test_detail_merges_the_three_layers_sorted_by_market(self):
        # 港股在现金流步被挡下 + A 股入围股回放全空（港股另有 3 只入围、带回放）：两处的格子合成一份明细，按市场
        # 重排（不是各排各的再首尾相接）
        blocked = _mk(entered=14, missing=14, summary=FETCH, finalists=0)
        run = _replay(a=2, a_empty=2, hk=3, hk_empty=0)
        run["stocks"] += blocked["stocks"]
        run["funnel"] = blocked["funnel"]
        result = cvr.check(run, TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])
        self.assertEqual([(c["market"], c["step"]) for c in result["market_missing"]],
                         [("A", "replay"), ("HK", "cashflow")])

    # —— r4 A-M9：EXPECTED_MARKETS 与三处类型容错的锁（CV-18/31/32/33 变异面）——

    def test_expected_markets_covers_both_a_and_hk(self):
        # EXPECTED_MARKETS 若把 A 股去掉，A 股整层缺席将静默——行为锁：纯 HK 股票池必须报 A/universe 缺席
        run = _run(empty=0)
        run["stocks"] = [s for s in run["stocks"] if s["market"] != "A"]
        run["funnel"] = []
        result = cvr.check(run, TODAY)
        self.assertIn("market_data_missing", result["warnings"])
        self.assertIn({"market": "A", "step": "universe", "fetch": 0, "missing": 0, "entered": 0},
                      result["market_missing"])

    def test_funnel_non_dict_elements_are_skipped(self):
        run = _mk(entered=14, missing=14, summary=FETCH)
        run["funnel"] = [5, "x", run["funnel"][0]]
        result = cvr.check(run, TODAY)
        self.assertEqual(result["warnings"], ["market_data_missing"])
        self.assertEqual(result["market_missing"][0]["entered"], 14)

    def test_by_market_cell_shape_drift_counts_as_zero(self):
        for cell in ("x", {"entered": "14"}, 5):
            run = _mk(entered=14, missing=14, summary=FETCH)
            run["funnel"][0]["by_market"] = {"HK": cell, "A": {"entered": 1, "passed": 1}}
            with self.subTest(cell=cell):
                result = cvr.check(run, TODAY)
                self.assertEqual(result["warnings"], ["market_data_missing"])   # 绝对门槛兜住
                self.assertEqual(result["market_missing"][0]["entered"], 0)

    # —— r4 B-M5①：整市场成片 status=error 不再静默 ——

    def test_whole_market_error_rows_warn(self):
        # 规则本身崩溃（status=error）成片=结构性失败：与 missing 同门槛，并入 wiped-out 判数
        run = _mk(entered=10, missing=10, summary="KeyError: 'REPORT_DATE'", status="error")
        result = cvr.check(run, TODAY)
        self.assertIn("market_data_missing", result["warnings"])
        self.assertEqual(result["market_missing"][0]["missing"], 10)

    def test_scattered_error_rows_stay_silent(self):
        # 零星 error（个别股票规则崩）不告警——与 missing 同阈值语义
        run = _mk(entered=14, missing=2, summary="KeyError: 'x'", status="error")
        result = cvr.check(run, TODAY)
        self.assertEqual((result["warnings"], result["notes"]), ([], []))


class LoadAndCliTest(unittest.TestCase):
    def _write(self, tmp: str, text: str) -> Path:
        path = Path(tmp) / "run.json"
        path.write_text(text, encoding="utf-8")
        return path

    def _main(self, *argv: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = cvr.main(list(argv))
        return rc, out.getvalue(), err.getvalue()

    def test_load_run_rejects_bad_shapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text in ("[1, 2]", "[]", '{"stocks": {"a": 1}}', '{"stocks": [1]}', "{torn"):
                with self.subTest(text=text), self.assertRaises(ValueError):  # JSONDecodeError 是 ValueError 的子类
                    cvr.load_run(self._write(tmp, text))
            with self.assertRaises(OSError):
                cvr.load_run(Path(tmp) / "absent.json")
            self.assertEqual(cvr.load_run(self._write(tmp, '{"stocks": []}')), {"stocks": []})

    def test_cli_exit_codes_and_single_line_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            for payload, want_rc, want_warnings in (
                    (_run(empty=0), 0, []),
                    (_run(), 1, ["replay_all_empty"]),
                    (_run(empty=0, generated_at="2026-12-09 18:25"), 1, ["not_refreshed"])):
                path = Path(tmp) / "run.json"
                path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
                rc, out, err = self._main("--run-json", str(path), "--today", TODAY)
                self.assertEqual((rc, err), (want_rc, ""))
                self.assertEqual(out.count("\n"), 1)
                result = json.loads(out)
                self.assertEqual(result["warnings"], want_warnings)
                self.assertIn("funnel", result)
                self.assertIsInstance(result["market_missing"], list)

    def test_cli_market_data_missing_exits_1(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.json"
            path.write_text(json.dumps(_mk(entered=14, missing=14, summary=FETCH), ensure_ascii=False), encoding="utf-8")
            rc, out, err = self._main("--run-json", str(path), "--today", TODAY)
            self.assertEqual((rc, err), (1, ""))
            result = json.loads(out)
            self.assertEqual(result["warnings"], ["market_data_missing"])
            self.assertEqual(result["market_missing"][0]["market"], "HK")

    def test_cli_cannot_check_is_exit_2_with_readable_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            for text in ("{torn", "[]", '{"stocks": 3}'):
                rc, out, err = self._main("--run-json", str(self._write(tmp, text)), "--today", TODAY)
                self.assertEqual((rc, err), (2, ""))
                result = json.loads(out)
                self.assertEqual((result["ok"], result["warnings"]), (False, []))
                self.assertIn("error", result)
            rc, out, _ = self._main("--run-json", str(Path(tmp) / "absent.json"), "--today", TODAY)
            self.assertEqual(rc, 2)
            self.assertIn("FileNotFoundError", json.loads(out)["error"])

    def test_cli_substructure_drift_is_exit2_with_json_not_traceback(self):
        # r4 A-M3：可读但嵌套结构异常（funnel 非 list / by_market 形态漂移 / steps 值非结构）同走 exit 2 一行 JSON
        with tempfile.TemporaryDirectory() as tmp:
            cases = []
            run = _run(empty=0)
            run["funnel"] = 5
            cases.append(("funnel=int", run))
            for bad in (["HK"], "HK", 5):
                run = _mk(entered=14, missing=14, summary=FETCH)
                run["funnel"][0]["by_market"] = bad
                cases.append((f"by_market={type(bad).__name__}", run))
            run = _mk(entered=6, missing=6, summary=FETCH)
            run["stocks"][0]["steps"] = {"cashflow": "x"}
            cases.append(("steps-value=str", run))
            for name, payload in cases:
                with self.subTest(case=name):
                    rc, out, err = self._main("--run-json", str(self._write(tmp, json.dumps(payload))), "--today", TODAY)
                    self.assertEqual((rc, err), (2, ""))
                    self.assertIn("error", json.loads(out))

    def test_load_run_rejects_non_list_funnel(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                cvr.load_run(self._write(tmp, '{"stocks": [], "funnel": 5}'))

    def test_today_defaults_to_wall_clock(self):
        # 不传 --today 时按当天判「今天」：generated_at 取 date.today() 不得判未刷新
        run = _run(empty=0, generated_at=f"{date.today().isoformat()} 18:25")
        with tempfile.TemporaryDirectory() as tmp:
            rc, out, _ = self._main("--run-json", str(self._write(tmp, json.dumps(run))))
            self.assertEqual((json.loads(out)["warnings"], rc), ([], 0))

    def test_default_path_is_the_file_hub_ui_reads(self):
        # prompt 写死「跑完执行本脚本」——缺省读的必须就是 hub-ui「信号」页读的 run.json（跨语言路径契约）
        self.assertEqual(cvr.DEFAULT_RUN_JSON,
                         REPO_ROOT / "tools" / "value-reversion" / "data" / "out" / "run.json")
        reader = (REPO_ROOT / "hub-ui" / "lib" / "value-reversion.ts").read_text(encoding="utf-8")
        self.assertIn("'tools', 'value-reversion'", reader)
        self.assertIn("'data', 'out', 'run.json'", reader)

    def test_real_run_json_matches_fixture_shape(self):
        # 真实文件对拍（工作区内没有外部工具=CI 时跳过）：判据依赖的键都得在，否则夹具与现场脱节
        if not cvr.DEFAULT_RUN_JSON.exists():
            self.skipTest("工作区内没有价值回归工具")
        run = cvr.load_run(cvr.DEFAULT_RUN_JSON)
        self.assertIn(run.get("scope"), ("universe", "symbols", "sample"))
        self.assertTrue({s.get("status") for s in run["stocks"]} <= {"passed", "failed", "missing", "error"})
        for step in run["funnel"]:
            self.assertTrue({"step", "title", "entered", "passed", "failed", "missing"} <= set(step))
        self.assertRegex(run["generated_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")
        result = cvr.check(run, run["generated_at"][:10])
        self.assertNotIn("not_refreshed", result["warnings"])
        self.assertEqual(result["passed"], len(run["finalists"]))
        # 「市场 × 步」明细：判据依赖的键都得在，且与 stocks 里的 missing 行对得上
        missing_rows = [s for s in run["stocks"] if s.get("status") == "missing"]
        blocked = [c for c in result["market_missing"] if c["step"] not in ("replay", "universe")]
        for cell in result["market_missing"]:
            self.assertEqual(set(cell), {"market", "step", "fetch", "missing", "entered"})
            self.assertLessEqual(cell["fetch"], cell["missing"])
        self.assertEqual(sum(c["missing"] for c in blocked), len(missing_rows))
        for s in missing_rows:  # 真实文件里每只 missing 的股票都得被归到某一格
            self.assertIn((s.get("market"), s.get("stopped_at")), {(c["market"], c["step"]) for c in blocked})
        # 工具换了股票池（多出 / 少了市场）时这里先红：EXPECTED_MARKETS 要跟着改
        self.assertTrue(all(s.get("market") for s in run["stocks"]), "真实文件里有行不带 market（上游输出结构变了？）")
        self.assertLessEqual({s.get("market") for s in run["stocks"]}, set(cvr.EXPECTED_MARKETS))


if __name__ == "__main__":
    unittest.main()
