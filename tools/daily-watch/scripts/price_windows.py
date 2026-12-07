"""区间涨跌与年内峰谷的回源读数（本地 series，零网络）。

为什么需要它：screen 报告与日报叙述里的「5D/20D/60D/250D/YTD」「年内高低点」「N 日前高点」
此前靠会话内临时脚本手算——2026-12-04 max 评审（Q-20261204-03）抓到两例：胜宏 screen 把
240 根 bar 的读数标成 250D（-54.11%，真值 -47.69%）；日报 mover 行写了序列里不存在的
「12-01 高点 146.70」。本脚本把口径钉死并打印基准日，文档里的区间读数一律从这里取、
带基准日转引。

口径：
- ND  = 最新收盘 / 往前数第 N 根 bar 的收盘 - 1（N 个交易日，不含当日），与日报 5d/20d 列同口径。
- YTD = 最新收盘 / 上一自然年最后一个交易日收盘 - 1。
- 52 周 = 日历回看 365 天窗：起点 = 序列末根（= as_of，可用 --as-of 截）−365 自然日，**含两端**
  （跨度 366 个自然日），窗内 bar 全进窗；高低点带日期；「距 52 周低点」收盘与盘中最低分列。
  禁把「末 250/252 根 bar」念成「52 周」——首案（2026-12-05 max 评审 I-5）：北方华创末 252 根窗低点距 as-of
  378 个自然日，在日历窗外，据此定的破位线比真实窗内低点低 8.4~8.8%。
- 峰谷按收盘与盘中最高/最低分列，都带日期；并列时一并列出，超过 3 个显示总数 + 前 3 个（A-M6）。
- 数据不足时该窗口为 None（表格显示「—」），不估算；价格字段 ≤0 视为脏数据不进峰谷（A-M2）。
- 价格按 series 原样（**不复权**，JSON `adjust="none"` 自述）：窗内含除权除息日时距高/距低失真
  （首案 2026-12-07 max 评审 I-3：中微 688012 10 转 4.9 后工具读数 +40.27% vs 复权真值 +63.55%）；
  研究引用一律用复权序列自算（system/skills/research.md「价格窗口与复权口径」），勿与在案 qfq 读数并列。

用法：
    python tools/daily-watch/scripts/price_windows.py 300476.SZ
    python tools/daily-watch/scripts/price_windows.py 300476.SZ --as-of 2026-12-03 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Sequence

WINDOWS = (5, 20, 60, 120, 250)
WEEK52_DAYS = 365
MAX_TIE_DATES = 3
# 裸 000/399 段是交易所指数：权威时序在 index/series/（与日报 load_rolling_stats 同路由）
INDEX_CODE_RE = re.compile(r"(000|399)\d{3}")


def _num(row: dict[str, Any], key: str) -> float | None:
    value = row.get(key) if isinstance(row, dict) else None
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _day(row: dict[str, Any]) -> str:
    return str(row.get("date", ""))[:10] if isinstance(row, dict) else ""


def window_returns(closes: Sequence[float], windows: Sequence[int] = WINDOWS) -> dict[int, float | None]:
    """N 根 bar 收盘到收盘的涨跌（小数）。基准 = 往前数第 N 根 bar；不足 N+1 根或基准为 0 → None。"""
    if not closes:
        return {window: None for window in windows}
    out: dict[int, float | None] = {}
    for window in windows:
        base = closes[-1 - window] if len(closes) > window else None
        out[window] = closes[-1] / base - 1 if base else None
    return out


def _extreme(rows: Sequence[dict[str, Any]], key: str, *, high: bool) -> dict[str, Any] | None:
    valued = [(_num(row, key), _day(row)) for row in rows]
    # A-M2：价格 ≤0 是脏数据（真实价格不可能非正），0 落进 low 会冒当"最低"
    valued = [(value, day) for value, day in valued if value is not None and value > 0]
    if not valued:
        return None
    target = max(value for value, _ in valued) if high else min(value for value, _ in valued)
    dates = [day for value, day in valued if value == target]
    return {"value": target, "date": dates[0], "dates": dates[:MAX_TIE_DATES], "ties": len(dates)}


def price_windows(
    rows: Sequence[dict[str, Any]], as_of: str | None = None, recent: int = 6,
) -> dict[str, Any]:
    """升序日线（date/open/high/low/close）→ 区间涨跌 + 年内峰谷 + 最近几根 bar。as_of 截到该日（含）。"""
    dated = sorted((row for row in rows if _day(row) and _num(row, "close") is not None), key=_day)
    if as_of:
        dated = [row for row in dated if _day(row) <= as_of]
    if not dated:
        return {
            "adjust": "none",  # I-3 自述：本工具只出不复权口径
            "requested_as_of": as_of or "", "as_of": None, "year": None, "bars": 0, "last_close": None,
            "prev_close": None, "day_change": None,
            "windows": {window: {"ret": None, "base_date": None, "base_close": None} for window in WINDOWS},
            "ytd": None, "year_extremes": {"max_close": None, "min_close": None, "max_high": None, "min_low": None},
            "week52": None,
            "from_max_high": None, "from_max_close": None, "recent": [],
        }
    closes = [_num(row, "close") for row in dated]
    last, last_close = dated[-1], closes[-1]
    assert last_close is not None  # 上面已按 close 非空过滤
    year = _day(last)[:4]
    same_year = [row for row in dated if _day(row)[:4] == year]
    prior_year = [row for row in dated if _day(row)[:4] < year]
    windows: dict[int, dict[str, Any]] = {}
    for window, ret in window_returns(closes).items():
        base_row = dated[-1 - window] if len(dated) > window else None
        windows[window] = {
            "ret": ret,
            "base_date": _day(base_row) if base_row else None,
            "base_close": _num(base_row, "close") if base_row else None,
        }
    ytd = None
    if prior_year:
        base_close = _num(prior_year[-1], "close")
        if base_close:
            ytd = {"ret": last_close / base_close - 1, "base_date": _day(prior_year[-1]), "base_close": base_close}
    max_high = _extreme(same_year, "high", high=True)
    max_close = _extreme(same_year, "close", high=True)
    week_start = (date.fromisoformat(_day(last)) - timedelta(days=WEEK52_DAYS)).isoformat()
    week_rows = [row for row in dated if _day(row) >= week_start]
    w_min_low = _extreme(week_rows, "low", high=False)
    w_max_high = _extreme(week_rows, "high", high=True)
    w_min_close = _extreme(week_rows, "close", high=False)
    w_max_close = _extreme(week_rows, "close", high=True)
    week52 = {
        "start_date": _day(week_rows[0]) if week_rows else None,
        "end_date": _day(last),
        "days": WEEK52_DAYS,
        "bars": len(week_rows),
        "full_series": len(week_rows) == len(dated),
        "max_close": w_max_close,
        "min_close": w_min_close,
        "max_high": w_max_high,
        "min_low": w_min_low,
        "from_min_close": last_close / w_min_close["value"] - 1 if w_min_close and w_min_close["value"] else None,
        "from_min_low": last_close / w_min_low["value"] - 1 if w_min_low and w_min_low["value"] else None,
        "from_max_close": last_close / w_max_close["value"] - 1 if w_max_close and w_max_close["value"] else None,
        "from_max_high": last_close / w_max_high["value"] - 1 if w_max_high and w_max_high["value"] else None,
    }
    return {
        "adjust": "none",  # I-3 自述：本工具只出不复权口径
        "requested_as_of": as_of or "",
        "as_of": _day(last),
        "year": year,
        "bars": len(dated),
        "last_close": last_close,
        "prev_close": closes[-2] if len(closes) > 1 else None,
        "day_change": last_close / closes[-2] - 1 if len(closes) > 1 and closes[-2] else None,
        "windows": windows,
        "ytd": ytd,
        "year_extremes": {
            "max_close": max_close,
            "min_close": _extreme(same_year, "close", high=False),
            "max_high": max_high,
            "min_low": _extreme(same_year, "low", high=False),
        },
        "week52": week52,
        "from_max_high": last_close / max_high["value"] - 1 if max_high and max_high["value"] else None,
        "from_max_close": last_close / max_close["value"] - 1 if max_close and max_close["value"] else None,
        "recent": [
            {
                "date": _day(row), "open": _num(row, "open"), "high": _num(row, "high"),
                "low": _num(row, "low"), "close": closes[index],
                "change": closes[index] / closes[index - 1] - 1 if index and closes[index - 1] else None,
            }
            for index, row in enumerate(dated) if index >= len(dated) - max(0, recent)
        ],
    }


def series_path(data_root: Path, ticker: str) -> Path:
    """裸 000/399 段指数读 index/series，其余读 market/series（与日报同路由）。"""
    from market_data_io import series_file

    if INDEX_CODE_RE.fullmatch(ticker):
        return data_root / "index" / "series" / f"{ticker}.jsonl"
    return series_file(data_root, ticker)


def load_rows(data_root: Path, ticker: str) -> list[dict[str, Any]]:
    from market_data_io import read_series_rows

    path = series_path(data_root, ticker)
    if not path.is_file():
        raise SystemExit(f"ERROR: 找不到本地序列 {path}（先跑 update_market_series，或确认 ticker 带 .SH/.SZ/.HK 后缀）")
    return read_series_rows(path)


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:+.2f}%"


def _px(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def _extreme_cell(item: dict[str, Any] | None) -> tuple[str, str]:
    if not item:
        return "—", "—"
    dates = item["dates"]
    ties = item.get("ties", len(dates))
    if ties > MAX_TIE_DATES:  # A-M6：超过 3 个并列要露总数，不能静默截断
        shown = f"{item['date']} 等 {ties} 个并列（{'、'.join(dates[:MAX_TIE_DATES])}…）"
    elif len(dates) > 1:
        shown = item["date"] + f"（并列：{'、'.join(dates[1:])}）"
    else:
        shown = item["date"]
    return _px(item["value"]), shown


def format_markdown(ticker: str, snap: dict[str, Any]) -> str:
    if snap["bars"] == 0:
        return f"### {ticker}：无可用 bar（as_of={snap['requested_as_of'] or '序列末'}）"
    lines = [
        f"### {ticker} 区间读数（截至 {snap['as_of']}，收 {_px(snap['last_close'])}，{snap['bars']} 根 bar）",
        "",
        "| 窗口 | 涨跌 | 基准日 | 基准收盘 |",
        "|---|---|---|---|",
    ]
    prev_day = snap["recent"][-2]["date"] if len(snap["recent"]) > 1 else "—"
    lines.append(f"| 日涨跌 | {_pct(snap['day_change'])} | {prev_day} | {_px(snap['prev_close'])} |")
    for window, item in snap["windows"].items():
        lines.append(f"| {window}D | {_pct(item['ret'])} | {item['base_date'] or '—'} | {_px(item['base_close'])} |")
    ytd = snap["ytd"]
    lines.append(
        f"| YTD（{snap['year']}） | {_pct(ytd['ret']) if ytd else '—'} | "
        f"{ytd['base_date'] if ytd else '—'} | {_px(ytd['base_close']) if ytd else '—'} |"
    )
    extremes = snap["year_extremes"]
    lines += ["", f"| 年内（{snap['year']}） | 值 | 日期 |", "|---|---|---|"]
    for label, key in (("最高收盘", "max_close"), ("最低收盘", "min_close"),
                       ("盘中最高", "max_high"), ("盘中最低", "min_low")):
        value, day = _extreme_cell(extremes[key])
        lines.append(f"| {label} | {value} | {day} |")
    lines.append(f"| 距盘中最高 | {_pct(snap['from_max_high'])} | — |")
    lines.append(f"| 距最高收盘 | {_pct(snap['from_max_close'])} | — |")
    week52 = snap.get("week52")
    if week52:
        tag = "全史（序列不足 52 周）" if week52["full_series"] else f"日历 {week52['days']} 天（含两端）"
        lines += [
            "",
            f"52 周（{tag}：{week52['start_date']}~{week52['end_date']}，{week52['bars']} 根 bar）",
            "",
            "| 52 周窗 | 值 | 日期 |",
            "|---|---|---|",
        ]
        for label, key in (("最高收盘", "max_close"), ("最低收盘", "min_close"),
                           ("盘中最高", "max_high"), ("盘中最低", "min_low")):
            value, day = _extreme_cell(week52[key])
            lines.append(f"| {label} | {value} | {day} |")
        lines.append(f"| 距 52 周最低收盘 | {_pct(week52['from_min_close'])} | — |")
        lines.append(f"| 距 52 周盘中最低 | {_pct(week52['from_min_low'])} | — |")
        lines.append(f"| 距 52 周最高收盘 | {_pct(week52.get('from_max_close'))} | — |")  # A-M1
        lines.append(f"| 距 52 周盘中最高 | {_pct(week52.get('from_max_high'))} | — |")  # A-M1
        lines += [
            "",
            "> 口径：以上价格按 series 原样（不复权）。窗内含除权除息日时距高/距低读数失真，"
            "研究引用一律用复权序列自算（见 system/skills/research.md「价格窗口与复权口径」），"
            "并把复权因子与除息日期一并记录。",
        ]
    if snap["recent"]:
        lines += ["", "| 日期 | 开 | 高 | 低 | 收 | 涨跌 |", "|---|---|---|---|---|---|"]
        for row in snap["recent"]:
            lines.append(
                f"| {row['date']} | {_px(row['open'])} | {_px(row['high'])} | {_px(row['low'])} | "
                f"{_px(row['close'])} | {_pct(row['change'])} |"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="区间涨跌与年内峰谷的回源读数（本地 series，零网络）")
    parser.add_argument("ticker", help="带后缀的代码，如 300476.SZ / 02476.HK；裸 000/399 段按交易所指数路由")
    parser.add_argument("--as-of", help="截到该日（含），YYYY-MM-DD；缺省取序列最后一根")
    parser.add_argument("--recent", type=int, default=6, help="附带最近 N 根 bar（缺省 6）")
    parser.add_argument("--json", action="store_true", help="输出原始读数 JSON")
    parser.add_argument("--data-root", help="数据根目录（缺省自动解析 <workspace>/data）")
    args = parser.parse_args(argv)
    if args.as_of:  # A-M5：非法日期硬错；压缩式归一成 ISO 再比（原样字符串比较会漏筛）
        raw = args.as_of.strip()
        normalized = raw.replace("-", "")
        if len(normalized) == 8 and normalized.isdigit():
            normalized = f"{normalized[:4]}-{normalized[4:6]}-{normalized[6:]}"
        try:
            date.fromisoformat(normalized)
        except ValueError:
            raise SystemExit(
                f"ERROR: --as-of 非法日期：{args.as_of!r}（YYYY-MM-DD 或 YYYYMMDD）") from None
        args.as_of = normalized
    from market_data_io import resolve_data_root

    root = Path(args.data_root) if args.data_root else resolve_data_root()
    snap = price_windows(load_rows(root, args.ticker), as_of=args.as_of, recent=args.recent)
    if args.json:
        print(json.dumps({"ticker": args.ticker, **snap}, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(args.ticker, snap))
    return 0


if __name__ == "__main__":
    sys.exit(main())
