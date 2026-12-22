"""国内流动性时序（Q-20261109-04 出界项 C3）：Shibor + 中国国债收益率 + 社融增量。

- Shibor 隔夜/1 周：东财 datacenter `RPT_IMP_INTRESTRATEN`（零 key，与财报日历
  同构：EM_DC_BASE_URL + EM_DC_HEADERS + 2 次重试 + success 校验）。DR007 严格口径
  （存款类机构质押回购加权）与 M2 本期不接——Shibor-1W 为信用拆借口径，与质押
  回购存在口径差，仪表读数须带此注记。
- 中国 10 年期国债收益率（Q-20261113-04）：东财 datacenter `RPTA_WEB_TREASURYYIELD`
  （零 key，同一 datacenter 通道；中债估值口径 EOD 日频，T+1 发布——与 ^TNX 实时
  快照不同源不同步，仪表两行并列不互为备份）。同报表另有 CN 2/30Y 与 US 各期限
  字段，需要时按 CN_TREASURY_INDICATORS 扩。
- 社融增量（月度）：MOFCOM `POST /datamofcom/front/gnmy/shrzgmQuery`（零 key，
  akshare macro_china_shrzgm 同源端点）。gov 站 TLS/改版风险高于东财——**失败只
  告警不阻塞 Shibor，退出码不因社融失败而非零**（降级语义，同「没配降级不报错」）。
- 写入走 save_custom_data.append_record（同 (series,date) 拒绝=幂等；旧日期已
  存在按 skip 计，不静默重写人工数据）。
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

import requests

from fetch_market_data import DEFAULT_TIMEOUT, EM_DC_BASE_URL, EM_DC_HEADERS
from mootdx_source import log
from save_custom_data import append_record

# 东财 datacenter 拆借利率的期限码（akshare rate_interbank 同源映射：隔夜=001、1周=101）
SHIBOR_INDICATORS = {
    "shibor-overnight": ("001", "Shibor 隔夜", "%"),
    "shibor-1w": ("101", "Shibor 1周", "%"),
}

# 东财 datacenter 中美国债收益率报表的期限字段（akshare bond_zh_us_rate 同源映射；
# 2026-11-13 实测 9,387 行回溯至 1990——但 pageSize=500 只拉最近 500 行滚动窗，深史不回补；只取 CN 10Y，其余按需扩）
CN_TREASURY_INDICATORS = {
    "cn-10y-treasury": ("EMM00166466", "中国10年期国债收益率", "%"),
}

MOFCOM_SFR_URL = "https://data.mofcom.gov.cn/datamofcom/front/gnmy/shrzgmQuery"
MOFCOM_HEADERS = {"User-Agent": "Mozilla/5.0"}

# 转债市场估值聚合（2026-12-16 接线，R20261216-02 / Q-20261216-02②）：主源=集思录
# webapi cb list（webapi/cb/list POST，**免登录可用**、单次返回全市场逐券
# price/convert_value/premium_rt/dblow/ytm_rt）。两道工程事实（12-16 实案留痕）：
# ① urllib/requests 会被 jisilu 的 TLS 指纹拦截（SSLEOFError），subprocess curl 可通
# ——取数走 curl + 2 次重试；② 东财 datacenter RPT_BOND_CB_LIST 的估值字段是静态
# 占位值（CURRENT_BOND_PRICE=None/TRANSFER_PREMIUM_RATIO=100 满天飞），禁作估值源。
# 可选升级：config/jisilu.env 写 CB_JSL_COOKIE=<登录 cookie>（不入 git）→ 请求带
# Cookie，取 bond_value/option_value 等登录级字段并提高稳定性；缺省无 cookie 跑
# 免登录口径。中位数口径为自算聚合，与券商「百元溢价率」（溢价率×平价回归取
# 平价=100，国盛法）口径不同，引用不混标；band 90-110 中位是其代理。锚定交易日读
# 本地 series 尾行（data/market/series/511380.SH.jsonl，18:10 链内 batch-series
# 先行落库）；盘中闸门与 update_money_etf_premium 同口径（锚=今日且 <15:05 不落盘）。
JSL_CB_LIST_URL = "https://www.jisilu.cn/webapi/cb/list/"
JSL_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
CB_COOKIE_ENV_FILE = "jisilu.env"  # config/<file>，键名 CB_JSL_COOKIE（可选）
CB_METRIC_SERIES = {
    "cb-price-median": ("price_median", "转债价格中位数", "元"),
    "cb-premium-median": ("premium_median", "转债转股溢价率中位数", "%"),
    "cb-premium-band-median": ("premium_band_median", "转债溢价率中位数(平价90-110带)", "%"),
    "cb-parity-median": ("parity_median", "转债转股价值(平价)中位数", "元"),
    "cb-ytm-median": ("ytm_median", "转债YTM中位数", "%"),
}


def _dc_get_json(url: str, label: str) -> dict[str, Any]:
    """datacenter GET + 2 次重试 + success 校验（Shibor/国债收益率共用）。"""
    payload: dict[str, Any] | None = None
    for attempt in range(2):  # datacenter 惯例：带头偶发抖动，重试一次通常即好
        try:
            resp = requests.get(url, timeout=DEFAULT_TIMEOUT, headers=EM_DC_HEADERS)
            resp.raise_for_status()
            payload = resp.json()
            break
        except (requests.RequestException, ValueError) as exc:
            if attempt == 0:
                time.sleep(1.0)
                continue
            raise RuntimeError(f"{label} datacenter 请求失败: {exc}") from exc
    if not isinstance(payload, dict):
        raise RuntimeError(f"{label} datacenter 响应非对象: {type(payload).__name__}")
    if not payload.get("success"):
        raise RuntimeError(f"{label} datacenter 响应 success 非 truthy")
    return payload


def _dc_rows(payload: dict[str, Any], date_key: str, value_key: str) -> list[dict[str, str]]:
    """datacenter 行通用清洗：日期截前 10 位、非数值剔除、倒序转正序。"""
    rows = (payload.get("result") or {}).get("data") or []
    out = []
    for item in rows:
        day = str(item.get(date_key) or "")[:10]
        value = item.get(value_key)
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day) and isinstance(value, (int, float)) and not isinstance(value, bool):
            out.append({"date": day, "value": float(value)})
    out.reverse()  # 请求倒序 → 落盘正序
    return out


def fetch_shibor_rows(indicator_id: str) -> list[dict[str, str]]:
    """东财 datacenter 拆借利率 → [{date, value}]（正序；REPORT_DATE 取前 10 位）。"""
    url = (f"{EM_DC_BASE_URL}?reportName=RPT_IMP_INTRESTRATEN"
           "&columns=REPORT_DATE,REPORT_PERIOD,IR_RATE,CHANGE_RATE"
           f"&filter=%28MARKET_CODE%3D%22001%22%29%28CURRENCY_CODE%3D%22CNY%22%29"
           f"%28INDICATOR_ID%3D%22{indicator_id}%22%29"
           "&pageNumber=1&pageSize=500&sortColumns=REPORT_DATE&sortTypes=-1"
           "&source=WEB&client=WEB")
    return _dc_rows(_dc_get_json(url, "Shibor"), "REPORT_DATE", "IR_RATE")


def fetch_cn_treasury_rows(field: str) -> list[dict[str, str]]:
    """东财 datacenter 中美国债收益率 → [{date, value}]（正序；SOLAR_DATE 取前 10 位）。

    中债估值口径 EOD（非实时）：最新行 T 或 T+1 发布，缺当日行属正常不是断连。"""
    url = (f"{EM_DC_BASE_URL}?reportName=RPTA_WEB_TREASURYYIELD"
           f"&columns=SOLAR_DATE%2C{field}"
           "&pageNumber=1&pageSize=500&sortColumns=SOLAR_DATE&sortTypes=-1"
           "&source=WEB&client=WEB")
    return _dc_rows(_dc_get_json(url, "中国国债收益率"), "SOLAR_DATE", field)


def fetch_social_financing_rows() -> list[dict[str, str]]:
    """MOFCOM 社融增量 → [{period, value}]（akshare 同源字段 tiosfs，单位亿元）。"""
    resp = requests.post(MOFCOM_SFR_URL, headers=MOFCOM_HEADERS, timeout=DEFAULT_TIMEOUT)
    resp.raise_for_status()
    data = resp.json()
    if not isinstance(data, list):
        raise RuntimeError(f"MOFCOM 社融响应非数组: {type(data).__name__}")
    out = []
    for item in data:
        month = str(item.get("date") or "")  # 形如 201501 / 2015-01
        m = re.fullmatch(r"(\d{4})-?(\d{2})", month)
        value = item.get("tiosfs")
        if m and isinstance(value, (int, float)) and not isinstance(value, bool):
            out.append({"period": f"{m.group(1)}-{m.group(2)}", "value": float(value)})
    out.sort(key=lambda x: x["period"])
    return out


def _append_many(data_root: Path, *, series: str, name: str, unit: str, source: str,
                 items: list[dict[str, Any]],
                 sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    """逐条 append；同日已存在=幂等 skip（人工数据不静默重写）。
    sink 非空时收集实际写入的 (文件, 行日期)——运行账本 data-close（batch_ledger）。"""
    stats = {"imported": 0, "skipped": 0}
    for item in items:
        try:
            path = append_record(data_root, series=series, name=name,
                                 date=item["date"], value=item["value"], unit=unit,
                                 source=source, period=item.get("period"),
                                 note=item.get("note"))
            stats["imported"] += 1
            if sink is not None:
                # 社融月度行 date=YYYY-MM，账本锚须完整日期（run_archive 行锚定走
                # fromisoformat）——补 -01；行内 date 不可解析被 row_anchor_hash 保守
                # 计入 = 截至本次写入的整文件哈希语义，保护不缩水（max 评审 I-1）
                anchor = (f"{item['date']}-01" if len(str(item["date"])) == 7
                          else item["date"])
                sink.append((path, anchor))
        except ValueError as exc:
            if "已有" in str(exc):
                stats["skipped"] += 1
            else:
                raise
    log(f"{series}: {stats}")
    return stats


def update_shibor(data_root: Path,
                   sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    total = {"imported": 0, "skipped": 0}
    for series, (indicator_id, name, unit) in SHIBOR_INDICATORS.items():
        rows = fetch_shibor_rows(indicator_id)
        if not rows:
            raise RuntimeError(f"{series} datacenter 返回 0 条有效行")
        stats = _append_many(data_root, series=series, name=name, unit=unit,
                             source="eastmoney-datacenter", items=rows, sink=sink)
        for key in total:
            total[key] += stats[key]
    return total


def update_cn_treasury(data_root: Path,
                       sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    total = {"imported": 0, "skipped": 0}
    for series, (field, name, unit) in CN_TREASURY_INDICATORS.items():
        rows = fetch_cn_treasury_rows(field)
        if not rows:
            raise RuntimeError(f"{series} datacenter 返回 0 条有效行")
        stats = _append_many(data_root, series=series, name=name, unit=unit,
                             source="eastmoney-datacenter", items=rows, sink=sink)
        for key in total:
            total[key] += stats[key]
    return total


def update_social_financing(data_root: Path,
                             sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    rows = fetch_social_financing_rows()
    if not rows:
        raise RuntimeError("MOFCOM 社融返回 0 条有效行")
    return _append_many(data_root, series="social-financing", name="社会融资规模增量",
                        unit="亿元", source="mofcom",
                        items=[{"date": r["period"], "period": r["period"],
                                "value": r["value"]} for r in rows], sink=sink)


def _load_jsl_cookie(config_dir: Path | None = None) -> str | None:
    """config/jisilu.env 读 CB_JSL_COOKIE（可选；文件不存在/键缺失=None）。

    utf-8-sig：兼容带 BOM 首行的编辑器保存（BOM 会使 startswith 键匹配静默失败
    且与「未配置」不可区分——2026-12-21 评审 r5 A-M6）。"""
    base = config_dir if config_dir is not None else Path("config")
    path = base / CB_COOKIE_ENV_FILE
    if not path.exists():
        return None
    try:
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line.startswith("CB_JSL_COOKIE="):
                val = line.split("=", 1)[1].strip().strip('"').strip("'")
                return val or None
    except OSError:
        return None
    return None


def _jsl_post(url: str, cookie: str | None, attempts: int = 3,
              timeout: int = 25) -> dict[str, Any]:
    """jisilu webapi POST（subprocess curl——TLS 指纹挡 urllib/requests，12-16 实案）；
    2 次退避重试，响应 code 非 200 视为失败（登录墙/限流）。"""
    last_exc: Exception | None = None
    for attempt in range(attempts):
        cmd = ["curl", "-s", "-m", str(timeout), "-X", "POST",
               "-A", JSL_UA,
               "-H", "Referer: https://www.jisilu.cn/data/cbnew/#index",
               "-H", "X-Requested-With: XMLHttpRequest"]
        if cookie:
            cmd += ["-H", f"Cookie: {cookie}"]
        cmd.append(url)
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  timeout=timeout + 5)
            if proc.returncode == 0 and proc.stdout.strip():
                payload = json.loads(proc.stdout)
                if isinstance(payload, dict) and payload.get("code") == 200:
                    return payload
                last_exc = RuntimeError(
                    f"jisilu webapi code={payload.get('code') if isinstance(payload, dict) else '非对象'}"
                    "（登录墙/限流：免登录口径失败时在 config/jisilu.env 配 CB_JSL_COOKIE）")
            else:
                last_exc = RuntimeError(
                    f"jisilu webapi curl exit={proc.returncode} stderr={proc.stderr[:120]}")
        except (subprocess.TimeoutExpired, ValueError, OSError) as exc:
            last_exc = exc
        if attempt < attempts - 1:
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"集思录转债列表拉取失败: {last_exc}")


def fetch_cb_bonds(config_dir: Path | None = None) -> list[dict[str, Any]]:
    """集思录 webapi 全市场转债行（免登录口径；cookie 可选升级登录级字段）。"""
    payload = _jsl_post(JSL_CB_LIST_URL, _load_jsl_cookie(config_dir))
    rows = payload.get("data") or []
    if not rows:
        raise RuntimeError("集思录转债列表返回 0 行")
    return rows


def active_cb_quotes(bonds: list[dict[str, Any]]) -> list[tuple[float, float, float, float]]:
    """估值有效四元组 (现价, 转股价值/平价, 转股溢价率%, YTM%)；脏值/占位剔除
    （premium 复位段 ±90 带外剔除；jisilu 行含停牌券=末价，EOD 中位含入为常态口径）。"""
    out: list[tuple[float, float, float, float]] = []
    for b in bonds:
        price, parity, prem, ytm = (b.get("price"), b.get("convert_value"),
                                    b.get("premium_rt"), b.get("ytm_rt"))
        vals: list[float] = []
        for v in (price, parity, prem, ytm):
            if not isinstance(v, (int, float)) or isinstance(v, bool) \
                    or not math.isfinite(float(v)):
                break
            vals.append(float(v))
        if len(vals) < 4:
            continue
        price, parity, prem, ytm = vals
        if price <= 20 or parity <= 0 or not -90.0 < prem < 500.0:
            continue  # 价位/平价/溢价率异常行（含登录墙占位值）剔除
        out.append((price, parity, prem, ytm))
    return out


def compute_cb_metrics(quotes: list[tuple[float, float, float, float]], trade_date: str,
                       n_total: int) -> dict[str, Any]:
    """五指标聚合（中位数；band=平价 90-110 带内溢价率中位，百元溢价率代理；
    YTM 中位=类债腿读数，EXP-20261111-02 息差锚的转债版）。"""

    def _median(xs: list[float]) -> float | None:
        s = sorted(xs)
        n = len(s)
        if not n:
            return None
        return s[n // 2] if n % 2 else round((s[n // 2 - 1] + s[n // 2]) / 2, 4)

    price_med = _median([q[0] for q in quotes])
    prem_med = _median([q[2] for q in quotes])
    parity_med = _median([q[1] for q in quotes])
    ytm_med = _median([q[3] for q in quotes])
    band_med = _median([q[2] for q in quotes if 90.0 <= q[1] <= 110.0])
    if None in (price_med, prem_med, parity_med, ytm_med, band_med):
        if band_med is None:
            # r5 A-M9：band 空集与总样本不足是两回事，文案区分
            raise RuntimeError(
                f"转债估值聚合: 平价 90-110 带内无有效样本（总有效 n={len(quotes)}）")
        raise RuntimeError(f"转债估值聚合样本不足: n={len(quotes)}")
    return {"date": trade_date, "n": len(quotes), "n_total": n_total,
            "price_median": round(float(price_med), 4),
            "premium_median": round(float(prem_med), 4),
            "premium_band_median": round(float(band_med), 4),
            "parity_median": round(float(parity_med), 4),
            "ytm_median": round(float(ytm_med), 4)}


def _anchor_trade_date(data_root: Path) -> str:
    """最近已入库交易日 = 511380 series 尾行日期（18:10 链内 batch-series 先行落库）；
    series 缺失时退回今日（周末锚回退依赖 batch-series 先行，此为兜底）。"""
    path = data_root / "market" / "series" / "511380.SH.jsonl"
    if path.exists():
        try:
            lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if lines:
                return str(json.loads(lines[-1]).get("date") or "")
        except (ValueError, OSError):
            pass
    return date.today().isoformat()


def update_cb_valuation(data_root: Path,
                        sink: list[tuple[Path, str]] | None = None) -> dict[str, int]:
    now = datetime.now()
    weekday = now.weekday() < 5
    anchor = _anchor_trade_date(data_root)
    # 快照价永远是「当下」价：交易日盘中（<15:05）一律不落盘；交易日收盘后要求
    # series 已先行落库（锚=今日）才写；周末/节假日快照冻结在上一交易日收盘，
    # 锚=series 尾行天然一致，放行。
    if weekday and (now.hour, now.minute) < (15, 5):
        log("转债估值：盘中闸门（交易日 <15:05）跳过——快照价为盘中值不落盘")
        return {"imported": 0, "skipped": 0}
    if weekday and anchor != now.date().isoformat():
        # 单一时间源（now）：不用 date.today()——真时钟与 mock 的 now 脱钩会造出
        # 「只在接线当天能过」的时钟炸弹（2026-12-21 评审 r5 C-1，12-17 起必红）。
        log(f"转债估值：锚不一致（series 尾={anchor} ≠ 今日）跳过——等 batch-series 先行落库")
        return {"imported": 0, "skipped": 0}
    if not anchor:
        anchor = now.date().isoformat()
    bonds = fetch_cb_bonds(config_dir=data_root.parent / "config")
    quotes = active_cb_quotes(bonds)
    metrics = compute_cb_metrics(quotes, anchor, n_total=len(bonds))
    if len(quotes) < 100:
        # 免登录口径=游客仅前 30 条排行（webapi prompt 原话，12-16 实案）——头部排行
        # 中位数 ≠ 全市场中位，落盘会污染未来分位读数。防有偏闸门：样本不足直接拒绝。
        # 两分支文案区分「未配置」与「已配置未生效」（r5 A-M5：生产 cookie 已配 5 天
        # 仍免登录，旧文案会把排障带偏）。
        if _load_jsl_cookie(data_root.parent / "config") is not None:
            raise RuntimeError(
                f"集思录已配置 CB_JSL_COOKIE 但仍按游客口径返回排行头部"
                f"（有效 n={metrics['n']}/{metrics['n_total']}<100）——cookie 可能已过期、"
                "被限流或复制不完整，请重新复制浏览器 Cookie 请求头整串后重试；本序列不落盘")
        raise RuntimeError(
            f"集思录免登录口径仅返回排行头部（有效 n={metrics['n']}/{metrics['n_total']}<100），"
            "全市场中位数需登录列表——在 config/jisilu.env 配置 CB_JSL_COOKIE"
            "（免费注册后复制浏览器 Cookie 请求头整串）后重试；未配置前本序列不落盘")
    note = f"n={metrics['n']}/{metrics['n_total']}"
    total = {"imported": 0, "skipped": 0}
    for series, (key, name, unit) in CB_METRIC_SERIES.items():
        stats = _append_many(data_root, series=series, name=name, unit=unit,
                             source="jisilu-webapi",
                             items=[{"date": metrics["date"], "value": metrics[key],
                                     "note": note}], sink=sink)
        for k in total:
            total[k] += stats[k]
    log(f"转债估值 @{anchor}: 价格中位 {metrics['price_median']} / 溢价率中位 "
        f"{metrics['premium_median']}% / band 中位 {metrics['premium_band_median']}% / "
        f"平价中位 {metrics['parity_median']} / YTM 中位 {metrics['ytm_median']}% ({note})")
    return total


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="国内流动性时序更新（Shibor+中国国债收益率+社融+转债估值聚合）")
    parser.add_argument("--only", choices=["shibor", "cn10y", "social", "cb", "all"],
                        default="all")
    args = parser.parse_args(argv)
    from market_data_io import resolve_data_root

    data_root = resolve_data_root()
    from batch_ledger import close_batch, open_batch

    run_id = open_batch("batch-liquidity", data_root)
    written: list[tuple[Path, str]] = []
    used: set[str] = set()  # 实际写入的系列才记源（max 评审 M-3）
    fail = False
    missing: list[dict] = []
    if args.only in ("shibor", "all"):
        try:
            update_shibor(data_root, sink=written)
            used.add("eastmoney-datacenter")
        except Exception as exc:  # noqa: BLE001
            fail = True
            missing.append({"item": "shibor", "reason": str(exc)})
            log(f"Warning: Shibor 更新失败: {exc}")
    if args.only in ("cn10y", "all"):
        try:
            update_cn_treasury(data_root, sink=written)
            used.add("eastmoney-datacenter")
        except Exception as exc:  # noqa: BLE001 — 同 Shibor：东财主通道失败=非零
            fail = True
            missing.append({"item": "cn10y", "reason": str(exc)})
            log(f"Warning: 中国国债收益率更新失败: {exc}")
    if args.only in ("social", "all"):
        try:
            update_social_financing(data_root, sink=written)
            used.add("mofcom")
        except Exception as exc:  # noqa: BLE001 — 降级语义：社融失败不连坐 Shibor/退出码
            missing.append({"item": "social-financing", "reason": str(exc)})
            log(f"Warning: 社融更新失败（不阻塞，下次重试）: {exc}")
    if args.only in ("cb", "all"):
        try:
            update_cb_valuation(data_root, sink=written)
            used.add("jisilu-webapi")  # r5 I-1：账本记实际写入源（原 copy cn10y 的 eastmoney-datacenter 系错标）
        except Exception as exc:  # noqa: BLE001 — 降级语义：转债估值失败不连坐主链退出码
            missing.append({"item": "cb-valuation", "reason": str(exc)})
            log(f"Warning: 转债估值聚合更新失败（不阻塞，下次重试）: {exc}")
    close_batch(run_id, written, data_root, sources=sorted(used), missing=missing)
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
