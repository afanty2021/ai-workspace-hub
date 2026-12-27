"""跨资产票历史日线回补（Q-20261109-04 出界项 C1）——东财 push2his 日 K。

与 update_market_series.py（A 股 mootdx 批量）的三个刻意差异：

1. **无交易日闸门**：跨资产多时区（美股 ET、港股 HK、美元/商品近 24h）没有统一的
   「服务器最新交易日」可做 canary；幂等改由每票自身 series 决定增量起点
   （beg=尾行日，重拉当天让 batch 档用收盘价权威覆盖快照钩子的盘中值；且尾部
   回看窗内残留快照源行时 beg 回撤到最早一处——Q-20261123-08 修根，见
   incremental_beg：push2his 限流夜整批失败后尾行被次日快照行顶替，旧快照行
   的日期将永不重拉、盘中值永久占据收盘位）。
2. **batch 档权威覆盖**：快照钩子行 amount=None、本脚本行 amount 恒非 None（写者
   指纹，同 spec §9）；同日冲突时收盘口径胜出——快照的抓取时点值（北京 16:30 抓
   美股=ET 盘中/前日）由此被修正为官方收盘。
3. **日期口径**：K 线日期=标的本地交易日（美股 ET、港股 HK）。探测实证：^SOX
   push2his 2026-11-05 收盘 9011.14 与 H1 档案一致，而快照钩子的 11-06 行 9390.25
   实为 ET 11-06 收盘——两条通路对同一 ET 交易日标注一致，可安全合流。
4. **票级历史主源（Q-20261225-02 全做，2026-12-25 用户拍板）**：起因=东财
   push2his 端点级按请求数预算限流——每轮只放行头部 3-4 票（dict 序），12-04~09
   全断六天、12-11 起部分墙、「明日自愈」自 12-11 起 15 天未兑现（friction-log
   12-25 条勘正版）——按票把主源迁出东财，预算槽让给无替代源的票。各票源链
   （HISTORY_SOURCE_CHAINS，左=主源，失败/空返回沿链右移降级；浅返回〔非空但
   首行晚于窗起〕=腾讯/中证腿弃浅降级〔r7 I3〕，Nasdaq/新浪/FRED 全窗源接受
   写入〔r7 复查 M1：窗起至首行间无该源数据=假日/幻影日期，非深度截断〕）：
   - ^SOX→Nasdaq 官方 historical API（2026-11-09 接线：东财 251.SOX 深度受限
     仅 2026-07 起 89 行；exchange 官方 548 行全窗，双锚点 11-05 9011.14 /
     11-06 9390.25 与档案逐位一致）
   - ^IXIC→Nasdaq COMP（2026-12-25 接线，同 ^SOX 通路）→ 腾讯 usIXIC 中段兜底
     （同日晚补：修复轮 nasdaq 域整段拒连〔HTTP=000 秒断〕+东财预算墙双败实案
     的对冲路，12-24 收 25187.15 与实时 qt 逐位一致）→ 东财降级
   - ^GSPC→腾讯 ifzq usINX、^DJI→usDJI、HSTECH→hkHSTECH（2026-12-25 接线；
     hkHSTECH 不带日期参数返回最新 ~320 行可补深窗，usINX/usDJI 带日期参数
     返回空数组=深度仅 1 行只够日增量〔12-25 实测〕；12-24 收盘 usINX 7430.93
     / usDJI 50539.15 与实时 qt 逐位一致。腾讯 ifzq 对 usSOX 只有实时 qt 档、
     日线为空数组〔2026-11-09 实测〕不接入）
   - ^TNX→FRED DGS10（2026-12-25 接线，fredgraph.csv 零 key、T+1 官方序列；
     H.15 收盘单值→OHLC 四字段同值平铺展开〔读方只用 close〕，percent 制与
     东财快照同刻度零换算）
   - 000832→中证官网 index-perf API（2026-12-25 接线，发行方官方权威零 key；
     12-22~24 三日 OHLC 与腾讯 sh000832 逐位一致互证）→ 腾讯 sh000832 → 东财
   - HG00Y→新浪全球期货日线 HG（2026-12-25 接线；**北京日切口径**=bar 为
     北京日切时点盘中值非美盘结算，与现役 XAUUSD=X 同源族同约定——用户拍板
     接受，换取「东财限流+USD/lb 快照被单位守卫拒写〔r4 X-1〕=序列无写者
     停更」的解药；新浪美分/磅与序列口径一致无需 scale）→ 东财降级（×100
     scale 只动 eastmoney-kline 指纹行）
   - XAUUSD=X→新浪全球期货日线（2026-11-09 接线，无东财 secid〔119.XAU 探测
     无数据〕，主源失败按 fail 计）
   其余 5 票（NQ00Y/DX-Y.NYB/HG=F/CL=F/BZ=F）无低门槛替代源，东财 klines
   仍为主源（实测 548-593 行全窗；^GSPC/^DJI 东财 2026-11-11 接线对拍 AP/CNBC
   逐位一致，降级路径保留同一事实），晚间预算不足时靠日报快照行兜底现值
   （Q-20261225-02 候选 b 语义保留）。
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import requests

from market_data_io import read_series_rows, series_file, series_lock, upsert_series_rows
from mootdx_source import log
from update_us_liquidity import _get_with_retry

PUSH2HIS_URL = "https://push2his.eastmoney.com/api/qt/stock/kline/get"
EM_PUSH_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Referer": "https://quote.eastmoney.com/",
}

# 回补映射（secid 与实时映射 EASTMONEY_GLOBAL_SYMBOLS 分离：DX-Y.NYB 实时走新浪、
# 回补走东财 100.UDI；HSTECH 实时/回补同 secid 124 段=东财港股指数）。
CROSS_ASSET_HISTORY_SECIDS: dict[str, str] = {
    "^IXIC": "100.NDX",
    # ^GSPC/^DJI（2026-11-11 接线）：100 段=东财美股指数。实时/回补同 secid；
    # 11-10 收盘 SPX 7520.93/-0.38%、DJI 52231.89/-0.30% 对拍 AP/CNBC 逐位一致，
    # 昨收 7549.94/52389.75 与 push2his 11-09 行逐位一致。100.DJI/100.SP500 无效。
    "^GSPC": "100.SPX",
    "^DJI": "100.DJIA",
    "^SOX": "251.SOX",
    "^TNX": "171.US10Y",
    "NQ00Y": "103.NQ00Y",
    "DX-Y.NYB": "100.UDI",
    "HG=F": "109.LCPT",
    "HG00Y": "101.HG00Y",
    # CL=F / BZ=F（2026-11-26 接线）：NYMEX WTI / ICE Brent 当月连续，USD/桶。
    # secid 与实时表同源（东财 suggest API QuoteID），受 EastmoneySecidContractTests
    # 交集断言约束；新浪全球期货日线（GlobalFuturesService symbol=CL/OIL）实测
    # 可用但日期按北京日切（当日行为盘中值），与东财美盘交易日口径不同源，
    # 不混入同一序列（Q-20261225-02 拍板对照：HG00Y 走新浪系其序列无快照写者
    # 会停更，CL/BZ 有快照行维持现值故维持东财主源——限流夜缺口等宽窗回补）。
    "CL=F": "102.CL00Y",
    "BZ=F": "112.B00Y",
    "HSTECH": "124.HSTECH",
    # 000832 中证转债（2026-12-16 接线，R20261216-02/Q-20261216-02③）：中证指数公司
    # 发布，东财沪市指数段 secid=1.000832，与 fetch_market_data.EASTMONEY_GLOBAL_SYMBOLS
    # 同 secid（合同测试同票同值）。禁走 mootdx 指数管道：TDX 的 000832 是另一只指数
    # （12-16 实测 level ~1136 ≠ CSI 428——影子序列防护，friction-log 同日条）。
    "000832": "1.000832",
}

# 票级历史主源覆盖（东财深度受限/预算限流的票）：Nasdaq 官方 historical API 主源、
# 东财降级。secid 表保留条目作降级路径与 --tickers 校验白名单。
NASDAQ_HISTORY_SYMBOLS: dict[str, str] = {"^SOX": "SOX", "^IXIC": "COMP"}

NASDAQ_HISTORICAL_URL = "https://api.nasdaq.com/api/quote/{symbol}/historical"
NASDAQ_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
}

# 新浪全球期货日线（伦敦金现货同源族）：实时快照走 hf_XAU（hq.sinajs），历史走
# GlobalFuturesService（stock2.finance.sina.cn），日期切口径实测一致。
# HG00Y（Q-20261225-02，2026-12-25 用户拍板）：东财限流 + USD/lb 快照被单位守卫
# 拒写（r4 X-1）=序列无写者长期停更（12-16 起实案）——北京日切盘中值口径弱于
# 停更，拍板接受（与 XAU 同源族同约定）。CL=F/BZ=F 不跟进此路：两者有日报快照
# 写者维持现值，缺的只是历史深度（限流夜等宽窗即可）。
SINA_HISTORY_SYMBOLS: dict[str, str] = {"XAUUSD=X": "XAU", "HG00Y": "HG"}

# ── Q-20261225-02 全做（2026-12-25 拍板）：push2his 端点预算限流的替代源 ──
# 腾讯 ifzq fqkline（零 key）：day 列序 [date, open, close, high, low, volume]——
# close 在第 2 列，与东财 klines 的 `date,open,close,…` 逗号串布局不同勿混。
# usINX/usDJI 带日期参数返回空数组=深度仅 1 行（12-25 实测），只作日增量；
# hkHSTECH 不带日期参数返回最新 ~320 行可补深窗。
TENCENT_HISTORY_SYMBOLS: dict[str, str] = {
    "^GSPC": "usINX",
    "^DJI": "usDJI",
    "^IXIC": "usIXIC",  # ^IXIC 链中段兜底（nasdaq→tencent→eastmoney）；12-25 探针
    # 12-24 收 25187.15 与实时 qt 逐位一致（修复轮 nasdaq 域拒连实案的对冲路）
    "HSTECH": "hkHSTECH",
    "000832": "sh000832",  # 000832 链中段兜底（csi→tencent→eastmoney）
}
TENCENT_KLINE_URL = "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get"
TENCENT_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
}
# 中证官网 index-perf（发行方官方权威，零 key）：000832 主源。tradingVol 单位
# （张）与东财/腾讯 volume（手）不同源不混入——volume/amount 置 None（XAU 同语义）。
CSI_HISTORY_INDICES: dict[str, str] = {"000832": "000832"}
CSI_INDEX_PERF_URL = "https://www.csindex.com.cn/csindex-home/perf/index-perf"
# FRED fredgraph.csv（零 key，T+1）：^TNX 主源 DGS10（H.15 日收盘，percent 制与
# 东财快照同刻度）。复用 update_us_liquidity._get_with_retry（fd1759d HTTP 层
# 重试韧性，本机→fred 边缘间歇拒连同族防线，勿再造）。
FRED_HISTORY_SERIES: dict[str, str] = {"^TNX": "DGS10"}
FRED_GRAPH_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"

# 各票主源链（左=主源，失败/空返回沿右移降级；尾=eastmoney 的票其 secid 必在
# CROSS_ASSET_HISTORY_SECIDS）。Q-20261225-02 全做 2026-12-25 用户拍板。
HISTORY_SOURCE_CHAINS: dict[str, tuple[str, ...]] = {
    "^IXIC": ("nasdaq", "tencent", "eastmoney"),
    "^GSPC": ("tencent", "eastmoney"),
    "^DJI": ("tencent", "eastmoney"),
    "^SOX": ("nasdaq", "eastmoney"),
    "^TNX": ("fred", "eastmoney"),
    "HSTECH": ("tencent", "eastmoney"),
    "000832": ("csi", "tencent", "eastmoney"),
    "HG00Y": ("sina", "eastmoney"),
    "XAUUSD=X": ("sina",),
}
# 源名→留痕显示名（降级 Warning 用，nasdaq 沿用 2026-11-09 既有文案字样）
SOURCE_DISPLAY: dict[str, str] = {"nasdaq": "Nasdaq", "sina": "新浪", "tencent": "腾讯",
                                  "csi": "中证", "fred": "FRED", "eastmoney": "东财"}

# 全窗历史源（r7 复查 M1 修根，2026-12-26）：API 按窗参数返回完整历史，fetched[0]
# 晚于窗起 ⟺ 窗起至首行之间该源日历上无数据（美东假日/周末、快照钩子北京日戳
# 幻影日期），不是深度截断——接受新数据、零损失（窗内 stale 行该源日历永无对应
# 日期，本就不可愈合）。实证：nasdaq fromdate+limit=9999、sina 全量返回+本地窗
# 过滤（既有测试窗外行剔除锁）、fred cosd/coed（T+1 顺序发布，晚日期在场⟹早日期
# 缺席=真无数据）。新浪全量深度 12-27 直测：HG=2589 行（2016-12-27 起，约 10 年）、
# XAU=5184 行（2006 起）——800 天默认窗远不触及上限（r8 M-6 补证）。
# 腾讯（320 行上限 12-25/26 实测）与中证（深度未证）=深度受限
# 语义，维持 r7 I3 严格闸：浅返回弃数据沿链降级。不加闸门降级=防既有病：东财
# 快照钩子给美股票打的 bare 行用北京日戳，幻影日期（如 ET 圣诞 12-25）落在
# 15 行回看窗内 → beg 锚定幻影日 → 该日期永无 K 线 → 旧逻辑每夜弃 fred 数据
# 降级东财（约 15 夜/每次美东假日，与迁源预算初衷相抵）。
WINDOW_COMPLETE_HISTORY_SOURCES = frozenset({"nasdaq", "sina", "fred"})

# 东财 push2his kline 与 push2 快照同票不同单位（2026-11-18 HG00Y 序列断裂案
# 修根，friction 同日条）：101.HG00Y 的 kline 返回美元/磅（5.97），push2 快照/
# 新浪 hf_HG 为美分/磅（629¢ 对拍 COMEX 一致）——序列口径统一美分/磅，东财
# kline 行入库前价格字段 ×100。其余票 kline 与快照同单位（11-12 接线对拍族），
# 无 scale；写入侧另有 market_data_io.filter_unit_break_rows 兜底断点守卫。
EASTMONEY_KLINE_PRICE_SCALE: dict[str, float] = {"HG00Y": 100.0}

# 收盘口径写者指纹（本脚本六族：东财 kline / Nasdaq historical / 新浪全球期货
# 日线 / 腾讯 ifzq / 中证官网 / FRED 单值）。
# 尾部出现任何其他 source（sina/eastmoney/tencent 快照行、source 缺失——补集语义，
# 未来新实时源自动纳入）= 快照钩子的盘中值还占着收盘位待愈合。
KLINE_CLOSE_SOURCES = frozenset({"eastmoney-kline", "nasdaq-historical", "sina-global",
                                 "tencent-kline", "csi-index", "fred"})
# 回看行数上限必须 ≤ upsert_series_rows 的 repair_window（30）：越窗即历史行，
# batch 档默认拒绝覆盖，回拉也白拉（更早的存量走显式 --force 迁移）。
HEAL_LOOKBACK_ROWS = 15


def incremental_beg(rows: list[dict[str, Any]], window_start: str) -> str:
    """增量起点（Q-20261123-08 修根）：beg=尾行日，尾部回看窗内有快照源行则回撤。

    病灶形态（2026-11-23 账本回放坐实，近 10 晚 7 晚 push2his 限流整批失败）：
    某晚 kline 拉取失败 → 该晚日报钩子照写 sina{d} 快照行 → 次晚尾行已是更新的
    快照行，beg 越过 d → d 的盘中值永久占据收盘位（DX 11-12/13/18 孤儿行）。
    回撤后 kline 到货的日期被 batch 档覆盖愈合；kline 尚无该日（美股未收）则
    本次照旧空手，下一晚继续回撤重试——自愈与限流解耦。
    """
    if not rows:
        return window_start
    beg = rows[-1]["date"].replace("-", "")
    if rows[0]["date"].replace("-", "") > window_start:
        beg = window_start  # 浅 series（快照钩子攒几天）：全窗口，原逻辑不变
    stale = [r["date"].replace("-", "") for r in rows[-HEAL_LOOKBACK_ROWS:]
             if r.get("source") not in KLINE_CLOSE_SOURCES]
    if stale:
        beg = min(beg, min(stale))
    return beg


def apply_kline_price_scale(ticker: str, rows: list[dict[str, Any]]) -> None:
    """东财 kline 行价格字段就地 scale（见 EASTMONEY_KLINE_PRICE_SCALE 注记）。

    只动 source="eastmoney-kline" 行（写者指纹过滤，nasdaq/sina 主源行不误伤）；
    volume/amount 量纲不同不 scale。"""
    scale = EASTMONEY_KLINE_PRICE_SCALE.get(ticker)
    if not scale:
        return
    for r in rows:
        if r.get("source") != "eastmoney-kline":
            continue
        for key in ("open", "high", "low", "close"):
            if r.get(key) is not None:
                r[key] = r[key] * scale

SINA_GLOBAL_HISTORY_URL = ("https://stock2.finance.sina.com.cn/futures/api/jsonp.php"
                           "/var%20t=/GlobalFuturesService.getGlobalFuturesDailyKLine")
SINA_HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"),
    "Referer": "https://finance.sina.com.cn",
}


def parse_klines(klines: list[str]) -> list[dict[str, Any]]:
    """`date,open,close,high,low,volume,amount` → series 行（amount 恒非 None=batch 指纹）。"""
    rows: list[dict[str, Any]] = []
    for line in klines:
        parts = line.split(",")
        if len(parts) < 7:
            continue
        try:
            rows.append({
                "date": parts[0],
                "open": float(parts[1]),
                "close": float(parts[2]),
                "high": float(parts[3]),
                "low": float(parts[4]),
                "volume": float(parts[5]),
                "amount": float(parts[6]),
                "source": "eastmoney-kline",
            })
        except ValueError:
            continue  # 坏行跳过（与 read_json_auto ignore_errors 同语义）
    return rows


def fetch_kline_rows(secid: str, beg: str, end: str = "20500101") -> list[dict[str, Any]]:
    """带 1 次重试（datacenter 惯例）。push2his 与 push2 同域共享受 IP 级限流——
    连续大窗口请求会被 RemoteDisconnected（2026-11-09 实测 14 连发后整段断连），
    批量侧防御=票间节流（main 里 --throttle）+ 本函数重试。"""
    params = {
        "secid": secid, "klt": "101", "fqt": "1", "beg": beg, "end": end,
        "fields1": "f1,f2,f3", "fields2": "f51,f52,f53,f54,f55,f56,f57",
    }
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(PUSH2HIS_URL, params=params,
                                headers=EM_PUSH_HEADERS, timeout=15)
            resp.raise_for_status()
            data = resp.json().get("data") or {}
            return parse_klines(data.get("klines") or [])
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            time.sleep(5.0)
    raise RuntimeError(f"push2his 请求失败（含 1 次重试）: {last_exc}")


def parse_nasdaq_history(table_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Nasdaq historical tradesTable.rows → series 行（升序输出）。

    口径：日期 MM/DD/YYYY→ISO；数字自带千分位逗号；指数无成交量（"--"→None）、
    无官方成交额（amount=None）；source="nasdaq-historical"（写者指纹，区别于
    eastmoney-kline 的 amount 恒非 None）。坏行跳过（同 parse_klines 语义）。"""
    rows: list[dict[str, Any]] = []
    for item in table_rows:
        try:
            day = datetime.strptime(str(item["date"]).strip(), "%m/%d/%Y").date().isoformat()
            volume_raw = str(item.get("volume", "--")).replace(",", "").strip()
            rows.append({
                "date": day,
                "open": float(str(item["open"]).replace(",", "")),
                "close": float(str(item["close"]).replace(",", "")),
                "high": float(str(item["high"]).replace(",", "")),
                "low": float(str(item["low"]).replace(",", "")),
                "volume": float(volume_raw) if volume_raw not in ("--", "", "None", "N/A", "n/a") else None,
                "amount": None,
                "source": "nasdaq-historical",
            })
        except (KeyError, ValueError, TypeError):
            continue  # 坏行跳过（与 parse_klines 同语义）
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_nasdaq_history_rows(symbol: str, from_iso: str, to_iso: str) -> list[dict[str, Any]]:
    """Nasdaq 官方指数历史（assetclass=index）。1 次重试（同 fetch_kline_rows）。"""
    params = {"assetclass": "index", "fromdate": from_iso, "todate": to_iso, "limit": "9999"}
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(NASDAQ_HISTORICAL_URL.format(symbol=symbol),
                                params=params, headers=NASDAQ_HEADERS, timeout=30)
            resp.raise_for_status()
            data = resp.json().get("data") or {}
            table = data.get("tradesTable") or {}
            return parse_nasdaq_history(table.get("rows") or [])
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            time.sleep(5.0)
    raise RuntimeError(f"nasdaq historical 请求失败（含 1 次重试）: {last_exc}")


def parse_sina_global_history(payload: str) -> list[dict[str, Any]]:
    """新浪全球期货日线 JSONP（`/*<script>*/\\nvar t=([{...},...]);`）→ series 行（升序）。

    口径：日期 "YYYY-MM-DD" 直用；数值自带引号字符串；现货无量（API 的
    volume/position 恒 "0" → 不入库，与 hf_XAU 快照行 volume null 一致）、
    无官方成交额（amount=None）；source="sina-global"（写者指纹）。坏行跳过
    （同 parse_klines 语义）；JSONP 外壳缺失/数组解析失败返回 []。"""
    start, end = payload.find("["), payload.rfind("]")
    if start < 0 or end <= start:
        return []
    try:
        items = json.loads(payload[start:end + 1])
    except ValueError:
        return []
    rows: list[dict[str, Any]] = []
    for item in items:
        try:
            rows.append({
                "date": str(item["date"]),
                "open": float(item["open"]),
                "close": float(item["close"]),
                "high": float(item["high"]),
                "low": float(item["low"]),
                "volume": None,
                "amount": None,
                "source": "sina-global",
            })
        except (KeyError, ValueError, TypeError):
            continue
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_sina_global_history_rows(symbol: str, from_iso: str, to_iso: str) -> list[dict[str, Any]]:
    """新浪全球期货日线（API 全量返回，本地按回补窗过滤）。1 次重试（同族惯例）。"""
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(SINA_GLOBAL_HISTORY_URL, params={"symbol": symbol},
                                headers=SINA_HEADERS, timeout=30)
            resp.raise_for_status()
            rows = parse_sina_global_history(resp.text)
            return [r for r in rows if from_iso <= r["date"] <= to_iso]
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            time.sleep(5.0)
    raise RuntimeError(f"sina global history 请求失败（含 1 次重试）: {last_exc}")


def parse_tencent_kline(payload: dict[str, Any], code: str) -> list[dict[str, Any]]:
    """ifzq fqkline 响应 data[code].day 数组 → series 行（升序输出）。

    列序 [date, open, close, high, low, volume]（腾讯布局，close 在第 2 列，
    与东财 klines 逗号串的 open/close 位次不同勿混）。amount=None（无官方成交
    额）；source="tencent-kline"（写者指纹）。坏行跳过（同 parse_klines 语义）；
    指数 volume 缺测（"" / "--"）→ None。"""
    table = ((payload.get("data") or {}).get(code) or {})
    rows: list[dict[str, Any]] = []
    for item in table.get("day") or []:
        try:
            volume_raw = str(item[5]).strip()
            rows.append({
                "date": str(item[0]),
                "open": float(item[1]),
                "close": float(item[2]),
                "high": float(item[3]),
                "low": float(item[4]),
                "volume": float(volume_raw) if volume_raw not in ("", "--", "None") else None,
                "amount": None,
                "source": "tencent-kline",
            })
        except (IndexError, ValueError, TypeError):
            continue
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_tencent_kline_rows(code: str, from_iso: str, to_iso: str) -> list[dict[str, Any]]:
    """腾讯 ifzq 日 K。param 六字段 `code,day,start,end,count,fq`——不带日期统一
    `,,,{count}`（usINX/usDJI 带日期参数返回空数组 12-25 实测；hkHSTECH 不带
    返回最新 ~320 行）——全量返回、本地按回补窗过滤（与新浪同模式）。
    【12-25 修复轮实案】param 误写 7 字段（day,,,,320）时 API 静默返回空 day
    数组不报错——字段数=格式契约，测试侧锁死。1 次重试（同族惯例）。"""
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(TENCENT_KLINE_URL,
                                params={"param": f"{code},day,,,320,qfq"},
                                headers=TENCENT_HEADERS, timeout=15)
            resp.raise_for_status()
            rows = parse_tencent_kline(resp.json(), code)
            return [r for r in rows if from_iso <= r["date"] <= to_iso]
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            time.sleep(5.0)
    raise RuntimeError(f"tencent kline 请求失败（含 1 次重试）: {last_exc}")


def parse_csi_index_perf(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """中证官网 index-perf data[] → series 行（升序输出）。

    tradeDate YYYYMMDD→ISO；OHLC 原生 float；tradingVol 单位（张）与东财/腾讯
    volume（手）不同源不混入 → volume/amount 置 None；source="csi-index"（写者
    指纹）。坏行跳过（同 parse_klines 语义）。"""
    rows: list[dict[str, Any]] = []
    for item in payload.get("data") or []:
        try:
            day = str(item["tradeDate"])
            if len(day) != 8 or not day.isdigit():
                raise ValueError(f"tradeDate 非八位数字: {day!r}")
            rows.append({
                "date": f"{day[:4]}-{day[4:6]}-{day[6:]}",
                "open": float(item["open"]),
                "close": float(item["close"]),
                "high": float(item["high"]),
                "low": float(item["low"]),
                "volume": None,
                "amount": None,
                "source": "csi-index",
            })
        except (KeyError, ValueError, TypeError):
            continue
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_csi_index_rows(index_code: str, from_iso: str, to_iso: str) -> list[dict[str, Any]]:
    """中证官网指数表现（发行方官方权威，零 key）。1 次重试（同族惯例）。"""
    last_exc: Exception | None = None
    for attempt in range(2):
        try:
            resp = requests.get(CSI_INDEX_PERF_URL,
                                params={"indexCode": index_code,
                                        "startDate": from_iso.replace("-", ""),
                                        "endDate": to_iso.replace("-", "")},
                                headers={**TENCENT_HEADERS,
                                         "Referer": "https://www.csindex.com.cn/"},
                                timeout=15)
            resp.raise_for_status()
            rows = parse_csi_index_perf(resp.json())
            return [r for r in rows if from_iso <= r["date"] <= to_iso]
        except (requests.RequestException, ValueError) as exc:
            last_exc = exc
            time.sleep(5.0)
    raise RuntimeError(f"csi index-perf 请求失败（含 1 次重试）: {last_exc}")


def parse_fred_csv(text: str) -> list[dict[str, Any]]:
    """fredgraph.csv（`DATE,VALUE` 表头，缺测 "."）→ series 行（升序输出）。

    H.15 日收盘单值序列：OHLC 四字段同值平铺展开（读方只用 close；与东财快照
    percent 制同刻度零换算）。volume/amount 置 None；source="fred"（写者指纹）。
    坏行/缺测行跳过（同 parse_klines 语义）。"""
    rows: list[dict[str, Any]] = []
    for line in text.splitlines()[1:]:  # 首行=表头
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 2 or len(parts[0]) != 10 or parts[0][4] != "-":
            continue
        try:
            value = float(parts[1])
        except ValueError:
            continue  # 缺测 "." / 空值 / 垃圾值同走此分支（r7 Minor 4：显式哨兵已删，float 兜底等价）
        rows.append({"date": parts[0], "open": value, "close": value,
                     "high": value, "low": value, "volume": None,
                     "amount": None, "source": "fred"})
    rows.sort(key=lambda r: r["date"])
    return rows


def fetch_fred_series_rows(series_id: str, from_iso: str, to_iso: str) -> list[dict[str, Any]]:
    """FRED fredgraph.csv 零 key 端点。复用 update_us_liquidity._get_with_retry
    （fd1759d HTTP 层重试韧性：403/429/5xx 退避 + 超时重试）。

    `_get_with_retry` 的契约是「全败抛最后一次原异常」（面向 us_liquidity 自家
    调用方的告警/missing 语义）；本脚本链降级只接 RuntimeError——r7 max 评审
    C1 修根：不包一层则 ^TNX 在 FRED 拒连/超时/403 夜异常直穿、东财尾腿零调用，
    与「失败沿链降级」声明不符（A 席探针护栏下复现）。"""
    try:
        resp = _get_with_retry(FRED_GRAPH_CSV_URL,
                               {"id": series_id, "cosd": from_iso, "coed": to_iso})
    except requests.RequestException as exc:
        raise RuntimeError(f"fred fredgraph.csv 请求失败（重试尽）: {exc}") from exc
    rows = parse_fred_csv(resp.text)
    return [r for r in rows if from_iso <= r["date"] <= to_iso]


def _fetch_chain_source(source: str, ticker: str, beg_iso: str, end_iso: str) -> list[dict[str, Any]]:
    """按源名分发取数（HISTORY_SOURCE_CHAINS 的取数半边；eastmoney 用 beg 紧凑
    格式，其余 ISO）。未知源名=编程错误，直接 KeyError 暴露。"""
    if source == "nasdaq":
        return fetch_nasdaq_history_rows(NASDAQ_HISTORY_SYMBOLS[ticker], beg_iso, end_iso)
    if source == "sina":
        return fetch_sina_global_history_rows(SINA_HISTORY_SYMBOLS[ticker], beg_iso, end_iso)
    if source == "tencent":
        return fetch_tencent_kline_rows(TENCENT_HISTORY_SYMBOLS[ticker], beg_iso, end_iso)
    if source == "csi":
        return fetch_csi_index_rows(CSI_HISTORY_INDICES[ticker], beg_iso, end_iso)
    if source == "fred":
        return fetch_fred_series_rows(FRED_HISTORY_SERIES[ticker], beg_iso, end_iso)
    if source == "eastmoney":
        return fetch_kline_rows(CROSS_ASSET_HISTORY_SECIDS[ticker], beg_iso.replace("-", ""))
    raise ValueError(f"未知历史源: {source!r}")


def update_ticker(data_root: Path, ticker: str, secid: str, *,
                  backfill_days: int = 800, force: bool = False,
                  sink: list[tuple[Path, str]] | None = None,
                 sources_used: set[str] | None = None) -> str:
    """三态 'written' / 'empty' / 'fail'（无锁分支：钩子 16:30 前不与批量同跑，
    锁冲突按 fail 语义计，次日自愈）。主源按 HISTORY_SOURCE_CHAINS[ticker] 链
    取数：非东财源失败/空返回沿链降级（留痕），浅返回按源窗语义分流（全窗源接受、
    深度受限源降级，见 WINDOW_COMPLETE_HISTORY_SOURCES），东财源异常上抛（main
    计 fail）。
    sink 非空时收集 (series 路径, upsert 后尾行日期)——运行账本 data-close 的行
    锚定三元组（batch_ledger 接线）。sources_used 非空时同步收集写入行内 source
    指纹（降级时记的是实际写入的源，而非分发意图，max 评审 M-3）。"""
    path = series_file(data_root, ticker)
    try:
        rows = read_series_rows(path)
    except FileNotFoundError:
        rows = []
    window_start = (date.today() - timedelta(days=backfill_days)).strftime("%Y%m%d")
    if rows and not force:
        # 增量条件=series 首行早于等于窗口起点（历史已完整覆盖回补窗）——快照钩子
        # 攒出的浅 series（首行新、只有几天）必须全窗口拉，否则首次回补只拿增量
        # 1-2 行（2026-11-09 首跑实测踩过：尾行判定区分不了 5 行新票与完整历史）。
        # incremental_beg 再叠加 Q-20261123-08 回撤：尾部残留快照源行一并重拉愈合。
        beg = incremental_beg(rows, window_start)
    else:
        beg = window_start  # 全量 / force：整个回补窗口
    beg_iso = f"{beg[:4]}-{beg[4:6]}-{beg[6:]}"
    end_iso = date.today().isoformat()
    chain = HISTORY_SOURCE_CHAINS.get(ticker, ("eastmoney",))
    fetched: list[dict[str, Any]] = []
    for source in chain:
        errored = False
        if source == "eastmoney":
            # 东财=链尾兜底：异常上抛（如 push2his RemoteDisconnected）由 main
            # 捕获计 fail——沿用「东财炸=fail」既有语义，不吞成 empty
            fetched = _fetch_chain_source(source, ticker, beg_iso, end_iso)
            break
        try:
            fetched = _fetch_chain_source(source, ticker, beg_iso, end_iso)
        except RuntimeError as exc:
            log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史失败: {exc}")
            fetched = []
            errored = True
        else:
            if fetched and fetched[0]["date"] > beg_iso:
                if source in WINDOW_COMPLETE_HISTORY_SOURCES:
                    # 全窗源首行晚于窗起=窗起至首行间无该源数据（美东假日/周末、
                    # 快照钩子北京日戳幻影日期）——r7 复查 M1 修根：接受写入，
                    # 不再误判「深度不足」弃数据降级东财（东财零消耗；^TNX 幻影
                    # 态旧逻辑每夜 1 次东财请求 ×约 15 交易日/每次美东假日）。窗内
                    # stale 行该源日历永无对应日期，接受不漏任何可愈合行。
                    log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史首行 {fetched[0]['date']}"
                        f"晚于窗起 {beg_iso}（窗起至首行间无该源数据：疑似假日/非交易日，"
                        f"或该源历史起点晚于窗起），接受 {len(fetched)} 行")
                else:
                    # 非空但未覆盖窗起（浅源形态：腾讯 usINX/usDJI 全史仅 1 行、
                    # hkHSTECH ~320 行上限，12-26 直连实测）——r7 max 评审 I3 修根：
                    # 非空即断链会让 --force/新建深窗回补与 Q-20261123-08 快照行回撤
                    # 自愈被静默截断。窗口过滤已剔早于 beg 的行，「覆盖」唯一判据=
                    # fetched[0]==beg（日常增量 beg=尾行交易日，健康源必回得出该行，
                    # 不触发本分支）；深度受限源不满足即弃浅数据沿链降级。无后续源
                    # 仍按原语义写入并留痕。
                    nxt = chain[chain.index(source) + 1] if source != chain[-1] else None
                    if nxt:
                        log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史仅 {len(fetched)} 行"
                            f"且首行 {fetched[0]['date']} 晚于窗起 {beg_iso}（深度不足），"
                            f"降级 {SOURCE_DISPLAY[nxt]}")
                        fetched = []
                        continue
                    log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史首行 {fetched[0]['date']}"
                        f"晚于窗起 {beg_iso}（深度不足）且无后续降级源，仍写入")
        if fetched:
            break
        if source != "eastmoney" and not errored:
            # 200+空返回（nasdaq data:null 反爬形态、腾讯 usINX 带日期空数组等）
            # 不算异常但等于该源失效——留痕再降级，防悄悄退化无人察觉
            # （异常失败已在上面留痕，r7 评审 Minor 1：不再重复报「返回空」）
            nxt = chain[chain.index(source) + 1] if source != chain[-1] else None
            if nxt:
                log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史返回空"
                    f"（疑似反爬/无该窗数据），降级 {SOURCE_DISPLAY[nxt]}")
            else:
                log(f"Warning: {ticker} {SOURCE_DISPLAY[source]} 历史返回空且无后续降级源，"
                    "本次未回补")
    if not fetched:
        if not secid:  # 链尾非东财的票（XAUUSD=X 无 secid）——失败如实计 fail
            log(f"Warning: {ticker} 主源失败且无东财降级 secid，本次未回补")
            return "fail"
        return "empty"
    apply_kline_price_scale(ticker, fetched)
    with series_lock(data_root, path.name) as acquired:
        if not acquired:
            log(f"Warning: {ticker} 锁被其它进程持有，本次未更新")
            return "fail"
        changed = upsert_series_rows(path, fetched, writer="batch",
                                     repair=force)  # --force 语义=快照脏数据
                                     # 修复（Q-20261110-08 A 案：显式修复
                                     # 解锁历史行覆盖；默认仅尾部窗可改）
        if sink is not None:
            rows_now = read_series_rows(path)
            if rows_now:
                sink.append((path, rows_now[-1]["date"]))
                if sources_used is not None and rows_now[-1].get("source"):
                    sources_used.add(rows_now[-1]["source"])
    log(f"{ticker}: 拉取 {len(fetched)} 行（beg={beg}，chain={'→'.join(chain)}），合并变更 {changed} 行")
    return "written"


def default_history_tickers() -> list[str]:
    """默认票单=secid 表 ∪ 新浪表，保序去重——HG00Y 两表共有（东财 kline 降级位
    +新浪主源位），裸拼接曾致默认票单 15 条/14 唯一：全量轮新浪双请求、stats ok
    双计、新浪失败夜东财尾腿双倍预算（r7 max 评审 I1）。"""
    return list(dict.fromkeys(
        list(CROSS_ASSET_HISTORY_SECIDS) + list(SINA_HISTORY_SYMBOLS)))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="跨资产票历史日线回补（票级源链主源 + 东财兜底，Q-20261109-04 / Q-20261225-02）")
    parser.add_argument("--backfill", type=int, default=800,
                        help="回补窗口天数（默认 800≈3.3 年；首次全量与 --force 都按此窗口）")
    parser.add_argument("--tickers", help=f"逗号分隔子集，只接受 "
                        f"{sorted({**CROSS_ASSET_HISTORY_SECIDS, **SINA_HISTORY_SYMBOLS})}")
    parser.add_argument("--force", action="store_true",
                        help="忽略 series 尾行、重拉整个回补窗口，并解锁历史行"
                             "字段覆盖（快照脏数据修复用；Q-20261110-08 A 案）")
    parser.add_argument("--throttle", type=float, default=3.0,
                        help="票间间隔秒数（push2his IP 级限流防御，默认 3.0）")
    args = parser.parse_args(argv)
    allowed = {**CROSS_ASSET_HISTORY_SECIDS, **SINA_HISTORY_SYMBOLS}
    if args.tickers is not None:  # r8 M-10：空串也走白名单校验 fail-loud（旧 `if args.tickers` 把 --tickers "" 静默放成全量 14 票）
        tickers = []
        for raw in args.tickers.split(","):
            ticker = raw.strip().upper()
            if ticker not in allowed:
                parser.error(f"--tickers 只接受 {sorted(allowed)}（得到 {raw!r}）")
            tickers.append(ticker)
        # r7 复查 M7：白名单路径与默认票单（I1）同病理——`--tickers HG00Y,HG00Y`
        # 曾双请求双计 ok，保序去重收口
        tickers = list(dict.fromkeys(tickers))
    else:
        tickers = default_history_tickers()
    from market_data_io import resolve_data_root

    data_root = resolve_data_root()
    from batch_ledger import close_batch, open_batch

    run_id = open_batch("batch-crossasset", data_root)
    written: list[tuple[Path, str]] = []
    used: set[str] = set()  # 实际写入行内 source 指纹（含降级路径的真实源，max 评审 M-3）
    failed_tickers: list[str] = []
    stats = {"ok": 0, "skip": 0, "fail": 0}
    for idx, ticker in enumerate(tickers):
        secid = CROSS_ASSET_HISTORY_SECIDS.get(ticker, "")
        try:
            outcome = update_ticker(data_root, ticker, secid,
                                    backfill_days=args.backfill, force=args.force,
                                    sink=written,
                                    sources_used=used)
        except Exception as exc:  # noqa: BLE001 — 单票失败不中断
            outcome = "fail"
            log(f"Warning: {ticker} 回补失败: {exc}")
        if outcome == "written":
            stats["ok"] += 1
        elif outcome == "fail":
            stats["fail"] += 1
            failed_tickers.append(ticker)
        else:
            stats["skip"] += 1
        if idx < len(tickers) - 1 and args.throttle > 0:
            time.sleep(args.throttle)
    log(f"cross-asset-history 汇总: {stats}")
    close_batch(run_id, written, data_root, sources=sorted(used),
                missing=[{"item": t, "reason": "cross-asset batch update fail"}
                         for t in failed_tickers])
    return 1 if stats["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
