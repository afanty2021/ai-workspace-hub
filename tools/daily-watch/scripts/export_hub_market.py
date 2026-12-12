"""看板「市场」页行情快照导出（hub-ui 市场页 ↔ 本 fork 行情数据的适配器，2026-12-09 评审 I-7 后续）。

hub-ui 的市场页只读 output/daily-watch/market-data.json（reader 原生 schema：rows / benchmarks /
chg_1D·5D·1M·3M / spark / ma20_dev / ma60_dev），UI 自身不抓行情、不起子进程。本脚本用本仓
自己的行情数据拼这份文件，hub-ui 代码零改动：

- 价格、名称、当日涨跌、来源、行情日 ← 最新日快照 data/market/daily/<日期>.json 的 payload.quotes
  （fetch_market_data.py 的输出，走本仓链路：mootdx → 东财/腾讯/新浪等降级源）
- 5D / 1M / 3M、距 MA20 / MA60、走势 ← 本地序列库 data/{market,index,sector}/series/*.jsonl（零网络）

口径：
- ND 涨跌 = 快照价 / 行情日（as_of）之前第 N 根 bar 的收盘 − 1；5D=5、1M=20、3M=60 根交易日
  （与日报 5d/20d 列、流动性仪表 5/20/60 同口径）。基准只取严格早于 as_of 的 bar——as_of 当日
  bar 已入库（收盘后导出）与尚未入库（盘中导出）同一公式。
- 1D 取来源自报的 changesPercentage：除权日的交易所昨收是除权参考价，比不复权序列自算准。
- 距 MA_N = 快照价 /（as_of 前最近 N−1 根收盘与快照价的均值）− 1。
- 走势 = as_of 前最近 29 根收盘 + 快照价（30 个点）。
- 序列不复权（series 原样）：窗内含除权除息日时多周期读数失真。相邻价比 ≥2.5 或 ≤1/2.5 判为
  量级断裂（×10 口径坑 / 单位错；写入端单位守卫是 10×，叠上真实涨跌后拦不住 9.85 这类），
  窗口内含断裂的读数置 null、来源列留痕——接缝断裂（快照价 vs 序列）与窗内断裂（序列自身）
  都留痕，宁缺勿假。
- 数据不足（入池晚、新序列）的窗口置 null，不估算。
- generated_at = rows 中最大的 as_of 日期：页面顶部「行情 <日期>」标签取它——写导出时刻会把
  盘前/周末导出标成当天，与实际价格日期不符。as_of 全缺时退而取快照的 fetched_at（这批价格的
  抓取时刻），两者都没有才写导出时刻；导出时刻另记 exported_at。
- 落点固定 output/daily-watch/market-data.json——hub-ui reader 只读这里，不跟旧工作区的
  日报目录（daily-watchlist-reports/）走；日报本身仍按 resolve_reports_dir 落旧目录。

安全：日快照 meta.degradations[].reason 历史上嵌过含密钥的整条 URL（2026-12-07 I-12：写入端
已脱敏、存量未清）。本导出只投影白名单字段，meta 一律不进 market-data.json。

用法：
    python tools/daily-watch/scripts/export_hub_market.py            # 写 output/daily-watch/market-data.json
    python tools/daily-watch/scripts/export_hub_market.py --stdout   # 只打印 JSON，不写文件
    python tools/daily-watch/scripts/export_hub_market.py --snapshot data/market/daily/2026-12-09.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Sequence

from market_data_io import (
    atomic_write_text,
    parse_trade_date,
    read_series_rows,
    sector_series_file,
)
from mootdx_source import log
from price_windows import series_path
from workspace_paths import REPORTS_DIR, find_workspace_root, resolve_market_data_dir

OUTPUT_NAME = "market-data.json"
HUB_MARKET_PATH = REPORTS_DIR / OUTPUT_NAME   # hub-ui reader（market-reader.ts）硬编码只读这一条
SNAPSHOT_DIR = Path("market") / "daily"  # 相对 data_root（= <workspace>/data，见 resolve_market_data_dir）
SNAPSHOT_NAME_RE = re.compile(r"\d{4}-\d{2}-\d{2}\.json")
SERIES_DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
WINDOWS = (("chg_5D", 5), ("chg_1M", 20), ("chg_3M", 60))
MA_WINDOWS = (("ma20_dev", 20), ("ma60_dev", 60))
SPARK_POINTS = 30
# 量级断裂判据：相邻价比 ≥2.5 或 ≤1/2.5。写入端单位守卫是 10×（market_data_io.UNIT_BREAK_RATIO），
# 这里收紧——×10 口径坑叠上当日真实涨跌后比值落到 10 以内（562800：快照 6.72 vs 序列 0.682
# = 9.85），10× 拦不住。2.5 不是从「20% 涨跌停 ≈ 1.25」推出来的：序列不复权，除权日的相邻比
# 可以远超涨跌停——全池复算合法相邻比最大 1.9895（512000.SH 除息步）、近 60 根窗内最大 1.25
# （688498.SH 跌停日）；旧注释写「1.58（688256.SH 05-07→05-08）/ 近窗约 1.20」，其中 1.58 那对
# 系近 250 根口径的最大而非全池最大（2026-12-12 max 评审 r4 A-M4 全池复算勘正）。2.5 取的是
# 「高于全池合法最大、低于 ×10 坑叠涨跌后的下界」之间的经验余量（余量 1.26 倍）。
SCALE_MISMATCH_RATIO = 2.5
SCALE_NOTE = "价位与序列量级不符，多周期留空"       # 接缝断裂：快照价 vs as_of 前最后一根收盘
SERIES_BREAK_NOTE = "序列内量级断裂，多周期留空"     # 窗内断裂：序列自身某相邻两根差一个量级
BENCHMARK_MARKET = "INDEX"  # 快照 market 字段=指数的票进页面顶部基准条（行内照旧保留）
CALIBER = {
    "windows": "5D=5、1M=20、3M=60 根交易日；ND = 快照价 / 行情日之前第 N 根收盘 − 1",
    "1D": "来源自报 changesPercentage",
    "ma": "距 MA_N = 快照价 /（行情日前 N−1 根收盘与快照价的均值）− 1",
    "spark_points": SPARK_POINTS,
    "adjust": "none（序列不复权；窗内含除权除息日时多周期读数失真；相邻价比 ≥2.5 判量级断裂置 null）",
}

# Windows 控制台可能默认 cp1252/GBK，统一 UTF-8 输出避免中文触发 UnicodeEncodeError
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def series_path_for(data_root: Path, ticker: str) -> Path:
    """行情票 → 序列文件（段位路由的查询侧投影，口径唯一定义处见 market_data_io）。

    .TDX 板块指数 → sector/series 裸码（权威批量写者；market/series 下的同名影子只有
    快照级二十来行）；裸 000/399 交易所指数 → index/series；其余 → market/series。
    """
    if ticker.endswith(".TDX"):
        return sector_series_file(data_root, ticker[:-len(".TDX")])
    return series_path(data_root, ticker)


def _finite(value: Any) -> float | None:
    """有限数值才可用：None/bool/字符串/NaN/inf 一律 None。"""
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def _positive(value: Any) -> float | None:
    """价格类字段：非正数是脏数据（真实价格不可能 ≤0）。"""
    number = _finite(value)
    return number if number is not None and number > 0 else None


def _text(value: Any) -> str | None:
    text = value.strip() if isinstance(value, str) else ""
    return text[:200] or None


def _pct(value: float | None) -> float | None:
    return None if value is None else round(value, 2)


def _scale_broken(points: Sequence[float]) -> bool:
    """相邻价比值 ≥SCALE_MISMATCH_RATIO 或 ≤1/SCALE_MISMATCH_RATIO：量级断裂（×10 口径坑 / 单位错）。

    写入端单位守卫用 10×（market_data_io.UNIT_BREAK_RATIO），这里收紧到 2.5×：
    ① ×10 坑叠上当日真实涨跌后比值会落到 10 以内（562800 首案：快照 6.72 vs 序列 0.682
       = 9.85），10× 拦不住；② 阈值的依据见 SCALE_MISMATCH_RATIO 处注释——不复权序列的
       合法相邻比全池实测最大 1.9895（除息步）、近 60 根窗内最大 1.25（跌停日），2.5 是其外
       的经验余量、不是从涨跌停上界推出的（r4 A-M4 勘正后的数字）。快照价与 as_of 前最后一根
       收盘的接缝也算相邻一对。
    """
    return any(
        left / right >= SCALE_MISMATCH_RATIO or right / left >= SCALE_MISMATCH_RATIO
        for left, right in zip(points, points[1:])
    )


BEIJING = timezone(timedelta(hours=8))


def _iso_date(value: str | None) -> str | None:
    """ISO 时刻串 → 北京日期（YYYY-MM-DD）；解析不了的非常规串退回截前 10 位（原行为）。

    r4 A-M10：generated_at 三级兜底此前格式不统一（日期 / UTC 微秒 ISO / 本地 ISO），且 UTC 串
    直接截前 10 位会把北京 0-8 点的导出标成前一天——三级统一归一到北京日期，reader 顶部标签
    「取前 10 位」契约不变。
    """
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return value
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return value[:10] or None
    if moment.tzinfo is None:
        moment = moment.astimezone()   # 朴素时刻按本机时区（与 exported 的生成口径一致）
    return moment.astimezone(BEIJING).date().isoformat()


def prior_closes(data_root: Path, ticker: str, as_of: str | None) -> list[float]:
    """as_of 之前（严格早于）的收盘序列，升序、同日取后写值。

    文件缺失或 as_of 未知 → []；单票读坏只告警不连坐（该票多周期列留空）。
    """
    if not as_of or not ticker:
        return []
    path = series_path_for(data_root, ticker)
    if not path.is_file():
        return []
    try:
        rows = read_series_rows(path)
    except (OSError, ValueError) as exc:
        log(f"Warning: {ticker} 序列读取失败，多周期读数留空：{exc}")
        return []
    by_date: dict[str, float] = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        day = str(row.get("date", ""))[:10]
        close = _positive(row.get("close"))
        if SERIES_DATE_RE.fullmatch(day) and close is not None and day < as_of:
            by_date[day] = close
    return [by_date[day] for day in sorted(by_date)]


def build_row(quote: dict[str, Any], prior: Sequence[float], as_of: str | None) -> dict[str, Any]:
    """一票：快照报价 + as_of 之前的收盘序列 → market-data.json 的一行（reader 原生字段）。"""
    ticker = _text(quote.get("ticker")) or "未知"
    row: dict[str, Any] = {
        "ticker": ticker,
        "name": _text(quote.get("name")) or ticker,
        "market": _text(quote.get("market")),
        "category": _text(quote.get("category")),
        "as_of": as_of,
        "source": _text(quote.get("source")),
    }
    price = _positive(quote.get("price"))
    if price is None:
        # reader 见 ok=false 即整行置空，不露出看似有效的价格
        row.update(ok=False, price=None, chg_1D=None, chg_5D=None, chg_1M=None,
                   chg_3M=None, ma20_dev=None, ma60_dev=None, spark=[])
        return row
    points = [*prior, price]
    row["price"] = price
    row["chg_1D"] = _pct(_finite(quote.get("changesPercentage")))
    series_broken = False   # 窗内断裂（窗口切片末端就是快照价，天然含接缝对）：置空之外还要留痕；接缝的独立留痕分支见下
    for key, window in WINDOWS:
        base = prior[-window] if len(prior) >= window else None
        broken = base is not None and _scale_broken(points[-(window + 1):])
        series_broken = series_broken or broken
        row[key] = None if base is None or broken else _pct((price / base - 1) * 100)
    for key, window in MA_WINDOWS:
        span = points[-window:]
        broken = len(span) >= window and _scale_broken(span)
        series_broken = series_broken or broken
        row[key] = (None if len(span) < window or broken
                    else _pct((price / (sum(span) / window) - 1) * 100))
    spark = points[-SPARK_POINTS:]
    spark_broken = len(spark) >= 2 and _scale_broken(spark)
    row["spark"] = ([round(point, 4) for point in spark]
                    if len(spark) >= 2 and not spark_broken else [])
    note = None
    if prior and _scale_broken(points[-2:]):
        # 快照价与序列差一个量级（如 TDX 对沪市 56xxxx 段 ETF 的 ×10 价位）：多周期已全部
        # 置空，来源列留痕——价位按来源原样显示，同日报 SOURCE_CALIBER_NOTES 披露惯例
        note = SCALE_NOTE
    elif series_broken or spark_broken:
        # 序列自身在某两根之间差一个量级：接缝正常、5D 之类短窗可能照常出数，但跨过断裂的
        # 窗口被置空——不留痕的话页面上只是「几列是空的」，看不出是数据断裂还是历史不足
        note = SERIES_BREAK_NOTE
    if note:
        row["source"] = f"{row['source'] or '未知来源'}（{note}）"
    return row


def build_market_data(snapshot: dict[str, Any], data_root: Path, *,
                      exported_at: str | None = None, snapshot_file: str | None = None) -> dict[str, Any]:
    """日快照（落盘 wrapper 或 fetch 原始输出）+ 序列库 → market-data.json 全文。

    只投影白名单字段；meta（含降级 reason）一律不进输出。
    """
    payload = snapshot["payload"] if isinstance(snapshot.get("payload"), dict) else snapshot
    quotes = [quote for quote in payload.get("quotes") or [] if isinstance(quote, dict)]
    rows: list[dict[str, Any]] = []
    for quote in quotes:
        as_of = parse_trade_date(quote.get("tradeDate"))
        rows.append(build_row(quote, prior_closes(data_root, _text(quote.get("ticker")) or "", as_of), as_of))
    valid = [row for row in rows if row.get("ok") is not False]
    as_of_days = sorted(row["as_of"] for row in valid if row["as_of"])
    exported = exported_at or datetime.now().astimezone().isoformat(timespec="seconds")
    meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
    quotes_meta = meta.get("quotes") if isinstance(meta.get("quotes"), dict) else {}
    fetched_at = _text(snapshot.get("fetched_at")) or _text(meta.get("fetched_at"))
    return {
        # 行情日标签的取用顺序：最大 as_of > 快照抓取时刻 > 导出时刻。as_of 全缺时直接写导出时刻，
        # 会把「今天重新导出的一份旧快照」标成今天（2026-12-10 max 评审 r3 席 A M-1）——
        # fetched_at 才是这批价格的时间；reader 只在 generated_at 非空时才显示，故最后仍兜导出时刻。
        # 后两级经 _iso_date 归一到北京日期（r4 A-M10：格式统一 + 0-8 点导出不标前一天）。
        "generated_at": as_of_days[-1] if as_of_days else (_iso_date(fetched_at) or _iso_date(exported) or exported[:10]),
        "exported_at": exported,
        "fetched_at": fetched_at,
        "snapshot": snapshot_file,
        "source_ok": bool(valid),
        "quotes_state": _text(quotes_meta.get("state")),
        "caliber": dict(CALIBER),
        "rows": rows,
        "benchmarks": {row["ticker"]: row for row, quote in zip(rows, quotes)
                       if _text(quote.get("market")) == BENCHMARK_MARKET},
    }


def latest_snapshot(data_root: Path) -> Path | None:
    """最新的日快照 data/market/daily/<YYYY-MM-DD>.json（按文件名日期取最大；非日期名忽略）。"""
    folder = data_root / SNAPSHOT_DIR
    if not folder.is_dir():
        return None
    dated = [path for path in folder.glob("*.json") if SNAPSHOT_NAME_RE.fullmatch(path.name)]
    return max(dated, key=lambda path: path.name) if dated else None


def load_market_data(workspace_root: Path, snapshot_path: Path | None = None) -> dict[str, Any] | None:
    """读最新（或指定）日快照并拼出 market-data 全文；没有快照时告警并返回 None。"""
    data_root = resolve_market_data_dir(workspace_root)
    path = snapshot_path or latest_snapshot(data_root)
    if path is None:
        log(f"Note: {data_root / SNAPSHOT_DIR} 下没有日快照，跳过看板行情导出（先跑 fetch_market_data / 日报）")
        return None
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(snapshot, dict):
        raise ValueError(f"日快照顶层不是 JSON 对象：{path}")
    try:
        shown = path.resolve().relative_to(workspace_root.resolve()).as_posix()
    except ValueError:
        shown = str(path)
    return build_market_data(snapshot, data_root, snapshot_file=shown)


def export_hub_market(workspace_root: Path, output: Path | None = None,
                      snapshot_path: Path | None = None) -> Path | None:
    """导出到 output/daily-watch/market-data.json（原子写）；没有日快照返回 None、不建空文件。

    落点固定不跟 resolve_reports_dir：旧工作区有 daily-watchlist-reports/ 时日报写在那里，但
    hub-ui reader 硬编码只读 output/daily-watch/market-data.json——写去旧目录等于写成功而页面
    永远读不到、且无告警（2026-12-10 max 评审 r3 席 A I-1）。
    """
    data = load_market_data(workspace_root, snapshot_path)
    if data is None:
        return None
    target = output or workspace_root / HUB_MARKET_PATH
    if output is None and (workspace_root / "daily-watchlist-reports").is_dir():
        log("Note: 本工作区日报落在旧目录 daily-watchlist-reports/；看板行情快照固定写 "
            f"{HUB_MARKET_PATH.as_posix()}（hub-ui 只读这里）")
    atomic_write_text(target, json.dumps(data, ensure_ascii=False, indent=1))
    log(f"看板行情快照：{target}（{len(data['rows'])} 行，行情日 {data['generated_at']}）")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="导出看板「市场」页行情快照（本仓日快照 + 本地序列库 → output/daily-watch/market-data.json）")
    parser.add_argument("--workspace-root", help="工作区根目录（缺省按脚本位置自动解析）")
    parser.add_argument("--snapshot", help="指定日快照文件（缺省取 data/market/daily/ 下最新一份）")
    parser.add_argument("--output", help=f"输出路径（缺省 output/daily-watch/{OUTPUT_NAME}）")
    parser.add_argument("--stdout", action="store_true", help="只把 JSON 打到 stdout，不写文件")
    args = parser.parse_args(argv)

    workspace_root = (Path(args.workspace_root).resolve() if args.workspace_root
                      else find_workspace_root(Path(__file__).resolve().parent))
    snapshot_path = Path(args.snapshot).resolve() if args.snapshot else None
    try:
        if args.stdout:
            data = load_market_data(workspace_root, snapshot_path)
            if data is None:
                return 1
            print(json.dumps(data, ensure_ascii=False, indent=1))
            return 0
        target = export_hub_market(workspace_root, Path(args.output) if args.output else None, snapshot_path)
        if target is None:
            return 1
    except (OSError, ValueError) as exc:  # json.JSONDecodeError 是 ValueError 的子类
        # 坏快照/读不了的文件：一行可读错误 + 非零退出，不甩 traceback（库函数照旧抛错，由调用方决定）
        print(f"看板行情导出失败：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    written = json.loads(target.read_text(encoding="utf-8"))
    print(json.dumps({"market_data_path": str(target), "rows": len(written["rows"]),
                      "benchmarks": len(written["benchmarks"]), "generated_at": written["generated_at"]},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
