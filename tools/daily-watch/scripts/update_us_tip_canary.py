"""TIP 通胀金丝雀 13612U 日频读数（Q-20261209-01 D-A，2026-12-09 接线）。

- 数据：iShares TIP（美国通胀保值国债 ETF）日频含息复权收盘。
  主源 yfinance ``Ticker.history(auto_adjust=True)``（Quant-3.11 已装 1.2.0、
  ``ENABLE_YFINANCE=1`` 已配；与 2026-12-09 摄入对拍同源——对 Earl 文 Tiingo
  异源复算 20+ 处命中，详见 wiki/sources/2026-12-09-haa-tip-canary.md）。
  快照级兜底=腾讯 ``usTIP`` / 新浪 ``gb_tip``（仅 level 记录，无含息历史，
  禁用于动量）。FMP 仓内 key 当前服务端判 Invalid（friction-log 2026-12-09
  条、可研 D-C），换新后可升并行源。
- 口径（预注册，可研 §2）：13612U = mean(r1, r3, r6, r12)，r_m = 现价 /
  「m 个日历月前最近交易日收盘」−1（asof 取日，对月末逢周末稳健；日历月锚
  而非等交易日数）。落盘单值时序 series=``us-tip-canary``（unit=%，
  value=13612U×100 保留 2 位）。
- 分层契约（与 update_us_liquidity 同口径）：写入端只存原始读数——
  **月末规范信号=每月最后一个交易日行**（自然存在于日频序列，不设第二
  序列）；**连续 2 交易日防抖（D-B）由消费方推导**（tip_canary_state 读
  序列尾部两行），数据层不做判读。
- 仪表级降级（可研 §4.2）：拉取/计算失败=告警+ledger missing，**永远
  exit 0**、不阻塞 18:25 档前两条命令；连续 7 天失败由 cron 简报人工记
  friction（与 update_damodaran_erp 同款容忍度）。
- 复权漂移不变性：历史除息 retro 调整对除息日前整段价格乘同一常数，比值
  类读数不变；跨除息窗的 r 恰含一次分红且随新除息同缩放——append-only
  落盘是漂移稳定的（tests 锁尺度不变性）。
"""

from __future__ import annotations

import argparse
import bisect
import calendar
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from mootdx_source import log
from save_custom_data import append_record, show_series

SERIES = "us-tip-canary"  # 命名约定：以 SERIES 结尾的大写常量=序列 id
SERIES_NAME = "TIP 通胀保值国债ETF金丝雀（13612U 动量，%）"
SOURCE_TAG = "yfinance-tip"
YF_SYMBOL = "TIP"
MONTHS: tuple[int, ...] = (1, 3, 6, 12)
MIN_ROWS = 30  # 少于此行数不落读数（半程口径易误报；首跑 yfinance 800 天窗远超）


def _month_shift(day: str, months: int) -> str:
    """YYYY-MM-DD 往前推 months 个日历月；日期钳到目标月最后一天。"""
    y, m, d = (int(x) for x in day.split("-"))
    m2 = m - months
    y2 = y
    while m2 <= 0:
        m2 += 12
        y2 -= 1
    d2 = min(d, calendar.monthrange(y2, m2)[1])
    return f"{y2:04d}-{m2:02d}-{d2:02d}"


def momentum_13612u(dates: list[str], closes: list[float], end_date: str) -> float | None:
    """升序日频序列上算 end_date（含）当日的 13612U（%）；锚缺失返回 None。

    asof 语义：锚=「该日历月前移后在序列中最近的更早行」——月末逢周末/
    节假日自动落到上一交易日（与 2026-12-09 摄入复算口径一致，10 月底
    +0.34 vs 文中 +0.32 即此口径）。
    """
    i = bisect.bisect_right(dates, end_date) - 1
    if i < 0:
        return None
    ratios: list[float] = []
    for m in MONTHS:
        j = bisect.bisect_right(dates, _month_shift(dates[i], m)) - 1
        if j < 0 or j >= i:
            return None
        base = closes[j]
        if base <= 0 or not math.isfinite(base):
            return None
        ratios.append(closes[i] / base - 1)
    return round(sum(ratios) / len(ratios) * 100, 2)


def fetch_tip_closes(start_days: int = 800) -> tuple[list[str], list[float]]:
    """yfinance → ([YYYY-MM-DD…], [含息复权收盘…]) 升序；异常上抛由 main 兜底。

    yfinance 延迟导入（Quant-3.11 才装；系统 python3 跑测试/检查不被强依赖）。
    """
    import yfinance as yf  # noqa: PLC0415 — 仪表级可选依赖，缺包走 main 告警

    start = (date.today() - timedelta(days=start_days)).isoformat()
    hist = yf.Ticker(YF_SYMBOL).history(start=start, interval="1d", auto_adjust=True)
    if hist is None or len(hist) == 0:
        raise RuntimeError("yfinance 返回空 K 线（TIP）")
    if getattr(hist.index, "tz", None) is not None:
        hist.index = hist.index.tz_convert(None)
    merged: dict[str, float] = {}
    for ts, row in hist.iterrows():
        try:
            close = float(row["Close"])
        except (KeyError, TypeError, ValueError):
            continue
        if not math.isfinite(close) or close <= 0:
            continue
        merged[str(ts)[:10]] = close  # 同日多段取末值（迭代序=时间序）
    out_dates = sorted(merged)
    return out_dates, [merged[d] for d in out_dates]


def compute_rows(dates: list[str], closes: list[float]) -> list[dict[str, Any]]:
    """全序列逐日算 13612U；锚缺失日静默跳过（前 12 个月程窗）。"""
    rows = []
    for d in dates:
        v = momentum_13612u(dates, closes, d)
        if v is not None and math.isfinite(v):
            rows.append({"date": d, "value": v})
    return rows


def update_tip(data_root: Path, *, start_days: int = 800,
               sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    """拉取+逐日落盘（幂等：已有 (series,date) 计 skip，不静默重写）。"""
    dates, closes = fetch_tip_closes(start_days)
    if len(dates) < MIN_ROWS:
        raise RuntimeError(
            f"TIP 有效 K 线不足 {MIN_ROWS} 行（实得 {len(dates)}），拒绝以半程口径落盘")
    stats = {"imported": 0, "skipped": 0}
    for row in compute_rows(dates, closes):
        try:
            path = append_record(data_root, series=SERIES, name=SERIES_NAME,
                                 date=row["date"], value=row["value"],
                                 unit="%", source=SOURCE_TAG)
            stats["imported"] += 1
            if sink is not None:
                sink.append((path, row["date"]))
        except ValueError as exc:
            if "已有" in str(exc):
                stats["skipped"] += 1
            else:
                raise
    log(f"{SERIES}[{SOURCE_TAG}]: {stats}")
    return stats


def tip_canary_state(data_root: Path) -> dict[str, Any]:
    """读本地序列组装判读态（零网络，供日报渲染与 cron 简报共用）。

    alarm_2d（D-B 防抖）=序列尾部**连续两行**（最近两个 TIP 交易日）13612U
    均 ≤0；首行报警仅记「未确认」。monthly=最近一个已完成日历月的最后一行
    （=论文口径的月度规范信号）。"""
    rows = show_series(data_root, SERIES)
    vals = [(str(r["date"]), float(r["value"]))
            for r in rows if r.get("value") is not None]
    if not vals:
        return {"state": "empty"}
    last_d, last_v = vals[-1]
    prev_v = vals[-2][1] if len(vals) >= 2 else None
    alarm_now = last_v <= 0
    monthly = None
    for d, v in reversed(vals):
        if d < last_d[:7] + "-01":
            monthly = {"date": d, "value": v}
            break
    return {"state": "ok", "asof": last_d, "value": last_v, "rows": len(vals),
            "alarm": alarm_now,
            "alarm_2d": bool(alarm_now and prev_v is not None and prev_v <= 0),
            "monthly": monthly}


def format_tip_canary_section(state: dict[str, Any]) -> str:
    """日报段一行式：读数+防抖+月末信号+盲区注记（同 ERP/折溢价段语义）。"""
    if state.get("state") != "ok":
        return ("> TIP 金丝雀序列为空（尚未回补或写入端连续失败）；通路见 "
                "`tools/daily-watch/scripts/update_us_tip_canary.py`。")
    verdict = ("**报警（近两行 2 日确认）**" if state["alarm_2d"]
               else "报警·首日（2 日防抖中，D-B）" if state["alarm"] else "正常")
    m = state.get("monthly")
    monthly_txt = (f"；最近月末信号 {m['value']:+.2f}%（{m['date']}，"
                   f"{'报警' if m['value'] <= 0 else '正常'}）" if m else "；月末信号暂缺")
    return (f"- **TIP 通胀金丝雀（13612U）**：{state['value']:+.2f}%"
            f"（asof {state['asof']}，yfinance 含息复权）→ {verdict}{monthly_txt}。"
            "判读=嫌疑级不裁决（单灯盲区见 wiki/concepts/canary-asset.md："
            "通缩型/事件型不覆盖，与名义 10Y/HY OAS 同向才升级）。")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="TIP 通胀金丝雀 13612U 日频读数更新"
                    "（仪表级：任何失败只告警+ledger missing，恒 exit 0）")
    parser.add_argument("--start-days", type=int, default=800,
                        help="yfinance 回补窗天数（默认 800≈2 年+；幂等，重跑自动 skip）")
    args = parser.parse_args(argv)
    from market_data_io import resolve_data_root

    data_root = resolve_data_root()
    from batch_ledger import close_batch, open_batch

    run_id = open_batch("batch-us-tip-canary", data_root)
    written: list[tuple[Path, str]] = []
    missing: list[dict] = []
    used: set[str] = set()
    try:
        stats = update_tip(data_root, start_days=args.start_days, sink=written)
        if stats["imported"] > 0:
            used.add(SOURCE_TAG)
    except Exception as exc:  # noqa: BLE001 — 仪表级：全失败也只记 missing+告警
        missing.append({"item": SERIES, "reason": str(exc)})
        log(f"Warning: TIP 金丝雀更新失败（仪表级降级，次日 18:25 自愈）: {exc}")
    close_batch(run_id, written, data_root, sources=sorted(used), missing=missing)
    return 0


if __name__ == "__main__":
    sys.exit(main())
