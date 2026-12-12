"""价值回归（visual-stock）运行结果核验：只读它的 data/out/run.json，判「退出码 0 但核心交付物空 / 旧」。

为什么需要它（2026-12-10 max 评审 r3 C1，Q-20261210-06）：18:10 收盘档第 7 环节只看 ./avr.sh daily 的
退出码——而外部工具的 run_daily 对「行情层整层取不到」照样 exit 0、日志写「完成」。首案=装机的 akshare
1.20.76 把两个日线接口改名（stock_zh_a_daily / stock_hk_daily），工具仍调旧名：入围 27 只的行情 / 回放 /
计划层全空，退出成功、简报报「已更新」。本脚本把「成功」从退出码改成对交付物本身的机械核验。

告警（warnings，exit 1）——「已更新」不成立的形态，不看上游报错原文，换一种致因照样判得出：
  not_refreshed       run.json 的 generated_at 不是今天：工具退出 0 却没重写结果（旧文件冒充新结果）
  replay_all_empty    通过行（status=passed）的 replay 全为 null：行情 / 回放层整层空（C1 的形态）
  market_data_missing 某个市场整层没数据（2026-12-11 补；明细见输出里的 market_missing）
记数（notes，exit 0）——不算失败，但底数要摆进简报：
  replay_part_empty   部分通过行 replay 为 null（个股取数失败属正常波动）
  no_finalists        全股票池跑完 0 只通过（可能正常落选；漏斗一行给简报看塌在哪一步）
  fetch_missing:<市场>/<步>=<只数>  零星几只取不到数据（没到成片的门槛）

market_data_missing 怎么判——三处各判各的，明细都在 market_missing 里按「市场 × 步」排着：
  ① 被挡下的行（步 = 漏斗里的步名）：status=missing 不只代表取不到数据——估值步对上市不满 5 年的股票也记
     missing（摘要「历史只有 X 年，不足 5 年」，属正常）。所以看被挡下那一步的摘要里有没有工具的取数失败标记
     （四条规则在取不到时写的固定前缀「取不到估值数据 / 取不到年报 / 取不到行业」，avr/rules/*.py）：
     · 带「取不到」的 ≥5 只，或 ≥2 只且等于该市场在这一步的全部进入数 → 告警；
     · 不带标记但该市场在这一步的进入数全部 missing 且 ≥5 只 → 也告警（兜底：上游换了措辞时整层扫空仍判得出；
       不带标记的零星 / 成片缺失——新股、个别字段缺——不告警）。
     标记是按工具现行措辞认的：上游改了措辞、又只是部分失败时，①会漏判，由简报里的漏斗行（缺 N）兜。
     看不住的另两面（r4 B-M5②③ 注记，是边界不是缺陷）：上游配置把挡下行改为放行（on_missing 类开关漂移，
     missing/error 行根本不出现）时，①②③三层检测面同时失明，只能靠漏斗行（缺 N）与 no_finalists 间接兜；
     成片无标记 missing 由 ① 的兜底腿按设计告警，零星无标记缺失（新股、个别字段缺）不告警。
  ② 回放层（步 = replay）：某个市场的入围股（≥2 只）回放全为 null（C1 的单市场形态：比如只有港股日线接口坏了）。
     run.json 不记回放为什么空，所以这格的 fetch 记 0、只看 missing 是否等于 entered。全部入围行都空的形态已由
     replay_all_empty 报，不重复；只有 1 只入围的市场分不出个股波动，只落 replay_part_empty。
  ③ 股票池层（步 = universe，entered = 0）：全股票池跑法下，预期会出现的市场（EXPECTED_MARKETS）一只都没有。
     某个指数的成分股表没取到时，工具只记一行日志、照常跑完（avr/pipeline.py 的 build_universe）——整个市场
     悄悄消失，退出码仍是 0。指定几只 / 典型公司的跑法不判；`./avr.sh run --limit N` 试跑的 scope 也是 universe，
     分不出来，排在后面的市场会被报——试跑别拿它判。换了股票池（增减指数）要同步 EXPECTED_MARKETS。

工具自己已有的兜底，本脚本不重复：全股票池在第一步一只数据都没取到 → run() 抛错 → exit 1（avr/pipeline.py）。
看不住的两处，由 18:10 档 prompt 兜：跟踪清单腿失败只出现在工具 stdout（「跟踪清单没写成」）；外部源已坏
但缓存未过期时读到的是旧价，要等缓存过期才显形。

用法：
    <python> tools/daily-watch/scripts/check_value_reversion_run.py [--today 2026-12-10] [--run-json <路径>]

stdout 一行 JSON（含 market_missing 明细：每个「市场 × 步」的 fetch / missing / entered 只数）。退出码：
0=无告警，1=有告警（warnings 非空），2=核验不了（run.json 缺失 / 不是 JSON / 结构不符）。
只读：不联网、不执行外部工具、不写任何文件。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
# 外部工具的输出位；hub-ui「信号」页读的是同一个文件（hub-ui/lib/value-reversion.ts）
DEFAULT_RUN_JSON = REPO_ROOT / "tools" / "value-reversion" / "data" / "out" / "run.json"
# 工具四条规则在取数失败分支写的固定前缀（「取不到估值数据」「取不到年报」「取不到行业」）
FETCH_FAIL_MARKER = "取不到"
# 某市场某一步因取数失败被挡到这么多只，就不是零星波动
MARKET_MISSING_MIN = 5
# 某市场的入围股全都没做出回放、且至少这么多只，才算这一层的行情整层取不到（1 只空属个股波动）
REPLAY_MARKET_MIN = 2
# 全股票池跑法下应当出现的市场（工具 config/settings.yaml 配的沪深300 + 港股通50）。换股票池时同步这里
EXPECTED_MARKETS = ("A", "HK")


def load_run(path: Path) -> dict:
    """读 run.json 并校验最小结构。读不了或结构不符一律抛 ValueError / OSError，由 main 转 exit 2。"""
    run = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(run, dict):
        raise ValueError("run.json 顶层不是对象")
    stocks = run.get("stocks")
    if not isinstance(stocks, list) or not all(isinstance(s, dict) for s in stocks):
        raise ValueError("run.json 的 stocks 不是行列表（上游输出结构变了？）")
    funnel = run.get("funnel")
    if funnel is not None and not isinstance(funnel, list):
        raise ValueError("run.json 的 funnel 不是列表（上游输出结构变了？）")
    return run


def funnel_text(run: dict) -> str:
    """漏斗一行：「估值够低 350→136（缺 20）> 行业适用 136→107 > …」，给简报看塌在哪一步。"""
    parts = []
    for step in run.get("funnel") or []:
        if not isinstance(step, dict) or "entered" not in step or "passed" not in step:
            continue
        part = f"{step.get('title') or step.get('step') or '?'} {step['entered']}→{step['passed']}"
        if step.get("missing"):
            part += f"（缺 {step['missing']}）"
        parts.append(part)
    return " > ".join(parts)


def _cell(market: str, step: str) -> dict:
    return {"market": market, "step": step, "fetch": 0, "missing": 0, "entered": 0}


def _entered_by_market(run: dict) -> dict[tuple[str, str], int]:
    """漏斗每步的 by_market：某市场在某一步的进入数。漏斗没记的「市场 × 步」不在表里，调用方按 0 处理。"""
    entered: dict[tuple[str, str], int] = {}
    for step in run.get("funnel") or []:
        if not isinstance(step, dict):
            continue
        for market, cell in (step.get("by_market") or {}).items():
            if isinstance(cell, dict):
                entered[(str(market), str(step.get("step")))] = cell["entered"] if isinstance(cell.get("entered"), int) else 0
    return entered


def blocked_missing(run: dict) -> list[dict]:
    """按「市场 × 停在哪步」汇总 status=missing 的行（格子顺序不定，check() 合并后统一排序）。

    每格：fetch=被挡下那一步的摘要带取数失败标记的只数；missing=该格 missing 总数；entered=该市场在这一步的
    进入数（取自漏斗 by_market，没有记 0）。统计 missing 与 error 行——error=规则本身崩溃，整市场成片 error
    原先不计数会静默漏报（r4 B-M5①：并入 wiped-out 判数）；failed 行是规则判了「没过」，不算。
    """
    entered = _entered_by_market(run)
    cells: dict[tuple[str, str], dict] = {}
    for s in run["stocks"]:
        if s.get("status") not in ("missing", "error") or not s.get("stopped_at"):
            continue
        step = str(s["stopped_at"])
        key = (str(s.get("market") or "?"), step)
        cell = cells.setdefault(key, _cell(key[0], step))
        cell["entered"] = entered.get(key, 0)
        cell["missing"] += 1
        result = (s.get("steps") or {}).get(step) if isinstance(s.get("steps"), dict) else None
        if FETCH_FAIL_MARKER in str((result or {}).get("summary") or ""):
            cell["fetch"] += 1
    return list(cells.values())


def replay_missing(run: dict, passed: list[dict]) -> list[dict]:
    """某个市场的入围股回放全为 null（至少 REPLAY_MARKET_MIN 只），按市场名排序。

    全部入围行都空的形态由 replay_all_empty 报，这里不列。run.json 不记回放为什么空，所以这格的 fetch 记 0
    （不断言是取数失败），只看 missing 是否等于 entered。
    """
    if not passed or all(s.get("replay") is None for s in passed):
        return []
    cells: dict[str, dict] = {}
    for s in passed:
        market = str(s.get("market") or "?")
        cell = cells.setdefault(market, _cell(market, "replay"))
        cell["entered"] += 1
        cell["missing"] += s.get("replay") is None
    return sorted((c for c in cells.values() if c["missing"] >= REPLAY_MARKET_MIN and c["missing"] == c["entered"]),
                  key=lambda c: c["market"])


def absent_markets(run: dict) -> list[dict]:
    """全股票池跑法下，预期会出现的市场在结果里一只都没有（多半是那个指数的成分股表没取到，工具照常跑完）。"""
    if run.get("scope") != "universe":
        return []
    seen = {str(s.get("market") or "?") for s in run["stocks"]}
    return [_cell(market, "universe") for market in EXPECTED_MARKETS if market not in seen]


def check(run: dict, today: str) -> dict:
    """对一份 run.json 出判定。passed 只认 status=passed 的行——failed / missing / error 行本就不带 replay。"""
    passed = [s for s in run["stocks"] if s.get("status") == "passed"]
    replay_empty = sum(1 for s in passed if s.get("replay") is None)
    warnings: list[str] = []
    notes: list[str] = []
    generated_at = str(run.get("generated_at") or "")
    if generated_at[:10] != today:  # generated_at 形如「2026-12-10 18:25」，只比日期
        warnings.append("not_refreshed")
    if passed and replay_empty == len(passed):
        warnings.append("replay_all_empty")
    elif replay_empty:
        notes.append("replay_part_empty")
    universe = run.get("universe_size")
    # 只对全股票池跑记「0 只通过」——指定几只的跑法（scope=symbols）落空不稀奇
    if run.get("scope") == "universe" and isinstance(universe, int) and universe > 0 and not passed:
        notes.append("no_finalists")
    gone = blocked_missing(run)
    for cell in gone:
        fetch, miss, entered = cell["fetch"], cell["missing"], cell["entered"]
        wiped_out = miss >= MARKET_MISSING_MIN and miss == entered  # 不看标记：整个市场在这一步全军覆没
        if fetch >= MARKET_MISSING_MIN or (fetch >= 2 and fetch == entered) or wiped_out:
            warnings.append("market_data_missing")
        elif fetch:
            notes.append(f"fetch_missing:{cell['market']}/{cell['step']}={fetch}")
    # 回放层、股票池层的「某市场整层没有」：列出来就是告警（只数门槛在各自的函数里判过了）
    layers = replay_missing(run, passed) + absent_markets(run)
    if layers:
        warnings.append("market_data_missing")
    gone = sorted(gone + layers, key=lambda c: (c["market"], c["step"]))
    return {"ok": not warnings, "warnings": sorted(set(warnings)), "notes": notes,
            "market_missing": gone,
            "generated_at": generated_at or None, "as_of": run.get("as_of"),
            "scope": run.get("scope"), "universe": universe, "passed": len(passed),
            "replay_empty": replay_empty, "funnel": funnel_text(run)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="价值回归（visual-stock）运行结果核验（只读 run.json）")
    ap.add_argument("--today", default=date.today().isoformat(), help="按哪一天判「今天」（缺省当天）")
    ap.add_argument("--run-json", default=str(DEFAULT_RUN_JSON), type=Path,
                    help="run.json 路径（缺省=工作区内价值回归工具的输出）")
    args = ap.parse_args(argv)
    # 只在 main 里改流编码：漏斗串带中文与箭头，非 UTF-8 控制台打印会炸（不在模块级改——import 侧效）
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        run = load_run(args.run_json)
    except (OSError, ValueError) as exc:  # json.JSONDecodeError 是 ValueError 的子类
        print(json.dumps({"ok": False, "warnings": [], "notes": [], "error": f"{type(exc).__name__}: {exc}"},
                         ensure_ascii=False), flush=True)
        return 2
    try:
        result = check(run, args.today)
    except (TypeError, AttributeError, KeyError, IndexError) as exc:
        # 嵌套结构类型异常（by_market/steps 形态漂移等，r4 A-M3）：与 load_run 同契约——一行 JSON + exit 2，不甩 traceback
        print(json.dumps({"ok": False, "warnings": [], "notes": [],
                          "error": f"structure: {type(exc).__name__}: {exc}"},
                         ensure_ascii=False), flush=True)
        return 2
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
