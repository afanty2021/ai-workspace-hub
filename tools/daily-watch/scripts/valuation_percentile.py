"""估值分位读数（PE/PB/总市值）：全史与滚动 N 年窗（本地缓存 CSV，零网络）。

为什么需要它：深研估值表的「3 年窗/5 年窗」此前靠会话内临时脚本自定实现——
2026-12-05 max 评审 I-12 抓到同一张方法卡两种实现并存：当日两份深研用「自 N−3/N−5 年
年初起」（≈3.9/5.9 年），卡内既有样本（伊利、美的）用「滚动 N 年」，跨样本不可比。
本脚本把口径钉死并打印窗起点与 bar 数：

- 分位 = 窗内 (s <= 当前值).mean()，含当日（当前值与自身比较必命中 1 根），与既有全史读数同口径。
- 「最新值」带日期锚：末行该字段值缺失时回退到最近有值日，输出标 `值@日期` 并加提示行，
  不静默冒充 as_of 当日读数（2026-12-07 评审 I-1）。
- 「N 年窗」= **滚动窗**：trade_date ≥ as_of − N 个自然年（2/29 归 2/28），不是「自 N 年前年初起」。
- 全史 = 序列全体；窗内无该字段数据 → None（显示「—」），不估算；上市晚导致窗覆盖不足 N 年时照算，
  但输出带「覆盖不足」标注，禁止当满窗读数转引。
- 输入 = tushare daily_basic 缓存 CSV（表头 ts_code,trade_date,close,total_mv,pb,pe_ttm）。
  缺省读 data/market/valuation/<TICKER>.csv；--csv 指其他同构文件。total_mv 单位万元，展示换算亿。

用法：
    python tools/daily-watch/scripts/valuation_percentile.py 002371.SZ
    python tools/daily-watch/scripts/valuation_percentile.py 688012.SH --windows 3,5 --json
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path
from typing import Any, Sequence

FIELDS = ("pe_ttm", "pb", "total_mv")
HEADER = ("ts_code", "trade_date", "close", "total_mv", "pb", "pe_ttm")


def _norm_day(raw: str) -> str:
    day = str(raw).strip()
    return day[:4] + "-" + day[4:6] + "-" + day[6:8] if len(day) == 8 and day.isdigit() else day[:10]


def _shift_years(day: date, years: int) -> date:
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 2/29 → 2/28
        return day.replace(year=day.year - years, day=28)


def load_rows(csv_path: Path) -> list[dict[str, Any]]:
    if not csv_path.is_file():
        raise SystemExit(f"ERROR: 找不到估值缓存 {csv_path}（先落 tushare daily_basic 拉取缓存，或 --csv 指路径）")
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        header = tuple(reader.fieldnames or ())
        if not set(HEADER) <= set(header):
            raise SystemExit(f"ERROR: 表头缺列：缺 {sorted(set(HEADER) - set(header))}，需要 {list(HEADER)}")
        rows = [dict(row) for row in reader]
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for row in sorted(rows, key=lambda r: _norm_day(r["trade_date"])):
        day = _norm_day(row["trade_date"])
        if day in seen:  # 同日重复取最后一行
            out[-1] = row
        else:
            seen.add(day)
            out.append(row)
    return out


def _value(row: dict[str, Any], field: str) -> float | None:
    raw = row.get(field) if isinstance(row, dict) else None
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int | float):
        return float(raw)
    try:
        return float(str(raw).strip())
    except ValueError:
        return None


def percentile_snap(
    rows: Sequence[dict[str, Any]], windows: Sequence[int] = (3, 5), as_of: str | None = None,
    fields: Sequence[str] = FIELDS,
) -> dict[str, Any]:
    """估值缓存行 → 最新值在 全史/滚动N年窗 的分位；窗口不足 → None。"""
    dated = sorted((row for row in rows if _norm_day(row.get("trade_date", ""))), key=lambda r: _norm_day(r["trade_date"]))
    if as_of:
        as_of = _norm_day(as_of)  # A-M5：压缩式 20261203 归一成 ISO 再比（原样字符串比较会漏筛）
        dated = [row for row in dated if _norm_day(row["trade_date"]) <= as_of]
    if not dated:
        return {"requested_as_of": as_of or "", "as_of": None, "last_close": None, "fields": {}}
    last_day = _norm_day(dated[-1]["trade_date"])
    last_date = date.fromisoformat(last_day)
    out: dict[str, Any] = {
        "requested_as_of": as_of or "",
        "as_of": last_day,
        "last_close": _value(dated[-1], "close"),
        "fields": {},
    }
    for field in fields:
        valued = [( _norm_day(row["trade_date"]), _value(row, field)) for row in dated]
        valued = [(day, value) for day, value in valued if value is not None]
        # I-1：last 必须带 last_date 日期锚——末行该字段缺失时 valued[-1] 是最近有值日，
        # 不标日期就会冒充 as_of 当日读数
        item: dict[str, Any] = {
            "last": valued[-1][1] if valued else None,
            "last_date": valued[-1][0] if valued else None,
            "full": None, "windows": {},
        }
        if valued:
            current = valued[-1][1]
            item["full"] = {"pct": sum(1 for _, v in valued if v <= current) / len(valued), "bars": len(valued)}
            for window in windows:
                start = _shift_years(last_date, window).isoformat()
                part = [v for day, v in valued if day >= start]
                item["windows"][window] = (
                    {
                        "pct": sum(1 for v in part if v <= current) / len(part),
                        "start_date": start,
                        "bars": len(part),
                        "partial": valued[0][0] > start,
                    }
                    if part else None
                )
        out["fields"][field] = item
    return out


def _pct_cell(item: dict[str, Any] | None) -> str:
    if not item:
        return "—"
    note = "，覆盖不足" if item.get("partial") else ""
    return f"{item['pct'] * 100:.1f}%（{item['start_date']} 起，{item['bars']} 根{note}）"


def format_markdown(ticker: str, snap: dict[str, Any]) -> str:
    if snap["as_of"] is None:
        return f"### {ticker}：无可用估值行（as_of={snap['requested_as_of'] or '缓存末'}）"
    labels = {"pe_ttm": "PE (TTM)", "pb": "PB", "total_mv": "总市值"}
    windows = sorted({int(w) for item in snap["fields"].values() for w in item["windows"]}, reverse=True)
    lines = [
        f"### {ticker} 估值分位（截至 {snap['as_of']}，收 {snap['last_close']}；滚动窗，非「N 年前年初起」）",
        "",
        "| 指标 | 最新值 | 全史 | " + " | ".join(f"滚动 {w} 年" for w in windows) + " |",
        "|---|---|---|" + "---|" * len(windows),
    ]
    for field in snap["fields"]:
        item = snap["fields"][field]
        last = item["last"]
        label = labels.get(field, field)
        shown = "—"
        if last is not None:
            shown = f"{last / 1e4:.2f} 亿" if field == "total_mv" else f"{last:.2f}"
            if item.get("last_date") and item["last_date"] != snap["as_of"]:
                shown += f"@{item['last_date']}"  # I-1：非 as_of 当日的值必须露日期
        full = f"{item['full']['pct'] * 100:.1f}%（{item['full']['bars']} 根）" if item["full"] else "—"
        cells = [_pct_cell(item["windows"].get(w)) for w in windows]
        lines.append(f"| {label} | {shown} | {full} | " + " | ".join(cells) + " |")
    stale = [
        f"{labels.get(field, field)}@{snap['fields'][field]['last_date']}"
        for field in snap["fields"]
        if snap["fields"][field].get("last_date")
        and snap["fields"][field]["last_date"] != snap["as_of"]
    ]
    if stale:
        lines.append("")
        lines.append(f"> 注意：以下指标最新值非截至 {snap['as_of']}（该日值缺失，取最近有值日）："
                     + "、".join(stale))
    return "\n".join(lines)


def default_csv(data_root: Path, ticker: str) -> Path:
    return data_root / "market" / "valuation" / f"{ticker}.csv"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="估值分位读数（全史+滚动 N 年窗，本地缓存 CSV，零网络）")
    parser.add_argument("ticker", help="带后缀的代码，如 002371.SZ")
    parser.add_argument("--csv", help="估值缓存 CSV 路径（缺省 data/market/valuation/<ticker>.csv）")
    parser.add_argument("--windows", default="3,5", help="滚动窗年数，逗号分隔（缺省 3,5）")
    parser.add_argument("--as-of", help="截到该日（含），YYYY-MM-DD；缺省取缓存最后一行")
    parser.add_argument("--json", action="store_true", help="输出原始读数 JSON")
    parser.add_argument("--data-root", help="数据根目录（缺省自动解析 <workspace>/data）")
    args = parser.parse_args(argv)
    try:  # A-M4：非整数项给硬错信息，不抛裸 traceback
        windows = tuple(int(part) for part in args.windows.split(",") if part.strip())
    except ValueError:
        raise SystemExit(f"ERROR: --windows 含非整数项：{args.windows!r}（如 3,5）") from None
    if not windows or any(w <= 0 for w in windows):
        raise SystemExit("ERROR: --windows 须为正整数逗号列表（如 3,5），不能为空或含 0/负数")
    if args.as_of:  # A-M5：非法日期硬错，不静默按字符串比较漏筛
        normalized = _norm_day(args.as_of)
        try:
            date.fromisoformat(normalized)
        except ValueError:
            raise SystemExit(
                f"ERROR: --as-of 非法日期：{args.as_of!r}（YYYY-MM-DD 或 YYYYMMDD）") from None
        args.as_of = normalized
    if args.csv:
        path = Path(args.csv)
    else:
        from market_data_io import resolve_data_root

        root = Path(args.data_root) if args.data_root else resolve_data_root()
        path = default_csv(root, args.ticker)
    snap = percentile_snap(load_rows(path), windows=windows, as_of=args.as_of)
    if args.json:
        print(json.dumps({"ticker": args.ticker, "csv": str(path), **snap}, ensure_ascii=False, indent=2))
    else:
        print(format_markdown(args.ticker, snap))
    return 0


if __name__ == "__main__":
    sys.exit(main())
