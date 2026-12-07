"""估值分位缓存写端：tushare daily_basic → data/market/valuation/<ticker>.csv。

为什么需要它：2026-12-07 max 评审 I-2——data/market/valuation/ 的缓存此前是 12-05
评审会话用 /tmp 临时脚本拉的，仓内没有可复现写端，缓存陈旧后无人能再生产。本脚本
是在册唯一写端；读端 = valuation_percentile.py。

表头契约（与读端 HEADER 一致，勿改）：
    ts_code,trade_date,close,total_mv,pb,pe_ttm
total_mv 单位万元（读端展示换算亿）；trade_date 保持 tushare 压缩式 YYYYMMDD。

- 增量（缺省）：缓存已存在则从末行次日续拉到 --end（缺省今天），按 trade_date
  去重合并（新值覆盖旧值）、按日期排序落盘；缓存不存在自动转全量。
- --force：从 --start 全量重拉。daily_basic 单次上限约 6000 行，按 CHUNK_YEARS
  年分片；分片间留 FETCH_PAUSE_S 间隔（120 积分档限频保护）。
- token 走 config/daily-watchlist.env 的 TUSHARE_TOKEN（与 fetch_market_data 同源），
  缺失硬错；不打印、不落日志。

用法：
    python tools/daily-watch/scripts/build_valuation_cache.py 002371.SZ 688012.SH
    python tools/daily-watch/scripts/build_valuation_cache.py 688012.SH --force --end 2026-12-04
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
import time
from datetime import date, datetime, timedelta
from io import StringIO
from pathlib import Path
from typing import Any, Iterator

from market_data_io import atomic_write_text
from workspace_paths import find_workspace_root

FIELDS = "ts_code,trade_date,close,total_mv,pb,pe_ttm"
HEADER = ("ts_code", "trade_date", "close", "total_mv", "pb", "pe_ttm")
HISTORY_START = "19940101"  # daily_basic 最早窗起点（早于上市日的分片返回空帧，无害）
CHUNK_YEARS = 10            # 单次调用上限约 6000 行 ≈ 24 年交易日；10 年分片留余量
FETCH_PAUSE_S = 0.35        # 120 积分档限频保护
ENV_REL = Path("config") / "daily-watchlist.env"


def usable_env(name: str) -> str:
    """与 fetch_market_data.usable_env 同口径：空串与 your_ 前缀占位都视为未配置。"""
    value = os.environ.get(name, "").strip()
    if not value or value.lower().startswith("your_"):
        return ""
    return value


def load_token() -> str:
    from dotenv import dotenv_values

    env_path = find_workspace_root(Path(__file__).resolve().parent) / ENV_REL
    if env_path.is_file():
        parsed = dotenv_values(stream=StringIO(env_path.read_text(encoding="utf-8-sig")))
        for key, value in parsed.items():
            if value is not None and key not in os.environ:
                os.environ[key] = value
    token = usable_env("TUSHARE_TOKEN")
    if not token:
        raise SystemExit(f"ERROR: TUSHARE_TOKEN 未配置（{env_path}）")
    return token


def compact_day(raw: str) -> str:
    """ISO/压缩式日期统一成 tushare 压缩式 YYYYMMDD（合并键必须同形才能去重）。"""
    return str(raw).strip().replace("-", "")[:8]


def year_chunks(start: str, end: str, years: int = CHUNK_YEARS) -> Iterator[tuple[str, str]]:
    """[start, end] 按 N 年分片；首尾片裁到精确边界（增量起点不被扩成整年重拉）。"""
    sy, ey = int(start[:4]), int(end[:4])
    a = sy
    while a <= ey:
        b = min(a + years - 1, ey)
        lo = f"{a:04d}0101" if f"{a:04d}0101" > start else start
        hi = f"{b:04d}1231" if f"{b:04d}1231" < end else end
        yield lo, hi
        a = b + 1


def read_cache(csv_path: Path) -> list[dict[str, Any]]:
    """读现有缓存为原始行（不排序不去重，合并阶段统一做）；文件不存在返回空。"""
    if not csv_path.is_file():
        return []
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def merge_rows(old: list[dict[str, Any]], new: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """按压缩式 trade_date 去重（新值覆盖旧值）并按日期排序；旧行 trade_date 一并归一压缩式
    （2026-12-07 复查 r2 M-4：存量 ISO 行增量合并后文件内不再双形态并存）。"""
    by_day: dict[str, dict[str, Any]] = {}
    for row in (*old, *new):
        canon = dict(row)
        day = compact_day(canon.get("trade_date", ""))
        if day:
            canon["trade_date"] = day
        by_day[day] = canon
    return [by_day[day] for day in sorted(by_day)]


def _clean(value: Any) -> str:
    """NaN/None → 空串（读端 _value 认空串为缺失）；其余原样字符串化。"""
    if value is None or value != value:  # value != value 即 NaN
        return ""
    return str(value)


def fetch_chunks(client: Any, ticker: str, start: str, end: str) -> list[dict[str, Any]]:
    """分片拉 daily_basic 并按交易日去重排序；空分片跳过。网络异常直接抛（不静默降级）。"""
    rows: dict[str, dict[str, Any]] = {}
    chunks = list(year_chunks(start, end))
    for idx, (a, b) in enumerate(chunks):
        frame = client.daily_basic(ts_code=ticker, start_date=a, end_date=b, fields=FIELDS)
        records = frame.to_dict("records") if frame is not None else []
        for record in records:
            day = compact_day(record.get("trade_date", ""))
            if day:
                rows[day] = {k: record.get(k) for k in HEADER}
        if idx < len(chunks) - 1:
            time.sleep(FETCH_PAUSE_S)
    return [rows[day] for day in sorted(rows)]


def next_day(day: str) -> str:
    """压缩式日期 +1 天（增量起点 = 末行次日；末行本身重拉一天由合并去重兜底）。"""
    return (datetime.strptime(day, "%Y%m%d").date() + timedelta(days=1)).strftime("%Y%m%d")


def build(ticker: str, data_root: Path, end: str, force: bool = False,
          start_override: str | None = None, client: Any | None = None) -> dict[str, Any]:
    """单票拉取+合并+落盘；返回统计（首末日期、总行数、本次新增/刷新行数）。client 可注入（测试用）。"""
    csv_path = data_root / "market" / "valuation" / f"{ticker}.csv"
    old = [] if force else read_cache(csv_path)
    if old:
        last_day = max(compact_day(row.get("trade_date", "")) for row in old)
        start = next_day(last_day)
    else:
        last_day = ""
        start = start_override or HISTORY_START
    if start > end:
        return {"ticker": ticker, "path": csv_path, "rows": len(old), "added": 0, "refreshed": 0,
                "first": min((compact_day(r.get("trade_date", "")) for r in old), default=""),
                "last": last_day, "note": "缓存已到 --end，无新增"}
    if client is None:
        import tushare  # noqa: PLC0415 — 延迟导入：仅真实拉取时需要

        client = tushare.pro_api(load_token())
    fresh = fetch_chunks(client, ticker, start, end)
    merged = merge_rows(old, fresh)
    old_days = {compact_day(r.get("trade_date", "")) for r in old}
    fresh_days = {compact_day(r.get("trade_date", "")) for r in fresh}
    added = len({compact_day(r.get("trade_date", "")) for r in merged}) - len(old_days)
    refreshed = len(old_days & fresh_days)  # 同日刷值（复查 r2 M-4：不计入新增）
    lines = [",".join(HEADER)]
    lines += [",".join(_clean(row.get(k)) for k in HEADER) for row in merged]
    atomic_write_text(csv_path, "\n".join(lines) + "\n")
    days = [compact_day(row.get("trade_date", "")) for row in merged]
    return {"ticker": ticker, "path": csv_path, "rows": len(merged), "added": added,
            "refreshed": refreshed,
            "first": days[0] if days else "", "last": days[-1] if days else "",
            "note": "" if fresh else "本次窗口无新数据"}


def _norm_end(raw: str | None) -> str:
    day = compact_day(raw) if raw else date.today().strftime("%Y%m%d")
    try:
        datetime.strptime(day, "%Y%m%d")
    except ValueError:
        raise SystemExit(f"ERROR: --end 非法日期：{raw!r}（YYYY-MM-DD 或 YYYYMMDD）") from None
    return day


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="估值分位缓存写端（tushare daily_basic 全史/增量）")
    parser.add_argument("tickers", nargs="+", help="带后缀代码，如 002371.SZ 688012.SH")
    parser.add_argument("--end", default=None, help="截止日（含），YYYY-MM-DD/YYYYMMDD，缺省今天")
    parser.add_argument("--start", default=HISTORY_START, help="全量起点 YYYYMMDD（--force 或无缓存时生效）")
    parser.add_argument("--force", action="store_true", help="无视现有缓存全量重拉")
    parser.add_argument("--data-root", help="数据根目录（缺省自动解析 <workspace>/data）")
    args = parser.parse_args(argv)
    end = _norm_end(args.end)
    root = Path(args.data_root) if args.data_root else find_workspace_root(Path(__file__).resolve().parent) / "data"
    token = load_token()  # token 早校验：没配好不进循环
    import tushare  # noqa: PLC0415

    client = tushare.pro_api(token)
    for ticker in args.tickers:
        stats = build(ticker, root, end, force=args.force, start_override=args.start, client=client)
        note = f"（{stats['note']}）" if stats["note"] else ""
        print(f"OK {stats['ticker']}：{stats['first']}~{stats['last']} 共 {stats['rows']} 行"
              f"，本次新增 {stats['added']}，刷新 {stats['refreshed']}{note} → {stats['path']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
