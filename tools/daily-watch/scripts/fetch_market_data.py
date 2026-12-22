from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from threading import Lock, local as thread_local
from typing import Any, Callable, Iterable

import requests
import yaml
from dotenv import dotenv_values
from workspace_paths import (
    read_user_text,
    find_workspace_root,
    resolve_config_dir,
    resolve_config_path,
    resolve_env_path,
    resolve_watchlist_path,
)

from mootdx_source import fetch_mootdx_quote, fetch_mootdx_quotes, is_mootdx_ticker
from secret_mask import sanitize_secrets

# Windows 控制台可能默认 cp1252/GBK，统一 UTF-8 输出避免中文触发 UnicodeEncodeError
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# FMP 2025-08-31 起新账户只认 /stable 现行端点（/api/v3 遗留端点对新户 403；
# 批量 symbol 是付费档特性 402，免费档逐只调用），2026-12-09 随 D-C 换钥匙迁移。
FMP_BASE_URL = "https://financialmodelingprep.com/stable"
EM_DC_BASE_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
# 东财 datacenter 反爬：无 UA/Referer 直接静默断连（空响应体，非错误码）；
# 且偶发在带头的请求上抖动，重试一次通常即好（2026-11-05 接预约披露日历时实测）。
EM_DC_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "Referer": "https://data.eastmoney.com/",
}
DEFAULT_TIMEOUT = 20
DEFAULT_THRESHOLDS = {
    "large_cap_move": 3.0,
    "small_cap_move": 7.0,
}
REQUIRED_WATCHLIST_COLUMNS = ("ticker", "name", "market", "market cap", "category")
OPTIONAL_WATCHLIST_COLUMNS = ("tier", "hypothesis", "notes")
CN_SUFFIXES = (".SH", ".SZ")
HK_SUFFIX = ".HK"
YFINANCE_IMPORT_WARNING_LOCK = Lock()
_YFINANCE_IMPORT_WARNING_EMITTED = False


# requests 异常字符串内嵌完整请求 URL——FMP apikey= / Finnhub token= / EOD api_token=
# 都是明文钥匙参数，落 stderr 前在中心打印点统一掩码（2026-12-09 stable 迁移实测
# 402 错误把钥匙打进 stderr 后修根；含回环形态：degradations 的 error 字段同掩）。
# 掩码正则单一实现在 secret_mask.py（12-09 评审 r2 m3 三份同构合一）。


def log(message: str) -> None:
    print(sanitize_secrets(message), file=sys.stderr, flush=True)


# ---------------------------------------------------------------------------
# 结构化降级收集（spec §3.3 拍板 #2 ①：stderr 降级原因进 payload meta）
# ---------------------------------------------------------------------------

_DEG_LOCAL = thread_local()


def _note_fetch_failure(ticker: str, source: str, reason: str) -> None:
    """fetcher 内部吞掉的异常原因 → 线程局部缓冲；仅缓冲激活时记录，行为零改变。

    缓冲由 fetch_fallback_quote 激活（每个 worker 线程一个 ticker 一轮链），
    链收口时与「哪一环未命中」合并成 meta.quotes.degradations 条目。
    入口单点过 sanitize_secrets（12-09 评审 r2 I1）：同一异常文本经 log() 已掩，
    但 degradations[].reason 会原样进 stdout JSON 的 meta 副本——落盘面由
    persist/run_archive 写入端兜底，stdout 面在这里掩。
    """
    buf = getattr(_DEG_LOCAL, "failures", None)
    if buf is not None:
        buf.append((str(ticker), source, sanitize_secrets(reason)))

def load_config(config_path: Path) -> dict[str, Any]:
    data = yaml.safe_load(read_user_text(config_path)) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Expected a mapping in {config_path}")
    return data


def load_env_file(env_path: Path) -> None:
    raw_text = read_user_text(env_path)
    parsed = dotenv_values(stream=StringIO(raw_text))
    for key, value in parsed.items():
        if value is not None and key not in os.environ:
            os.environ[key] = value


def usable_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or value.lower().startswith("your_"):
        return ""
    return value


def load_env(env_path: Path) -> dict[str, str]:
    if env_path.is_file():
        load_env_file(env_path)
    else:
        log(f"Warning: {env_path} not found")
    return {
        "FMP_API_KEY": usable_env("FMP_API_KEY"),
        "TUSHARE_TOKEN": usable_env("TUSHARE_TOKEN"),
        "FINNHUB_API_KEY": usable_env("FINNHUB_API_KEY"),
        "EOD_API_KEY": usable_env("EOD_API_KEY"),
        "ENABLE_YFINANCE": os.environ.get("ENABLE_YFINANCE", "").strip(),
        "DISABLE_MOOTDX": os.environ.get("DISABLE_MOOTDX", "").strip(),
    }


def normalize_header(value: str) -> str:
    return re.sub(r"\s+", " ", value.strip().lower())


def parse_markdown_row(line: str) -> list[str] | None:
    stripped = line.strip()
    if not stripped.startswith("|") or not stripped.endswith("|"):
        return None
    return [cell.strip() for cell in stripped.strip("|").split("|")]


def is_separator_row(cells: Iterable[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", cell.replace(" ", "")) for cell in cells)


def parse_watchlist(watchlist_path: Path) -> list[dict[str, str]]:
    if not watchlist_path.is_file():
        raise FileNotFoundError(f"Watchlist file not found: {watchlist_path}")

    entries: list[dict[str, str]] = []
    headers: list[str] | None = None

    for line_number, line in enumerate(read_user_text(watchlist_path).splitlines(keepends=True), start=1):
        cells = parse_markdown_row(line)
        if cells is None:
            headers = None
            continue

        normalized = [normalize_header(cell) for cell in cells]
        if headers is None:
            if all(column in normalized for column in REQUIRED_WATCHLIST_COLUMNS):
                headers = list(normalized)
            continue

        if is_separator_row(cells):
            continue

        if len(cells) != len(headers):
            log(
                f"Warning: skipping malformed watchlist row at {watchlist_path}:{line_number}"
            )
            continue

        row = dict(zip(headers, cells))
        ticker = row["ticker"].strip().upper()
        if not ticker:
            continue

        entries.append(
            {
                "ticker": ticker,
                "name": row["name"].strip(),
                "market": row["market"].strip(),
                "market_cap": row["market cap"].strip(),
                "category": row["category"].strip(),
                "tier": row.get("tier", "").strip().upper(),
                "hypothesis": row.get("hypothesis", "").strip(),
                "notes": row.get("notes", "").strip(),
            }
        )

    if not entries:
        log(f"Warning: no watchlist entries found in {watchlist_path}")
    return entries


def parse_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)

    text = (
        str(value)
        .strip()
        .replace("%", "")
        .replace(",", "")
        .replace("$", "")
    )
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def request_json(url: str) -> Any:
    response = requests.get(url, timeout=DEFAULT_TIMEOUT)
    response.raise_for_status()
    return response.json()


def _stable_to_v3(row: dict[str, Any]) -> dict[str, Any]:
    """stable 端点字段名对齐 v3 下游读取面（quote/profile 两条链共用）。"""
    if "changesPercentage" not in row and "changePercentage" in row:
        row["changesPercentage"] = row["changePercentage"]
    if "mktCap" not in row and "marketCap" in row:
        row["mktCap"] = row["marketCap"]
    if "exchangeShortName" not in row and "exchange" in row:
        row["exchangeShortName"] = row["exchange"]
    return row


def fetch_fmp_quote_single(ticker: str, api_key: str) -> list[dict[str, Any]]:
    url = f"{FMP_BASE_URL}/quote?symbol={ticker}&apikey={api_key}"
    payload = request_json(url)
    if isinstance(payload, list):
        return [_stable_to_v3(row) for row in payload if isinstance(row, dict)]
    log(f"Warning: unexpected FMP quote response for {ticker}: {payload}")
    return []


def fetch_fmp_quotes(tickers: list[str], api_key: str, max_workers: int) -> list[dict[str, Any]]:
    if not tickers:
        return []
    if not api_key:
        log("Warning: FMP_API_KEY not set, skipping FMP quote requests")
        return []

    # stable 免费档批量 symbol 是付费特性（402），退化为逐只并发；quota 按只计数。
    quotes: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(tickers))) as executor:
        futures = {
            executor.submit(fetch_fmp_quote_single, ticker, api_key): ticker
            for ticker in tickers
        }
        for future in as_completed(futures):
            ticker = futures[future]
            try:
                quotes.extend(future.result())
            except Exception as exc:  # noqa: BLE001
                log(f"Warning: failed to fetch FMP quote for {ticker}: {exc}")
    return quotes


def load_tushare_client(token: str) -> Any | None:
    if not token:
        return None
    try:
        import tushare as ts  # type: ignore
    except ImportError as exc:
        log(f"Warning: tushare is not installed, skipping CN/HK quotes: {exc}")
        return None

    try:
        return ts.pro_api(token)
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: failed to initialize tushare client: {exc}")
        return None


_TUSHARE_CLIENT_CACHE: dict[str, Any] = {}
_TUSHARE_CLIENT_LOCK = Lock()


def get_cached_tushare_client(token: str) -> Any | None:
    """按 token 缓存 tushare client，降级链逐票调用时不再重复初始化。"""
    if not token:
        return None
    with _TUSHARE_CLIENT_LOCK:
        cached_token = _TUSHARE_CLIENT_CACHE.get("token")
        if cached_token != token or "client" not in _TUSHARE_CLIENT_CACHE:
            client = load_tushare_client(token)
            if client is None:
                return None
            _TUSHARE_CLIENT_CACHE["token"] = token
            _TUSHARE_CLIENT_CACHE["client"] = client
        return _TUSHARE_CLIENT_CACHE["client"]


def fetch_tushare_quote(client: Any, ticker: str) -> dict[str, Any] | None:
    end_date = date.today()
    # 14-day window (aligned with fetch_tushare_profile's daily_basic window)
    # so long market holidays such as Spring Festival still contain a session.
    start_date = end_date - timedelta(days=14)
    start_text = start_date.strftime("%Y%m%d")
    end_text = end_date.strftime("%Y%m%d")
    try:
        if ticker.endswith(CN_SUFFIXES):
            frame = client.daily(ts_code=ticker, start_date=start_text, end_date=end_text)
        elif ticker.endswith(HK_SUFFIX):
            frame = client.hk_daily(ts_code=ticker, start_date=start_text, end_date=end_text)
        else:
            return None
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "tushare", str(exc))
        log(f"Warning: tushare request failed for {ticker}: {exc}")
        return None

    if frame is None or frame.empty:
        log(f"Warning: tushare returned no data for {ticker}")
        return None

    latest = frame.sort_values("trade_date", ascending=False).iloc[0]
    return {
        "symbol": ticker,
        "price": parse_float(latest.get("close")),
        "change": parse_float(latest.get("change")),
        "changesPercentage": parse_float(latest.get("pct_chg")),
        "previousClose": parse_float(latest.get("pre_close")),
        "open": parse_float(latest.get("open")),
        "dayHigh": parse_float(latest.get("high")),
        "dayLow": parse_float(latest.get("low")),
        "volume": parse_float(latest.get("vol")),
        "tradeDate": str(latest.get("trade_date", "")),
        "source": "tushare",
    }


def fetch_tushare_quotes(
    tickers: list[str], token: str, max_workers: int
) -> list[dict[str, Any]]:
    if not tickers:
        return []
    if not token:
        log("Warning: TUSHARE_TOKEN not set, skipping CN/HK quotes")
        return []

    client = load_tushare_client(token)
    if client is None:
        return []

    quotes: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(tickers))) as executor:
        futures = {executor.submit(fetch_tushare_quote, client, ticker): ticker for ticker in tickers}
        for future in as_completed(futures):
            ticker = futures[future]
            try:
                payload = future.result()
                if payload:
                    quotes.append(payload)
            except Exception as exc:  # noqa: BLE001
                log(f"Warning: failed to fetch tushare quote for {ticker}: {exc}")
    return quotes


# --- Fallback data sources ---
# Used when the primary source doesn't return a ticker (rate-limited, symbol
# not covered, source down, etc.). Primary per market: mootdx (CN stocks+ETF,
# keyless TCP, see mootdx_source.py), tushare (CN/HK), FMP (US/others).
# Order per ticker here: Nasdaq (US stocks, no key) -> Finnhub -> EOD
#   -> Nasdaq index API / FRED / Eastmoney global / Sina global (mapped
#   global+macro tickers, no key)
#   -> Tushare (CN/HK; demoted from primary after mootdx) -> Eastmoney/
#   Tencent (CN A-share + ETF and HK single stocks, no key) -> Sina
#   (CN only) -> yfinance.

EOD_MARKET_SUFFIX = {"HK": "HK", "KR": "KO", "FI": "HE"}

def mootdx_enabled(env: dict[str, str]) -> bool:
    """DISABLE_MOOTDX=1/true/yes/on 时整体停用 mootdx（默认启用，无 Key）。"""
    return env.get("DISABLE_MOOTDX", "").strip().lower() not in ("1", "true", "yes", "on")


# Market suffixes that may safely be stripped from a ticker before querying a
# fallback source. Share-class suffixes (BRK.B, BF.B, ...) are NOT in this set:
# stripping them would query a different symbol entirely (e.g. BF.B -> BF,
# which is another listed company) and could attach the wrong quote.
KNOWN_MARKET_SUFFIXES = {"SH", "SZ", "SS", "HK", "T", "KS", "KQ", "KO", "HE", "TW"}

# Yahoo Finance uses different suffixes for some exchanges.
YFINANCE_SUFFIX_MAP = {".SH": ".SS"}


def strip_market_suffix(ticker: str) -> str:
    """Strip a known market suffix (601857.SH -> 601857); keep anything else."""
    base, sep, suffix = ticker.rpartition(".")
    if sep and base and suffix.upper() in KNOWN_MARKET_SUFFIXES:
        return base
    return ticker


def to_yfinance_symbol(ticker: str) -> str:
    for suffix, replacement in YFINANCE_SUFFIX_MAP.items():
        if ticker.upper().endswith(suffix):
            return ticker[: -len(suffix)] + replacement
    return ticker


def fetch_nasdaq_quote(ticker: str, market: str) -> dict[str, Any] | None:
    if market.strip().upper() != "US":
        return None
    symbol = strip_market_suffix(ticker).upper()
    url = f"https://api.nasdaq.com/api/quote/{symbol}/info?assetclass=stocks"
    try:
        response = requests.get(
            url,
            timeout=DEFAULT_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        primary = data.get("primaryData") if isinstance(data, dict) else None
        if not isinstance(primary, dict):
            return None
        close = parse_float(primary.get("lastSalePrice"))
        change = parse_float(primary.get("netChange"))
        change_pct = parse_float(primary.get("percentageChange"))
        if close is None:
            return None
        previous_close = round(close - change, 6) if change is not None else None
        return {
            "symbol": ticker,
            "price": close,
            "change": change,
            "changesPercentage": change_pct,
            "previousClose": previous_close,
            "open": None,
            "dayHigh": None,
            "dayLow": None,
            "volume": parse_float(primary.get("volume")),
            "tradeDate": primary.get("lastTradeTimestamp", ""),
            "source": "nasdaq",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "nasdaq", str(exc))
        log(f"Warning: Nasdaq fallback failed for {ticker}: {exc}")
        return None


def fetch_finnhub_quote(ticker: str, api_key: str) -> dict[str, Any] | None:
    url = f"https://finnhub.io/api/v1/quote?symbol={ticker}&token={api_key}"
    try:
        payload = request_json(url)
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "finnhub", str(exc))
        log(f"Warning: finnhub fallback failed for {ticker}: {exc}")
        return None
    if not isinstance(payload, dict):
        return None
    price = parse_float(payload.get("c"))
    if price in (None, 0, 0.0):
        return None
    t_epoch = parse_float(payload.get("t"))
    return {
        "symbol": ticker,
        "price": price,
        "change": parse_float(payload.get("d")),
        "changesPercentage": parse_float(payload.get("dp")),
        "previousClose": parse_float(payload.get("pc")),
        "open": parse_float(payload.get("o")),
        "dayHigh": parse_float(payload.get("h")),
        "dayLow": parse_float(payload.get("l")),
        "volume": None,
        "tradeDate": (
            datetime.fromtimestamp(t_epoch, timezone.utc).strftime("%Y-%m-%d")
            if t_epoch
            else ""
        ),
        "source": "finnhub",
    }


def fetch_eod_quote(ticker: str, market: str, api_key: str) -> dict[str, Any] | None:
    suffix = EOD_MARKET_SUFFIX.get(market.strip().upper())
    if not suffix:
        return None
    symbol = strip_market_suffix(ticker)
    # Use the EOD endpoint instead of real-time. EODHD's free account currently
    # includes up to one year of EOD history (20 calls/day). This path uses
    # dated daily bars, not live/delayed quotes. A 14-day slice normally contains
    # at least two sessions and keeps the response small without relying on an
    # undocumented `limit` parameter.
    start_date = (date.today() - timedelta(days=14)).isoformat()
    url = (
        f"https://eodhd.com/api/eod/{symbol}.{suffix}"
        f"?api_token={api_key}&fmt=json&period=d&order=d&from={start_date}"
    )
    try:
        payload = request_json(url)
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "eod", str(exc))
        log(f"Warning: eod fallback failed for {ticker}: {exc}")
        return None
    if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
        return None
    latest = payload[0]
    previous = payload[1] if len(payload) > 1 and isinstance(payload[1], dict) else {}
    price = parse_float(latest.get("close"))
    previous_close = parse_float(previous.get("close"))
    if price is None:
        return None
    change = price - previous_close if previous_close is not None else None
    change_pct = (
        change / previous_close * 100
        if change is not None and previous_close
        else None
    )
    return {
        "symbol": ticker,
        "price": price,
        "change": change,
        "changesPercentage": change_pct,
        "previousClose": previous_close,
        "open": parse_float(latest.get("open")),
        "dayHigh": parse_float(latest.get("high")),
        "dayLow": parse_float(latest.get("low")),
        "volume": parse_float(latest.get("volume")),
        "tradeDate": str(latest.get("date", "")),
        "source": "eod",
    }


# Eastmoney / Tencent / Sina quote endpoints are free and keyless and cover
# A-share ETFs that tushare's `daily` endpoint misses (fund quotes need a
# higher point tier). Symbol rules verified against the Eastmoney secid
# convention: SH-listed (incl. 51/52/56/58 ETFs) -> "1.{code}",
# SZ-listed (incl. 15/16/18 ETFs) -> "0.{code}".

CN_BEIJING_TZ = timezone(timedelta(hours=8))


def _cn_quote_symbol(ticker: str) -> str | None:
    """600276.SH -> sh600276 (Tencent/Sina style); None for non-CN tickers."""
    base, sep, suffix = ticker.upper().rpartition(".")
    if not sep or not base.isdigit() or len(base) != 6:
        return None
    if suffix == "SH":
        return f"sh{base}"
    if suffix == "SZ":
        return f"sz{base}"
    return None


def _hk_quote_code(ticker: str) -> str | None:
    """03800.HK -> '03800' (5-digit HKEX code); None for non-HK tickers."""
    base, sep, suffix = ticker.upper().rpartition(".")
    if sep and suffix == "HK" and base.isdigit() and len(base) == 5:
        return base
    return None


# Tencent serves HK indexes natively through the same hk prefix (live probe
# 2026-11-09: hkHSTECH close 4040.730/-0.92% matches eastmoney 124.HSTECH
# digit-for-digit; layout identical to hk single stocks incl. the 'YYYY/MM/DD'
# timestamp). eastmoney stays the wired primary for these tickers — this table
# is the keyless backup that kept HSTECH dark on 2026-11-09 when eastmoney
# push2 was IP-blocked for the whole session.
TENCENT_HK_INDEX_SYMBOLS = {"HSTECH": "hkHSTECH"}

# US index codes for the us prefix (2026-11-11 wiring): usINX/ usDJI / usIXIC
# carry the S&P 500 / Dow / Nasdaq Composite — the same "200~name~code~price~…
# ~timestamp~change~pct~high~low" layout as us equities (fields 3/4/5/30/31/32/
# 33/34), so the shared parser below needs no branch of its own. Live probe
# 2026-11-11: usINX 7520.93/-0.38% and usDJI 52231.89/-0.30% match eastmoney
# 100.SPX/100.DJIA digit-for-digit (which in turn match the AP/CNBC closes);
# usIXIC 25065.87/-0.74% matches 100.NDX. ^GSPC/^DJI are eastmoney-primary —
# this table is the keyless backup; ^IXIC rides along because nasdaq/tencent
# coverage for it was the same single-source gap. Tencent cannot serve ^SOX
# (usSOX daily K-lines are an empty array — see update_cross_asset_history).
# Volume caliber differs between tencent and eastmoney for index rows (~1.7%);
# the digit-for-digit cross-check above holds on price fields only — never use
# volume as a cross-source anchor (cf. SOURCE_CALIBER_NOTES["HSTECH"] in
# generate_daily_report.py — same cross-source volume rule, proven there).
TENCENT_US_INDEX_SYMBOLS = {"^GSPC": "INX", "^DJI": "DJI", "^IXIC": "IXIC"}

# CN exchange indexes for bare 000/399 codes (2026-11-12 wiring): sh000300
# carries CSI 300 through the same stock-layout response as sh600276 (live
# probe 2026-11-12: 4097.26/+0.53% matches sina sh000300 digit-for-digit;
# pre_close 4075.71 matches index/series/000300.jsonl). Bare codes must NOT
# enter _cn_quote_symbol — a bare 6-digit is ambiguous (000001 = 上证指数 on
# SH but 平安银行 on SZ), so index rows resolve only via this explicit table
# (same pattern as TENCENT_HK_INDEX_SYMBOLS above).
TENCENT_CN_INDEX_SYMBOLS = {"000300": "sh000300"}


def _us_quote_symbol(ticker: str, market: str) -> str | None:
    """NVDA (market=US) -> 'NVDA' for the Tencent us prefix; None otherwise.

    Gated on the market column (like fetch_nasdaq_quote), not on a suffix:
    watchlist US rows carry bare tickers. Dotted class tickers (BRK.B) are
    rejected — their Tencent encoding is unverified, so they fall through
    to the rest of the chain. Purely numeric bases are intentionally let
    through (parity with fetch_nasdaq_quote's handling of the same
    mismatched-row input) — they only produce an empty us* probe.
    """
    if market.strip().upper() != "US":
        return None
    base = strip_market_suffix(ticker).upper()
    return base if base.isalnum() else None


def fetch_eastmoney_quote(ticker: str, market: str) -> dict[str, Any] | None:
    hk_code = _hk_quote_code(ticker)
    if hk_code is not None:
        secid = f"116.{hk_code}"
    else:
        symbol = _cn_quote_symbol(ticker)
        if symbol is None:
            return None
        secid = ("1." if symbol.startswith("sh") else "0.") + symbol[2:]
    # With fltt=2 both CN and HK responses carry plain decimals (verified live:
    # 116.03800 -> f43=0.64 HKD, 116.00700 -> 419.8). WITHOUT fltt the raw
    # payload is per-mille fixed point (640 / 419800) — curl probes that omit
    # fltt show scaled integers; do not "fix" scaling based on those.
    try:
        response = requests.get(
            "https://push2.eastmoney.com/api/qt/stock/get",
            params={
                "secid": secid,
                "fltt": "2",
                "fields": "f43,f44,f45,f46,f47,f60,f86,f169,f170",
            },
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"},
        )
        response.raise_for_status()
        data = response.json().get("data") or {}
        price = parse_float(data.get("f43"))
        if price is None or price <= 0:
            return None
        trade_ts = parse_float(data.get("f86"))
        trade_date = (
            datetime.fromtimestamp(trade_ts, CN_BEIJING_TZ).strftime("%Y-%m-%d")
            if trade_ts
            else ""
        )
        return {
            "symbol": ticker,
            "price": price,
            "change": parse_float(data.get("f169")),
            "changesPercentage": parse_float(data.get("f170")),
            "previousClose": parse_float(data.get("f60")),
            "open": parse_float(data.get("f46")),
            "dayHigh": parse_float(data.get("f44")),
            "dayLow": parse_float(data.get("f45")),
            "volume": parse_float(data.get("f47")),
            "tradeDate": trade_date,
            "source": "eastmoney",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "eastmoney", str(exc))
        log(f"Warning: Eastmoney fallback failed for {ticker}: {exc}")
        return None


# --- 场外开放式基金（.OF 约定，如 021179.OF 易方达产业机遇A）---
# watchlist 用 .OF 后缀显式标记场外基金（同 .TDX 板块指数先例）。这类代码
# 无场内行情：TDX 协议对它静默返回错票（021179 实测映射成四川长虹 600839
# 全 0 行，friction-log 2026-11-08），东财 push2 secid 空响应，fundgz 实时
# 估值接口已整体下线——因此 fetch_fallback_quote 对 .OF ticker 走专用短链：
# tushare fund_nav（官方净值主源，120 积分可调）→ 腾讯 jj 前缀（轻量备份）。
# 语义注意：这里返回的是 T-1 官方净值（当日净值约 20:00 后更新），日报
# 16:30 跑永远显示前一交易日净值——场外基金口径属性，非数据缺失。

OF_SUFFIX = ".OF"


def is_open_fund_ticker(ticker: str) -> bool:
    """场外开放式基金判定（watchlist 约定 .OF 后缀）。"""
    return ticker.strip().upper().endswith(OF_SUFFIX)


def _of_base_code(ticker: str) -> str | None:
    """021179.OF -> '021179'；后缀不合法返回 None。"""
    base, sep, suffix = ticker.strip().upper().rpartition(".")
    if not sep or suffix != "OF" or not base.isdigit() or len(base) != 6:
        return None
    return base


def fetch_tushare_openfund_nav(client: Any, ticker: str) -> dict[str, Any] | None:
    """tushare fund_nav：官方单位净值（T-1）。降序取最新两行自算日涨跌。"""
    base = _of_base_code(ticker)
    if base is None:
        return None
    ts_code = f"{base}.OF"
    try:
        frame = client.fund_nav(ts_code=ts_code)
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "tushare-fund", str(exc))
        log(f"Warning: tushare fund_nav failed for {ts_code}: {exc}")
        return None
    if frame is None or frame.empty or "unit_nav" not in frame.columns:
        log(f"Warning: tushare fund_nav returned no data for {ts_code}")
        return None

    rows = frame.sort_values("nav_date", ascending=False).head(2)
    latest = rows.iloc[0]
    nav = parse_float(latest.get("unit_nav"))
    if nav is None or nav <= 0:
        return None
    prev = parse_float(rows.iloc[-1].get("unit_nav")) if len(rows) > 1 else None
    change_pct = round((nav / prev - 1) * 100, 4) if prev else None
    # 语义边界：最新两行隔了非相邻披露日（封闭期/暂停申赎/QDII 延迟披露）
    # 时，changesPercentage 实为期间涨跌而非日涨跌——把前值日期一并返回，
    # 下游可检测 gap 而不是被"日涨跌"口径误导。
    prev_date = None
    if len(rows) > 1:
        raw_date = str(rows.iloc[1].get("nav_date", ""))
        # NaN 穿透防御（复查 R-2）：非 8 位披露日不产出（"nan" 字符串
        # 不该流进快照）。
        prev_date = raw_date if re.fullmatch(r"\d{8}", raw_date) else None
    return {
        "symbol": ticker,
        "price": nav,
        "change": round(nav - prev, 4) if prev else None,
        "changesPercentage": change_pct,
        "previousClose": prev,
        "previousTradeDate": prev_date,
        "open": None,
        "dayHigh": None,
        "dayLow": None,
        "volume": None,
        "tradeDate": str(latest.get("nav_date", "")),
        "source": "tushare-fund",
    }


def fetch_tencent_openfund_quote(ticker: str) -> dict[str, Any] | None:
    """腾讯 jj 前缀：场外基金净值轻量备份（keyless）。

    响应布局（~ 分隔，2026-11-08 对 021179 实测验证）：
    0=代码 1=名称 5=单位净值 6=累计净值 7=日涨跌% 8=净值日期。
    与股票 35+ 字段布局完全不同，独立于 fetch_tencent_quote。

    边界在档（复查 R-3）：jj 布局无前值日期位，previousTradeDate 恒
    None——本源命中时若遇净值停发，fields[7] 的"日涨跌%"实为期间涨跌
    且无法像 tushare-fund 侧那样检测 gap。
    """
    base = _of_base_code(ticker)
    if base is None:
        return None
    try:
        response = requests.get(
            f"https://qt.gtimg.cn/q=jj{base}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.qq.com"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        fields = content[data_start + 1 : data_end].split("~")
        if len(fields) < 9:
            return None
        price = parse_float(fields[5])
        if price is None or price <= 0:
            return None
        return {
            "symbol": ticker,
            "price": price,
            "change": None,
            "changesPercentage": parse_float(fields[7]),
            "previousClose": None,
            "open": None,
            "dayHigh": None,
            "dayLow": None,
            "volume": None,
            "tradeDate": fields[8],
            "source": "tencent-fund",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "tencent-fund", str(exc))
        log(f"Warning: Tencent open-fund fallback failed for {ticker}: {exc}")
        return None


def fetch_tencent_quote(ticker: str, market: str) -> dict[str, Any] | None:
    hk_code = _hk_quote_code(ticker)
    us_symbol = _us_quote_symbol(ticker, market)
    hk_index_symbol = TENCENT_HK_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    us_index_symbol = TENCENT_US_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    cn_index_symbol = TENCENT_CN_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if hk_code is not None:
        symbol = f"hk{hk_code}"
    elif us_symbol is not None:
        symbol = f"us{us_symbol}"
    elif us_index_symbol is not None:
        symbol = f"us{us_index_symbol}"
    elif hk_index_symbol is not None:
        symbol = hk_index_symbol
    elif cn_index_symbol is not None:
        symbol = cn_index_symbol
    else:
        symbol = _cn_quote_symbol(ticker)
    if symbol is None:
        return None
    # 10s (not DEFAULT_TIMEOUT=20) on purpose: these are lightweight text/JSON
    # endpoints; fail fast so the fallback chain reaches the next source.
    try:
        response = requests.get(
            f"https://qt.gtimg.cn/q={symbol}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.qq.com"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        # Fields (split on ~): 1=name 3=price 4=pre_close 5=open 6=volume(lots)
        # 30=timestamp 31=change 32=change_pct 33=high 34=low
        # HK responses (hk03800 style, and hk-prefixed HK indexes like
        # hkHSTECH — live probe 2026-11-09) share the same layout but
        # timestamps are 'YYYY/MM/DD HH:MM:SS' instead of 'YYYYMMDDHHMMSS'.
        # US responses (usFCX style, live-verified 2026-11-08 against S&P
        # Global closes for FCX/NEM/RIO/BHP/AEM/AAPL; usINX/usDJI/usIXIC index
        # rows live-verified 2026-11-11 against the AP/CNBC closes) keep the
        # same indexes: timestamp 'YYYY-MM-DD HH:MM:SS' (ET), volume in SHARES
        # (CN side is lots). Fields 35+ also expose USD marker(35)/PE(39)/
        # market cap(45, $bn)/PB(51)/div%(52) which this fetcher does not
        # consume (index rows carry junk there — e.g. usDJI field 37 = ~3.7e13).
        fields = content[data_start + 1 : data_end].split("~")
        if len(fields) < 35:
            return None
        price = parse_float(fields[3])
        if price is None or price <= 0:
            return None
        if (
            hk_code is not None
            or us_symbol is not None
            or us_index_symbol is not None
            or hk_index_symbol is not None
        ):
            trade_date = fields[30][:10].replace("/", "-")
        else:
            trade_date = fields[30][:8]
        return {
            "symbol": ticker,
            "price": price,
            "change": parse_float(fields[31]),
            "changesPercentage": parse_float(fields[32]),
            "previousClose": parse_float(fields[4]),
            "open": parse_float(fields[5]),
            "dayHigh": parse_float(fields[33]),
            "dayLow": parse_float(fields[34]),
            "volume": parse_float(fields[6]),
            "tradeDate": trade_date,
            "source": "tencent",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "tencent", str(exc))
        log(f"Warning: Tencent fallback failed for {ticker}: {exc}")
        return None


# Sina covers HK indexes via the rt_hk realtime series (live probe 2026-11-09:
# rt_hkHSTECH close 4040.730/-0.92% matches eastmoney 124.HSTECH digit-for-digit).
# Field layout differs from the CN series — see _fetch_sina_hk_index_quote.
SINA_HK_INDEX_SYMBOLS = {"HSTECH": "rt_hkHSTECH"}

# CN exchange indexes (2026-11-12): sh000300 shares the CN stock layout (live
# probe — name,open,pre_close,price,high,low,...), so the shared CN parser
# handles it; no separate fetcher needed. Bare codes never enter
# _cn_quote_symbol (ambiguity note at TENCENT_CN_INDEX_SYMBOLS).
SINA_CN_INDEX_SYMBOLS = {"000300": "sh000300"}


def _fetch_sina_hk_index_quote(ticker: str, symbol: str) -> dict[str, Any] | None:
    """rt_hk series layout (comma-separated): 0=code 1=name 2=open 3=pre_close
    4=high 5=low 6=price 7=change 8=change_pct 11=volume(shares) 12=amount
    17=date 'YYYY/MM/DD'. NOTE the open/pre_close order is the REVERSE of the
    CN series (verified 2026-11-09 on rt_hkHSTECH: pre_close 4078.230 matches
    the push2his 11-06 close digit-for-digit, open 4119.980 matches Tencent
    hkHSTECH and the HK-session higher-open narrative). Change is provided
    natively, unlike the CN series."""
    try:
        response = requests.get(
            f"https://hq.sinajs.cn/list={symbol}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.sina.com.cn"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        if '=""' in content:
            return None
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        fields = content[data_start + 1 : data_end].split(",")
        if len(fields) < 18:
            return None
        price = parse_float(fields[6])
        if price is None or price <= 0:
            return None
        return {
            "symbol": ticker,
            "price": price,
            "change": parse_float(fields[7]),
            "changesPercentage": parse_float(fields[8]),
            "previousClose": parse_float(fields[3]),
            "open": parse_float(fields[2]),
            "dayHigh": parse_float(fields[4]),
            "dayLow": parse_float(fields[5]),
            # HK index volume is reported in shares; no /100 lot conversion
            # (HKEX convention — see the 03800.HK caliber note).
            "volume": parse_float(fields[11]),
            "tradeDate": fields[17].replace("/", "-"),
            "source": "sina",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "sina", str(exc))
        log(f"Warning: Sina HK-index fallback failed for {ticker}: {exc}")
        return None


def fetch_sina_quote(ticker: str, market: str) -> dict[str, Any] | None:
    hk_index_symbol = SINA_HK_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if hk_index_symbol is not None:
        return _fetch_sina_hk_index_quote(ticker, hk_index_symbol)
    symbol = SINA_CN_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if symbol is None:
        symbol = _cn_quote_symbol(ticker)
    if symbol is None:
        return None
    try:
        response = requests.get(
            f"https://hq.sinajs.cn/list={symbol}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.sina.com.cn"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        if '=""' in content:
            return None
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        # Fields (split on ,): 0=name 1=open 2=pre_close 3=price 4=high
        # 5=low 8=volume(shares) 30=date. Change is computed: Sina omits it.
        fields = content[data_start + 1 : data_end].split(",")
        if len(fields) < 31:
            return None
        price = parse_float(fields[3])
        previous_close = parse_float(fields[2])
        if price is None or price <= 0:
            return None
        change = round(price - previous_close, 6) if previous_close else None
        change_pct = change / previous_close * 100 if change is not None and previous_close else None
        volume_shares = parse_float(fields[8])
        return {
            "symbol": ticker,
            "price": price,
            "change": change,
            "changesPercentage": change_pct,
            "previousClose": previous_close,
            "open": parse_float(fields[1]),
            "dayHigh": parse_float(fields[4]),
            "dayLow": parse_float(fields[5]),
            "volume": volume_shares / 100 if volume_shares is not None else None,
            "tradeDate": fields[30],
            "source": "sina",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "sina", str(exc))
        log(f"Warning: Sina fallback failed for {ticker}: {exc}")
        return None


# --- Global index / macro feeds (keyless) ---
# Logical tickers stay Yahoo-style so yfinance remains a compatible fallback.
# Each fetcher gates on its own mapping table: a ticker not in the map returns
# None with no network call, the same way _cn_quote_symbol gates CN fetchers.
NASDAQ_INDEX_SYMBOLS = {"^IXIC": "COMP", "^SOX": "SOX"}
# FRED publishes the official H.15 daily close with roughly a one-day lag.
FRED_SERIES_SYMBOLS = {"^TNX": "DGS10"}
# Sina global codes: DINIW = ICE US Dollar Index; hf_XAU = spot gold (USD/oz);
# hf_CAD = LME copper 3M (USD/tonne); hf_HG = COMEX copper front-month
# continuous (US cents/lb, 2026-11-12 verified: 616.1 c/lb vs COMEX Dec close
# 6.29 USD/lb prior day; sits in the SAME hq.sinajs.cn request family as
# hf_CAD so the COMEX-LME spread is computed atomically, never cross-source).
# hf_ field layout follows akshare 1.18's
# production parser; DINIW has no published contract, so the layout below was
# cross-checked against two independent references and is guarded by length
# checks (feed values drift into None + warning instead of wrong numbers).
# 2026-11-26 接线（盘前档东财断连缺口族修根）：hf_CL=NYMEX WTI 原油当月连续、
# hf_OIL=ICE Brent 当月连续（均 USD/桶原值）、hf_NQ=CME E-mini Nasdaq 100 当月
# 连续（点数原值）——与东财 102.CL00Y/112.B00Y/103.NQ00Y 同合约同单位。live probe
# 2026-11-26：hf_NQ 昨结 26100.250 / 高 26314.000 / 低 25997.500 与东财 103.NQ00Y
# f60/f44/f45 逐位一致（今开 26068.5 vs 东财 26066.55 略异——不同时点的开盘参考，
# 不作对拍锚）；hf_CL 今开 84.090 / 高 84.480 / 低 83.800 与新浪全球期货日线
# 2026-11-26 行逐位一致。
SINA_GLOBAL_SYMBOLS = {
    "DX-Y.NYB": "DINIW", "XAUUSD=X": "hf_XAU", "HG=F": "hf_CAD", "HG00Y": "hf_HG",
    "CL=F": "hf_CL", "BZ=F": "hf_OIL", "NQ00Y": "hf_NQ",
}


def fetch_nasdaq_index_quote(ticker: str, market: str) -> dict[str, Any] | None:
    symbol = NASDAQ_INDEX_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if symbol is None:
        return None
    url = f"https://api.nasdaq.com/api/quote/{symbol}/info?assetclass=index"
    try:
        response = requests.get(
            url,
            timeout=DEFAULT_TIMEOUT,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        )
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") if isinstance(payload, dict) else None
        primary = data.get("primaryData") if isinstance(data, dict) else None
        if not isinstance(primary, dict):
            return None
        close = parse_float(primary.get("lastSalePrice"))
        change = parse_float(primary.get("netChange"))
        change_pct = parse_float(primary.get("percentageChange"))
        if close is None:
            return None
        previous_close = round(close - change, 6) if change is not None else None
        return {
            "symbol": ticker,
            "price": close,
            "change": change,
            "changesPercentage": change_pct,
            "previousClose": previous_close,
            "open": None,
            "dayHigh": None,
            "dayLow": None,
            "volume": parse_float(primary.get("volume")),
            "tradeDate": primary.get("lastTradeTimestamp", ""),
            "source": "nasdaq",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "nasdaq-index", str(exc))
        log(f"Warning: Nasdaq index fallback failed for {ticker}: {exc}")
        return None


def fetch_fred_series_quote(ticker: str, market: str) -> dict[str, Any] | None:
    series = FRED_SERIES_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if series is None:
        return None
    try:
        response = requests.get(
            "https://fred.stlouisfed.org/graph/fredgraph.csv",
            timeout=DEFAULT_TIMEOUT,
            # cosd 限定起始日：只需末两行做差分，不拉全量历史（DGS10 全序列 16k+ 行）。
            params={"id": series, "cosd": (date.today() - timedelta(days=30)).isoformat()},
        )
        response.raise_for_status()
        rows = [line.split(",") for line in response.text.strip().splitlines() if line]
        # Rows are "observation_date,value"; "." marks a missing observation.
        observations = [(r[0], r[1]) for r in rows[1:] if len(r) >= 2 and r[1] != "."]
        if len(observations) < 2:
            return None
        prev_date, prev_value = observations[-2]
        last_date, last_value = observations[-1]
        price = parse_float(last_value)
        previous_close = parse_float(prev_value)
        if price is None or previous_close in (None, 0):
            return None
        change = round(price - previous_close, 6)
        return {
            "symbol": ticker,
            "price": price,
            "change": change,
            "changesPercentage": round(change / previous_close * 100, 6),
            "previousClose": previous_close,
            "open": None,
            "dayHigh": None,
            "dayLow": None,
            "volume": None,
            "tradeDate": last_date,
            "source": "fred",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "fred", str(exc))
        log(f"Warning: FRED fallback failed for {ticker}: {exc}")
        return None


def _roll_weekend_snapshot_to_friday(trade_date: str) -> str:
    # 新浪环球周末快照冻结的是周五收盘价，日期字段却是采集日（周六）——回滚到最后交易日。
    try:
        day = datetime.strptime(trade_date, "%Y-%m-%d").date()
    except ValueError:
        return trade_date
    if day.weekday() >= 5:
        day -= timedelta(days=day.weekday() - 4)
    return day.isoformat()


def _build_hf_quote(ticker: str, fields: list[str], source: str) -> dict[str, Any] | None:
    """hf_ 族逗号字段 → quote；新浪 hq.sinajs 与腾讯 qt.gtimg 共用（布局逐字段同位）。

    hf_ feed: 0=current 2=bid 3=ask 4=high 5=low 6=time 7=last_settle
    8=open 12=date 13=name. Change is computed against last settlement.
    field 1 两家不同（新浪恒空、腾讯填涨跌幅%，2026-11-26 实测）——未文档化字段
    不作锚，change 一律自算，两家解析保持同一份代码。
    """
    if len(fields) < 14:
        return None
    price = parse_float(fields[0])
    if price is None or price <= 0:
        return None
    previous_close = parse_float(fields[7])
    change = round(price - previous_close, 6) if previous_close else None
    change_pct = change / previous_close * 100 if change is not None and previous_close else None
    return {
        "symbol": ticker,
        "price": price,
        "change": change,
        "changesPercentage": change_pct,
        "previousClose": previous_close,
        "open": parse_float(fields[8]),
        "dayHigh": parse_float(fields[4]),
        "dayLow": parse_float(fields[5]),
        "volume": None,  # Spot/level feeds carry no clean volume field.
        "tradeDate": _roll_weekend_snapshot_to_friday(fields[12]),
        "source": source,
    }


def fetch_sina_global_quote(ticker: str, market: str) -> dict[str, Any] | None:
    code = SINA_GLOBAL_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if code is None:
        return None
    try:
        response = requests.get(
            f"https://hq.sinajs.cn/list={code}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        fields = content[data_start + 1 : data_end].split(",")
        if code == "DINIW":
            # 0=time 1=last 2=prev_close 3=open 4=vol 5=bid 6=high 7=low
            # 8=ask 9=name 10=date. Weekend snapshots freeze last==prev_close.
            if len(fields) < 11:
                return None
            price = parse_float(fields[1])
            previous_close = parse_float(fields[2])
            open_price = parse_float(fields[3])
            day_high = parse_float(fields[6])
            day_low = parse_float(fields[7])
            trade_date = fields[10]
        else:
            return _build_hf_quote(ticker, fields, "sina")
        trade_date = _roll_weekend_snapshot_to_friday(trade_date)
        if price is None or price <= 0:
            return None
        change = round(price - previous_close, 6) if previous_close else None
        change_pct = change / previous_close * 100 if change is not None and previous_close else None
        return {
            "symbol": ticker,
            "price": price,
            "change": change,
            "changesPercentage": change_pct,
            "previousClose": previous_close,
            "open": open_price,
            "dayHigh": day_high,
            "dayLow": day_low,
            "volume": None,  # Spot/level feeds carry no clean volume field.
            "tradeDate": trade_date,
            "source": "sina",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "sina-global", str(exc))
        log(f"Warning: Sina global fallback failed for {ticker}: {exc}")
        return None


# 腾讯 qt.gtimg.cn 直接代理新浪同款 hf_ 全球期货族（2026-11-26 接线实测）：老
# nf_ 族（nf_CL / nf_NQ 等）已下线（逐码 v_pv_none_match，smartbox 搜索亦无此
# 品种），现行通道=与新浪同名的 hf_ 码，逗号布局与 hq.sinajs 的 hf_ 响应逐字段
# 同位，共用 _build_hf_quote。live probe 2026-11-26 09:2x：hf_CL 昨结 83.68 /
# 高 84.48 / 低 83.80 / 今开 84.09 与新浪 hf_CL 逐位一致（现价按采样时点略异，
# 腾讯 2 位小数、新浪 3 位）；腾讯 field 1=涨跌幅%（0.67=0.56/83.68 自洽）。
# 腾讯**不代理** hf_NQ / DINIW（批量请求实测丢行）——NQ00Y、DX-Y.NYB 无腾讯备份。
TENCENT_GLOBAL_SYMBOLS = {
    "XAUUSD=X": "hf_XAU", "HG=F": "hf_CAD", "HG00Y": "hf_HG", "CL=F": "hf_CL", "BZ=F": "hf_OIL",
}


def fetch_tencent_global_quote(ticker: str, market: str) -> dict[str, Any] | None:
    """腾讯 hf_ 全球期货族（新浪同布局）；未映射票返回 None 且不发请求。"""
    code = TENCENT_GLOBAL_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if code is None:
        return None
    try:
        response = requests.get(
            f"https://qt.gtimg.cn/q={code}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "http://finance.qq.com"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        return _build_hf_quote(ticker, content[data_start + 1 : data_end].split(","), "tencent")
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "tencent-global", str(exc))
        log(f"Warning: Tencent global fallback failed for {ticker}: {exc}")
        return None


# 美十债收益率实时备用的第一家独立源（2026-11-26 接线）：CNBC 行情服务（免 Key；
# 裸 curl 无浏览器 UA 时 http=000，必须带头）。US10Y=Tradeweb 口径的美 10Y 收益率
# （% 原值，不是雅虎 ^TNX 的 ×10 指数）。live probe 2026-11-26 09:3x：last 4.864 /
# 昨收 4.902 / change -0.038（last_time 2026-11-25T17:05 ET），与东财 171.US10Y
# 11-25 收 4.858 差 0.6bp、11-24 收 4.9078 差 0.6bp——跨源水平差 <1bp；change 同为
# 「美盘收盘 vs 前一美盘收盘」口径，日变动可直接替代东财。
CNBC_SYMBOLS = {"^TNX": "US10Y"}
# 收益率量级防呆：非 % 原值（雅虎式 ×10 指数、债券净价 ~98）一律拒收，不落快照。
_YIELD_PCT_RANGE = (0.0, 25.0)


def _cnbc_trade_date(value: Any) -> str:
    """'2026-11-25T17:05:00.000-0500' -> '2026-11-25'（报价自带的 ET 偏移日期段）；其余原样。"""
    text = str(value or "")
    matched = re.match(r"\d{4}-\d{2}-\d{2}", text)
    return matched.group(0) if matched else text


def fetch_cnbc_quote(ticker: str, market: str) -> dict[str, Any] | None:
    """CNBC 行情（当前仅 ^TNX→US10Y）；未映射票返回 None 且不发请求。"""
    symbol = CNBC_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if symbol is None:
        return None
    try:
        response = requests.get(
            "https://quote.cnbc.com/quote-html-webservice/quote.htm",
            params={"symbols": symbol, "output": "json"},
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
        )
        response.raise_for_status()
        payload = response.json()
        result = payload.get("QuickQuoteResult") if isinstance(payload, dict) else None
        rows = result.get("QuickQuote") if isinstance(result, dict) else None
        if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
            return None
        data = rows[0]
        price = parse_float(data.get("last"))
        if price is None or not _YIELD_PCT_RANGE[0] < price < _YIELD_PCT_RANGE[1]:
            return None
        return {
            "symbol": ticker,
            "price": price,
            "change": parse_float(data.get("change")),
            "changesPercentage": parse_float(data.get("change_pct")),
            "previousClose": parse_float(data.get("previous_day_closing")),
            "open": parse_float(data.get("open")),
            "dayHigh": parse_float(data.get("high")),
            "dayLow": parse_float(data.get("low")),
            "volume": None,
            "tradeDate": _cnbc_trade_date(data.get("last_time")),
            "source": "cnbc",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "cnbc", str(exc))
        log(f"Warning: CNBC fallback failed for {ticker}: {exc}")
        return None


# 新浪债券族 globalbd_（2026-11-26 接线）：美十债收益率的第二家独立实时源，
# **只取水平不取涨跌**。live probe 2026-11-26 09:20/09:30 布局：0=名称 1=今开
# 2=昨收 3=最新 4=最高 5=最低 6=量 7=涨跌幅% 8=涨跌 9/10=买卖(恒 0)
# 11=unix 时间戳 12=日期 13=时间——与 cn.investing.com 同 vendor 页面逐位同
# （4.886 / +0.042 / +0.87% / 昨收 4.844 / 幅度 4.799-4.894）。
# 口径陷阱（所以排在 CNBC 之后、change 恒 None）：①该族按**北京日切**——昨收=前
# 北京日尾值（=ET 11:00），日涨跌≠美盘收盘对收盘：11-25 样本 +4.2bp
# （4.844→4.886）vs 真实美盘变动 CNBC -3.8bp（4.902→4.864）/ 东财 -5.0bp
# （4.9078→4.8579），符号相反；②水平系统性偏离：11-25 4.886 vs 东财 4.858
# （+2.8bp）、CNBC 4.864；③gcny10 样本出现最新 1.5870 < 最低 1.5890（高低
# 字段不可靠）——故高低/今开也不透传。日期取 unix 时间戳的 UTC 日（与东财
# f86 同口径），时间戳不可解析时退回 fields[12]。
SINA_BOND_SYMBOLS = {"^TNX": "globalbd_usg10y"}


def fetch_sina_bond_quote(ticker: str, market: str) -> dict[str, Any] | None:
    """新浪 globalbd_ 债券族（当前仅 ^TNX→globalbd_usg10y）；仅返回水平，涨跌恒 None。"""
    code = SINA_BOND_SYMBOLS.get(strip_market_suffix(ticker).upper())
    if code is None:
        return None
    try:
        response = requests.get(
            f"https://hq.sinajs.cn/list={code}",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://finance.sina.com.cn"},
        )
        response.raise_for_status()
        response.encoding = "gbk"
        content = response.text
        data_start, data_end = content.find('"'), content.rfind('"')
        if data_start == -1 or data_end <= data_start:
            return None
        fields = content[data_start + 1 : data_end].split(",")
        if len(fields) < 14:
            return None
        price = parse_float(fields[3])
        if price is None or not _YIELD_PCT_RANGE[0] < price < _YIELD_PCT_RANGE[1]:
            return None
        trade_date = fields[12]
        quote_ts = parse_float(fields[11])
        if quote_ts:
            trade_date = datetime.fromtimestamp(quote_ts, timezone.utc).strftime("%Y-%m-%d")
        return {
            "symbol": ticker,
            "price": price,
            "change": None,
            "changesPercentage": None,
            "previousClose": None,
            "open": None,
            "dayHigh": None,
            "dayLow": None,
            "volume": None,
            "tradeDate": trade_date,
            "source": "sina-bond",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "sina-bond", str(exc))
        log(f"Warning: Sina bond fallback failed for {ticker}: {exc}")
        return None


# Eastmoney serves global venues under their own market numbers; the secids
# below came from eastmoney's own suggest API (QuoteID) and each was verified
# live against an independent feed on 2026-10-31 (SOX/IXIC == nasdaq.com,
# LCPT == sina hf_CAD, 000660 pct == SKHY ADR move) — ^TNX/NQ00Y verified live
# 2026-11-05 (US10Y 4.8777 vs FRED T+1 4.95 direction, NQ realtime ts);
# ^GSPC/^DJI verified live 2026-11-11 (closes 7520.93/-0.38% and
# 52231.89/-0.30% vs the AP/CNBC published closes, prev-closes vs push2his).
# Keyed by the FULL ticker on purpose: stripping suffixes would collide KR
# 000660 (SK hynix) with CN 000660.SZ (铜陵有色).
EASTMONEY_GLOBAL_SYMBOLS = {
    "000660.KS": "177.000660",  # KRX (SK hynix) — the only keyless KRX feed
    "HG=F": "109.LCPT",         # LME copper 3M (综合铜03)
    "HG00Y": "101.HG00Y",       # COMEX copper front-month continuous (美铜连续,
                                # US cents/lb; suggest API 实测 2026-11-12,与伦铜
                                # 109.LCPT 分属 109/101 两个市场段)
    "^GSPC": "100.SPX",         # 标普500（100=东财美股指数段；2026-11-11 接线，11-10 收盘
                                # 7520.93/-0.38% 对拍 AP/CNBC 逐位一致；100.SP500 无效）
    "^DJI": "100.DJIA",         # 道琼斯（2026-11-11 接线，11-10 收盘 52231.89/-0.30%
                                # 对拍一致；100.DJI/100.INDU 无效）
    "^SOX": "251.SOX",          # PHLX semiconductor, backup to the nasdaq API
    "^IXIC": "100.NDX",         # eastmoney's NDX is the composite, not NASDAQ-100
    "^TNX": "171.US10Y",        # 美国10年期国债收益率，实时（断连时 CNBC US10Y → 新浪
                                # globalbd_usg10y（仅水平）→ FRED DGS10 T+1，2026-11-26 接线）
    "NQ00Y": "103.NQ00Y",       # 小型纳指当月连续（CME E-mini Nasdaq 100 期货），实时
                                # （新浪 hf_NQ 备用，2026-11-26 接线；腾讯无此码）
    "HSTECH": "124.HSTECH",     # 恒生科技指数（124=东财港股指数段；2026-11-09 实测 11-06 收 4078.23 与 R20261108-13 对拍一致）
    "000300": "1.000300",       # 沪深300指数（1=东财沪市指数段；2026-11-12 接线。push2
                                # 本机反爬断连时段由腾讯/新浪 sh000300 双备份承载——
                                # 2026-11-12 盘中 4097.26/+0.53% 两源逐位一致、昨收
                                # 4075.71 对拍 index/series/000300.jsonl 逐位一致）
    "000832": "1.000832",       # 中证转债指数（中证指数公司发布，东财沪市指数段；2026-12-16
                                # 接线 R20261216-02/Q-20261216-02③，与回补表同 secid）。
                                # 禁走 mootdx 指数管道：TDX 的 000832 是另一只指数
                                # （12-16 实测 level ~1136 ≠ CSI 428，影子序列防护，
                                # friction-log 同日条）
    "CL=F": "102.CL00Y",        # NYMEX WTI 原油当月连续（USD/桶，2026-11-26 接线）。secid
                                # 取自东财 suggest API QuoteID（Code=CL00Y 名称=NYMEX原油
                                # MktNum=102）；新浪 hf_CL / 腾讯 hf_CL 备用
    "BZ=F": "112.B00Y",         # 布伦特原油当月连续（ICE Brent，USD/桶，2026-11-26 接线）。
                                # secid 取自 suggest API（Code=B00Y 名称=布伦特原油当月连续
                                # MktNum=112；BZ00Y 查无此码）；新浪 hf_OIL / 腾讯 hf_OIL 备用
}


def fetch_eastmoney_global_quote(ticker: str, market: str) -> dict[str, Any] | None:
    secid = EASTMONEY_GLOBAL_SYMBOLS.get(ticker.upper())
    if secid is None:
        return None
    try:
        response = requests.get(
            "https://push2.eastmoney.com/api/qt/stock/get",
            params={
                "secid": secid,
                "fltt": "2",
                "fields": "f43,f44,f45,f46,f47,f60,f86,f169,f170",
            },
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0", "Referer": "https://quote.eastmoney.com/"},
        )
        response.raise_for_status()
        data = response.json().get("data") or {}
        price = parse_float(data.get("f43"))
        if price is None or price <= 0:
            return None
        # UTC date, not Beijing: a US 16:00 ET close lands on Saturday Beijing
        # time, which would mislabel the trading day (unlike the CN fetcher).
        trade_ts = parse_float(data.get("f86"))
        trade_date = (
            datetime.fromtimestamp(trade_ts, timezone.utc).strftime("%Y-%m-%d")
            if trade_ts
            else ""
        )
        return {
            "symbol": ticker,
            "price": price,
            "change": parse_float(data.get("f169")),
            "changesPercentage": parse_float(data.get("f170")),
            "previousClose": parse_float(data.get("f60")),
            "open": parse_float(data.get("f46")),
            "dayHigh": parse_float(data.get("f44")),
            "dayLow": parse_float(data.get("f45")),
            "volume": parse_float(data.get("f47")),
            "tradeDate": trade_date,
            "source": "eastmoney",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "eastmoney-global", str(exc))
        log(f"Warning: Eastmoney global fallback failed for {ticker}: {exc}")
        return None


def fetch_yfinance_quote(ticker: str) -> dict[str, Any] | None:
    try:
        import yfinance as yf  # type: ignore
    except ImportError:
        global _YFINANCE_IMPORT_WARNING_EMITTED
        with YFINANCE_IMPORT_WARNING_LOCK:
            if not _YFINANCE_IMPORT_WARNING_EMITTED:
                log(
                    "Warning: ENABLE_YFINANCE is set but yfinance is not installed; "
                    f"run `{sys.executable} -m pip install yfinance` or disable ENABLE_YFINANCE"
                )
                _YFINANCE_IMPORT_WARNING_EMITTED = True
        return None
    try:
        hist = yf.Ticker(to_yfinance_symbol(ticker)).history(period="5d", auto_adjust=False)
        if hist is None or hist.empty:
            return None
        latest = hist.iloc[-1]
        prev_close = float(hist.iloc[-2]["Close"]) if len(hist) >= 2 else None
        close = float(latest["Close"])
        change = (close - prev_close) if prev_close is not None else None
        change_pct = (
            change / prev_close * 100
            if change is not None and prev_close
            else None
        )
        return {
            "symbol": ticker,
            "price": close,
            "change": change,
            "changesPercentage": change_pct,
            "previousClose": prev_close,
            "open": float(latest["Open"]),
            "dayHigh": float(latest["High"]),
            "dayLow": float(latest["Low"]),
            "volume": float(latest["Volume"]),
            "tradeDate": str(latest.name.date()),
            "source": "yfinance",
        }
    except Exception as exc:  # noqa: BLE001
        _note_fetch_failure(ticker, "yfinance", str(exc))
        log(f"Warning: yfinance fallback failed for {ticker}: {exc}")
        return None


def fetch_fallback_quote(item: dict[str, str], env: dict[str, str],
                         degradations: list[dict[str, Any]] | None = None) -> dict[str, Any] | None:
    """逐源降级链（顺序与闸门 2026-11-04 起表驱动，行为与手写序一致）。

    degradations 传入时，把「尝试过而未命中」的每一环结构化收集为
    {ticker, source_tried, reason, fallback}（spec §3.3 拍板 #2 ①）——
    reason 优先取 fetcher 内部吞掉的真实异常（_note_fetch_failure 线程局部
    缓冲），无异常记录的环标 "returned no data"；fallback = 链上的下一环，
    末环为 "none"。被 key/市场闸门跳过的源不算「尝试过」，不产生条目。
    """
    ticker = item["ticker"]
    market = item.get("market", "")
    market_upper = market.strip().upper()

    # Keyless global index/macro feeds (mapped tickers only: ^IXIC/^SOX/^TNX,
    # 美元指数, 伦敦金, 伦铜, 000660.KS); each fetcher self-gates via its map.
    chain: list[tuple[str, Callable[[], dict[str, Any] | None]]] = [
        ("nasdaq", lambda: fetch_nasdaq_quote(ticker, market)),
    ]

    finnhub_key = env.get("FINNHUB_API_KEY", "").strip()
    if finnhub_key and market_upper == "US":
        chain.append(("finnhub", lambda: fetch_finnhub_quote(ticker, finnhub_key)))

    eod_key = env.get("EOD_API_KEY", "").strip()
    if eod_key and market_upper in EOD_MARKET_SUFFIX:
        chain.append(("eod", lambda: fetch_eod_quote(ticker, market, eod_key)))

    chain.append(("nasdaq-index", lambda: fetch_nasdaq_index_quote(ticker, market)))

    # Eastmoney global before FRED: ^TNX 东财 171.US10Y 是实时快照，FRED DGS10
    # 是 T+1 官方序列——实时优先（2026-11-05 用户拍板），FRED 只当东财反爬断连
    # 时的兜底。其余映射票行为不变（fred 对它们本就无映射，试一环空跑而已）。
    # Eastmoney before Sina: fresher prev-close reference for LME; Sina stays
    # as the resilient fallback when eastmoney's anti-bot drops the request.
    # Tencent hf_ right behind Sina (2026-11-26): same feed family, so the two
    # keyless vendors go dark together only if both hosts drop.
    chain.append(("eastmoney-global", lambda: fetch_eastmoney_global_quote(ticker, market)))
    chain.append(("sina-global", lambda: fetch_sina_global_quote(ticker, market)))
    chain.append(("tencent-global", lambda: fetch_tencent_global_quote(ticker, market)))
    # ^TNX realtime backups before FRED (2026-11-26 wiring; eastmoney push2
    # dropped the pre-market session on 11-17/11-20/11-26 and FRED's T+1 close
    # left the yield row stale): CNBC US10Y (Tradeweb, session-over-session
    # change, <1bp from eastmoney) -> Sina globalbd (level only, change is a
    # Beijing-day delta and is NOT reported) -> FRED DGS10 last resort. Other
    # tickers carry no mapping for these two steps: no network call, no-op.
    chain.append(("cnbc", lambda: fetch_cnbc_quote(ticker, market)))
    chain.append(("sina-bond", lambda: fetch_sina_bond_quote(ticker, market)))
    chain.append(("fred", lambda: fetch_fred_series_quote(ticker, market)))

    # Mootdx per-ticker retry ahead of tushare: recovers individual misses from
    # the batch path. When mootdx is unavailable this fails fast (negative
    # cache) and the chain continues down. Honors DISABLE_MOOTDX.
    if mootdx_enabled(env):
        chain.append(("mootdx", lambda: fetch_mootdx_quote(ticker, market)))

    # Tushare first among keyless-and-scraper fallbacks (demoted from primary
    # when mootdx took over): official EOD with pre_close, still more
    # authoritative than the HTTP scrapers below. HK enters the chain here
    # (and again via eastmoney/tencent below); sina stays CN-only.
    tushare_token = env.get("TUSHARE_TOKEN", "").strip()
    tushare_client = None
    if tushare_token and (ticker.endswith(CN_SUFFIXES) or ticker.endswith(HK_SUFFIX)):
        tushare_client = get_cached_tushare_client(tushare_token)
        if tushare_client is not None:
            chain.append(("tushare", lambda: fetch_tushare_quote(tushare_client, ticker)))

    # Keyless scraper fallbacks: eastmoney/tencent cover CN A-share + ETF
    # (incl. ones tushare `daily` misses) and HK single stocks via
    # _hk_quote_code; tencent additionally serves US equities via the us
    # prefix plus the US/HK index rows in TENCENT_*_INDEX_SYMBOLS (eastmoney's
    # US 105/106 market codes remain unverified from this
    # network and are intentionally NOT wired); sina stays CN-only
    # (_cn_quote_symbol -> None for non-CN).
    chain.append(("eastmoney", lambda: fetch_eastmoney_quote(ticker, market)))
    chain.append(("tencent", lambda: fetch_tencent_quote(ticker, market)))
    chain.append(("sina", lambda: fetch_sina_quote(ticker, market)))

    yf_flag = env.get("ENABLE_YFINANCE", "").strip().lower()
    if yf_flag in ("1", "true", "yes", "on"):
        chain.append(("yfinance", lambda: fetch_yfinance_quote(ticker)))

    # 场外开放式基金（.OF）：覆盖为专用短链。长链各环对 .OF 本就会各自
    # gate 拒绝（mootdx is_mootdx_ticker / tushare CN_SUFFIXES / 东财腾讯
    # 新浪 _cn_quote_symbol 均不认 .OF，且构建段对 .OF 无副作用），但逐环
    # 空跑会让 degradations 记满整条无意义链——直接重写，降级记录只剩
    # fund 短链内的真实环。语义与净 T-1 口径见 OF_SUFFIX 注释。
    if is_open_fund_ticker(ticker):
        fund_chain: list[tuple[str, Callable[[], dict[str, Any] | None]]] = []
        fund_token = env.get("TUSHARE_TOKEN", "").strip()
        if fund_token:
            fund_client = get_cached_tushare_client(fund_token)
            if fund_client is not None:
                fund_chain.append(
                    ("tushare-fund", lambda: fetch_tushare_openfund_nav(fund_client, ticker))
                )
        fund_chain.append(("tencent-fund", lambda: fetch_tencent_openfund_quote(ticker)))
        chain = fund_chain

    inner_failures: list[tuple[str, str, str]] = []
    _DEG_LOCAL.failures = inner_failures
    try:
        for idx, (name, fetch) in enumerate(chain):
            fallback = chain[idx + 1][0] if idx + 1 < len(chain) else "none"
            try:
                quote = fetch()
            except Exception as exc:  # noqa: BLE001 — 与旧 mootdx 环同口径：单环崩溃链继续
                log(f"Warning: {name} fallback failed for {ticker}: {exc}")
                quote = None
            if quote:
                return quote
            if degradations is not None:
                reason = next((r for t, s, r in inner_failures if t == ticker and s == name),
                              "returned no data")
                degradations.append({
                    "ticker": ticker, "source_tried": name,
                    "reason": reason, "fallback": fallback,
                })
                inner_failures[:] = []  # 已消费，避免污染下一环的 reason 归因
        return None
    finally:
        _DEG_LOCAL.failures = None


def fetch_fallback_quotes(
    missing: list[dict[str, str]], env: dict[str, str], max_workers: int,
    degradations: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """逐票并发跑降级链；degradations 传入时聚合各线程的结构化降级条目（append 原子，无序）。"""
    if not missing:
        return []
    recovered: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=min(max_workers, len(missing))) as executor:
        futures = {
            executor.submit(fetch_fallback_quote, item, env, degradations): item for item in missing
        }
        for future in as_completed(futures):
            item = futures[future]
            try:
                result = future.result()
            except Exception as exc:  # noqa: BLE001
                log(f"Warning: fallback chain crashed for {item['ticker']}: {exc}")
                continue
            if result:
                recovered.append(result)
    return recovered


def _iso_trade_date(value: Any) -> Any:
    """Normalize YYYYMMDD trade dates to ISO; pass anything else through."""
    if isinstance(value, str) and re.fullmatch(r"\d{8}", value.strip()):
        raw = value.strip()
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"
    return value


def build_quote_record(
    raw_quote: dict[str, Any],
    watchlist_entry: dict[str, str],
) -> dict[str, Any]:
    ticker = watchlist_entry["ticker"]
    return {
        "ticker": ticker,
        "name": watchlist_entry["name"] or raw_quote.get("name", ""),
        "market": watchlist_entry["market"],
        "marketCapCategory": watchlist_entry["market_cap"],
        "category": watchlist_entry["category"],
        "tier": watchlist_entry.get("tier", ""),
        "hypothesis": watchlist_entry.get("hypothesis", ""),
        "notes": watchlist_entry.get("notes", ""),
        "price": parse_float(raw_quote.get("price")),
        "change": parse_float(raw_quote.get("change")),
        "changesPercentage": parse_float(raw_quote.get("changesPercentage")),
        "previousClose": parse_float(raw_quote.get("previousClose")),
        "open": parse_float(raw_quote.get("open")),
        "dayHigh": parse_float(raw_quote.get("dayHigh")),
        "dayLow": parse_float(raw_quote.get("dayLow")),
        "volume": parse_float(raw_quote.get("volume")),
        "tradeDate": _iso_trade_date(raw_quote.get("tradeDate") or raw_quote.get("timestamp")),
        "previousTradeDate": _iso_trade_date(raw_quote.get("previousTradeDate")),
        "source": raw_quote.get("source", "fmp"),
    }


def find_movers(
    quotes: list[dict[str, Any]], thresholds: dict[str, float]
) -> list[dict[str, Any]]:
    movers: list[dict[str, Any]] = []
    large_threshold = float(thresholds.get("large_cap_move", DEFAULT_THRESHOLDS["large_cap_move"]))
    small_threshold = float(thresholds.get("small_cap_move", DEFAULT_THRESHOLDS["small_cap_move"]))

    for quote in quotes:
        change_pct = parse_float(quote.get("changesPercentage"))
        if change_pct is None:
            continue
        threshold = (
            large_threshold
            if quote.get("marketCapCategory", "").strip().lower() == "large"
            else small_threshold
        )
        if abs(change_pct) >= threshold:
            movers.append({**quote, "threshold": threshold})
    return movers


def week_bounds(today: date) -> tuple[date, date]:
    monday = today - timedelta(days=today.weekday())
    friday = monday + timedelta(days=4)
    return monday, friday


def fetch_earnings_calendar(
    api_key: str, watchlist_map: dict[str, dict[str, str]],
    status: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if status is not None:
        status.update(state="not_configured" if not api_key else "failed", source="fmp")
    if not api_key:
        log("Warning: FMP_API_KEY not set, skipping earnings calendar")
        return []

    monday, friday = week_bounds(date.today())
    # stable 端点为 earnings-calendar（连字符）；v3 earning_calendar 已随遗留端点 403/404
    url = (
        f"{FMP_BASE_URL}/earnings-calendar"
        f"?from={monday.isoformat()}&to={friday.isoformat()}&apikey={api_key}"
    )

    try:
        payload = request_json(url)
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: failed to fetch earnings calendar: {exc}")
        return []

    if not isinstance(payload, list):
        log(f"Warning: unexpected FMP earnings response: {payload}")
        return []

    results: list[dict[str, Any]] = []
    for item in payload:
        symbol = str(item.get("symbol", "")).strip().upper()
        if symbol not in watchlist_map:
            continue
        watch = watchlist_map[symbol]
        results.append(
            {
                "ticker": symbol,
                "name": watch["name"],
                "market": watch["market"],
                "category": watch["category"],
                "date": item.get("date"),
                # stable 无 time 字段（v3 为 am/pm），缺省 None 走日报空态渲染
                "time": item.get("time"),
                # stable 字段为 epsActual/revenueActual（v3: eps/revenue）
                "eps": parse_float(item.get("eps", item.get("epsActual"))),
                "epsEstimated": parse_float(item.get("epsEstimated")),
                "revenue": parse_float(item.get("revenue", item.get("revenueActual"))),
                "revenueEstimated": parse_float(item.get("revenueEstimated")),
            }
        )

    results.sort(key=lambda row: (row.get("date") or "", row["ticker"]))
    if status is not None:
        status.update(state="ok", count=len(results), period_start=monday.isoformat(),
                      period_end=friday.isoformat())
    return results


def _merge_earnings_status(
    earnings: list[dict[str, Any]],
    fmp_status: dict[str, Any],
    cn_status: dict[str, Any],
) -> list[dict[str, Any]]:
    """合并 FMP（美股）与东财（A 股）两路财报日历的状态：任一 ok 即 ok。

    sources 声明实际生效的通道；两路都不可用时保留更具体的状态（not_configured
    优于 failed——前者提示配置而非故障）。
    """
    ok_sources = [
        name for name, st in (("fmp", fmp_status), ("eastmoney-disclosure", cn_status))
        if st.get("state") == "ok"
    ]
    if ok_sources:
        fmp_state, cn_state = fmp_status.get("state"), cn_status.get("state")
        # 两通道窗口口径不同（FMP=本周一至五、东财=-40/+35），分开带出；
        # 渲染端（generate_daily_report 数据覆盖段）分别展示。
        fmp_ps, fmp_pe = fmp_status.get("period_start"), fmp_status.get("period_end")
        cn_ps, cn_pe = cn_status.get("period_start"), cn_status.get("period_end")
        fmp_status.clear()
        fmp_status.update(
            state="ok", sources=ok_sources,
            fmp=fmp_state, cn=cn_state,
            cn_count=sum(1 for row in earnings if row.get("source") == "eastmoney-disclosure"),
            fmp_period_start=fmp_ps, fmp_period_end=fmp_pe,
            cn_period_start=cn_ps, cn_period_end=cn_pe,
        )
        return earnings
    states = (fmp_status.get("state"), cn_status.get("state"))
    # failed 优先于 not_configured：FMP 没 Key（not_configured）+ 东财拉取失败
    # 时，唯一可用通道是故障而非未配置，报 failed 才不误导。
    merged = "failed" if "failed" in states else (
        "not_configured" if "not_configured" in states else states[0]
    )
    fmp_status.clear()
    fmp_status.update(state=merged, sources=ok_sources)
    return earnings


def fetch_cn_disclosure_calendar(
    watchlist_map: dict[str, dict[str, str]],
    status: dict[str, Any] | None = None,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """A 股预约披露日历（东财 datacenter RPT_PUBLIC_BS_APPOIN，无 Key）。

    按 watchlist 代码 `in` 过滤 + 预约披露窗口（今天-40 ~ 今天+35：回看 40 天
    覆盖刚过去的披露高峰——Q3 季里有票 10-17 就披露，回看 10 天在季末会切掉
    整批；前瞻 35 天覆盖年报预约季）一次查询。不用全市场窗口再交集——Q3
    收官季窗口内全市场 4,700+ 行，分页才能拿全；按票过滤一次请求即可。FMP
    earnings-calendar 只覆盖美股且要 Key；tushare disclosure_date 在当前 120
    积分档实测全零行——东财 datacenter 是 A 股无 Key 唯一可行通道。失败返回
    空列表并把 status 标 failed（与 FMP 路径同契约）。
    """
    if status is not None:
        status.update(state="failed", source="eastmoney-disclosure")
    today = today or date.today()
    window_start = (today - timedelta(days=40)).isoformat()
    window_end = (today + timedelta(days=35)).isoformat()
    cn_codes = sorted({
        t.split(".")[0] for t in watchlist_map if t.endswith(CN_SUFFIXES)
    })
    if not cn_codes:
        if status is not None:
            status.update(state="ok", count=0, source="eastmoney-disclosure",
                          period_start=window_start, period_end=window_end)
        return []
    codes_in = ",".join(f'"{c}"' for c in cn_codes)
    url = (
        f"{EM_DC_BASE_URL}?reportName=RPT_PUBLIC_BS_APPOIN"
        f"&columns=SECURITY_CODE,SECURITY_NAME_ABBR,REPORT_DATE,APPOINT_PUBLISH_DATE,"
        f"ACTUAL_PUBLISH_DATE,REPORT_TYPE_NAME,IS_PUBLISH"
        f"&filter=(SECURITY_CODE%20in%20({codes_in}))"
        f"(APPOINT_PUBLISH_DATE%3E%3D%27{window_start}%27)"
        f"(APPOINT_PUBLISH_DATE%3C%3D%27{window_end}%27)"
        f"&pageSize=100&pageNumber=1&sortColumns=APPOINT_PUBLISH_DATE&sortTypes=-1"
    )

    payload = None
    for attempt in range(2):
        try:
            response = requests.get(
                url, timeout=DEFAULT_TIMEOUT, headers=EM_DC_HEADERS
            )
            response.raise_for_status()
            payload = response.json()
            break
        except Exception as exc:  # noqa: BLE001
            if attempt == 0:
                time.sleep(1.0)
                log(f"Warning: eastmoney disclosure calendar attempt 1 failed, retrying: {exc}")
            else:
                log(f"Warning: failed to fetch CN disclosure calendar: {exc}")
    if not isinstance(payload, dict) or not payload.get("success"):
        if payload is not None:
            log(f"Warning: unexpected eastmoney disclosure response: {str(payload)[:200]}")
        return []

    result_meta = payload.get("result") or {}
    pages = result_meta.get("pages")
    if isinstance(pages, int) and pages > 1:
        # pageSize=100 单页 + 按预约日降序：pages>1 意味着最旧的事件被静默截断
        log(f"Warning: eastmoney disclosure calendar returned {pages} pages; "
            f"only page 1 (newest) is kept — some events may be missing")
    rows = result_meta.get("data") or []
    results: list[dict[str, Any]] = []

    def _day(value: Any) -> str | None:
        text = str(value or "").strip()
        if not text:
            return None
        # 东财字段格式变更/脏数据可能给 "2026/11/20"、"None" 等——只放行 ISO 日期
        return text[:10] if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text[:10]) else None

    for row in rows:
        # 单行解析失败只跳过该行（评审 #3：对齐 FMP 路径的整段 try 契约，
        # 不让一行脏数据拖垮整份日报）
        try:
            code = str(row.get("SECURITY_CODE", "")).strip()
            ticker = f"{code}.SH" if code.startswith(("6", "9")) else f"{code}.SZ"
            if ticker not in watchlist_map:
                continue
            watch = watchlist_map[ticker]
            appoint = _day(row.get("APPOINT_PUBLISH_DATE"))
            actual = _day(row.get("ACTUAL_PUBLISH_DATE"))
            if not appoint and not actual:
                # 日期全解析失败（格式变更/脏数据）：该行对日历无可用时点，跳过
                continue
            report_date = _day(row.get("REPORT_DATE"))
            days_until = (
                (date.fromisoformat(appoint) - today).days if appoint else None
            )
        except (ValueError, AttributeError) as exc:
            log(f"Warning: skip malformed disclosure row for "
                f"{row.get('SECURITY_CODE', '?')}: {exc}")
            continue
        results.append(
            {
                "ticker": ticker,
                "name": watch["name"],
                "market": watch["market"],
                "category": watch["category"],
                "reportDate": report_date,
                "reportTypeName": str(row.get("REPORT_TYPE_NAME", "") or "") or None,
                "appointDate": appoint,
                "actualDate": actual,
                "isPublished": str(row.get("IS_PUBLISH", "")) == "1",
                "date": actual or appoint,  # 兼容渲染器按 date 排序/判已披露
                "daysUntil": days_until,
                "source": "eastmoney-disclosure",
            }
        )

    results.sort(key=lambda r: (r.get("date") or "", r["ticker"]))
    if status is not None:
        status.update(state="ok", count=len(results),
                      period_start=window_start, period_end=window_end,
                      source="eastmoney-disclosure")
    return results


def fetch_profile(ticker: str, api_key: str) -> list[dict[str, Any]]:
    url = f"{FMP_BASE_URL}/profile?symbol={ticker}&apikey={api_key}"
    payload = request_json(url)
    if isinstance(payload, list):
        return [_stable_to_v3(row) for row in payload if isinstance(row, dict)]
    log(f"Warning: unexpected FMP profile response for {ticker}: {payload}")
    return []


def classify_market_cap(mkt_cap: Any, country: str = "US") -> str:
    if not isinstance(mkt_cap, (int, float)) or mkt_cap <= 0:
        return ""
    # USD thresholds; CN/HK tickers report in CNY/HKD so scale by ~7.
    scale = 7 if country.upper() in ("CN", "HK") else 1
    large = 10_000_000_000 * scale
    mid = 2_000_000_000 * scale
    if mkt_cap > large:
        return "Large"
    if mkt_cap > mid:
        return "Mid"
    return "Small"


def normalize_profile(raw: dict[str, Any], requested_ticker: str) -> dict[str, Any]:
    country = raw.get("country", "") or ""
    mkt_cap = raw.get("mktCap", 0)
    return {
        "ticker": raw.get("symbol", requested_ticker),
        "name": raw.get("companyName", ""),
        "sector": raw.get("sector", "Unknown"),
        "industry": raw.get("industry", ""),
        "market_cap": mkt_cap,
        "cap_label": classify_market_cap(mkt_cap, country),
        "exchange": raw.get("exchangeShortName", ""),
        "country": country,
    }


def fetch_tushare_profile(client: Any, ticker: str) -> dict[str, Any] | None:
    """Fetch profile for A-share (.SH/.SZ) or HK (.HK) via Tushare.

    FMP coverage for Chinese onshore equities is incomplete (e.g. 601857.SH),
    and Tushare is the authoritative source even when FMP happens to return
    data for a given A-share ticker.
    """
    try:
        if ticker.endswith(CN_SUFFIXES):
            frame = client.stock_basic(
                ts_code=ticker,
                fields="ts_code,name,area,industry,market,fullname",
            )
            if frame is None or frame.empty:
                return None
            row = frame.iloc[0]
            name = str(row.get("name", "") or "")
            industry = str(row.get("industry", "") or "")
            exchange = "SHA" if ticker.endswith(".SH") else "SHZ"
            country = "CN"
        elif ticker.endswith(HK_SUFFIX):
            frame = client.hk_basic(ts_code=ticker, fields="ts_code,name,fullname")
            if frame is None or frame.empty:
                return None
            row = frame.iloc[0]
            name = str(row.get("name", "") or "")
            industry = ""
            exchange = "HKG"
            country = "HK"
        else:
            return None
    except Exception as exc:  # noqa: BLE001
        log(f"Warning: tushare profile request failed for {ticker}: {exc}")
        return None

    market_cap = 0.0
    if ticker.endswith(CN_SUFFIXES):
        try:
            end_date = date.today()
            start_date = end_date - timedelta(days=14)
            mv_frame = client.daily_basic(
                ts_code=ticker,
                start_date=start_date.strftime("%Y%m%d"),
                end_date=end_date.strftime("%Y%m%d"),
                fields="ts_code,trade_date,total_mv",
            )
            if mv_frame is not None and not mv_frame.empty:
                latest = mv_frame.sort_values("trade_date", ascending=False).iloc[0]
                total_mv_wan = parse_float(latest.get("total_mv"))
                if total_mv_wan is not None:
                    market_cap = total_mv_wan * 10_000  # 万元 → 元
        except Exception as exc:  # noqa: BLE001
            log(f"Warning: tushare daily_basic failed for {ticker}: {exc}")

    return {
        "ticker": ticker,
        "name": name,
        "sector": industry or ("Hong Kong" if country == "HK" else "A-Share"),
        "industry": industry,
        "market_cap": market_cap,
        "cap_label": classify_market_cap(market_cap, country),
        "exchange": exchange,
        "country": country,
    }


def fetch_profiles(
    tickers: list[str], api_key: str, tushare_token: str, max_workers: int
) -> list[dict[str, Any]]:
    if not tickers:
        return []

    tushare_tickers = [
        t for t in tickers if t.endswith(CN_SUFFIXES) or t.endswith(HK_SUFFIX)
    ]
    fmp_tickers = [t for t in tickers if t not in tushare_tickers]

    if fmp_tickers and not api_key:
        raise RuntimeError(
            "FMP_API_KEY is required for --profile mode (non-A-share / non-HK tickers)"
        )

    profiles: list[dict[str, Any]] = []

    if fmp_tickers:
        with ThreadPoolExecutor(max_workers=min(max_workers, len(fmp_tickers))) as executor:
            futures = {
                executor.submit(fetch_profile, ticker, api_key): ticker
                for ticker in fmp_tickers
            }
            for future in as_completed(futures):
                ticker = futures[future]
                try:
                    raw_list = future.result()
                    if raw_list:
                        profiles.append(normalize_profile(raw_list[0], ticker))
                    else:
                        profiles.append(
                            {
                                "ticker": ticker,
                                "name": "",
                                "sector": "Unrecognized",
                                "error": "Not found in FMP",
                            }
                        )
                except Exception as exc:  # noqa: BLE001
                    log(f"Warning: failed to fetch profile for {ticker}: {exc}")
                    profiles.append(
                        {
                            "ticker": ticker,
                            "name": "",
                            "sector": "Unrecognized",
                            "error": sanitize_secrets(exc),
                        }
                    )

    if tushare_tickers:
        client = load_tushare_client(tushare_token) if tushare_token else None
        if client is None:
            for ticker in tushare_tickers:
                profiles.append(
                    {
                        "ticker": ticker,
                        "name": "",
                        "sector": "Unrecognized",
                        "error": "TUSHARE_TOKEN not set or tushare not installed",
                    }
                )
        else:
            with ThreadPoolExecutor(max_workers=min(max_workers, len(tushare_tickers))) as executor:
                futures = {
                    executor.submit(fetch_tushare_profile, client, ticker): ticker
                    for ticker in tushare_tickers
                }
                for future in as_completed(futures):
                    ticker = futures[future]
                    try:
                        profile = future.result()
                        if profile:
                            profiles.append(profile)
                        else:
                            profiles.append(
                                {
                                    "ticker": ticker,
                                    "name": "",
                                    "sector": "Unrecognized",
                                    "error": "Not found in Tushare",
                                }
                            )
                    except Exception as exc:  # noqa: BLE001
                        log(f"Warning: failed to fetch tushare profile for {ticker}: {exc}")
                        profiles.append(
                            {
                                "ticker": ticker,
                                "name": "",
                                "sector": "Unrecognized",
                                "error": str(exc),
                            }
                        )

    return sorted(profiles, key=lambda item: str(item.get("ticker", "")))


def parse_requested_tickers(value: str) -> list[str]:
    tickers = [token.strip().upper() for token in re.split(r"[\s,]+", value) if token.strip()]
    deduped: list[str] = []
    seen: set[str] = set()
    for ticker in tickers:
        if ticker not in seen:
            seen.add(ticker)
            deduped.append(ticker)
    return deduped


def fmp_quote_tickers(watchlist: list[dict[str, str]]) -> list[str]:
    """FMP 逐只 quote 的符号域门控（12-09 评审 r2 m8）：只服务个股行。

    INDEX/FUT/FX/CMDTY 跨资产腿各有 keyless 专属源（东财环球/腾讯/新浪/
    CNBC/FRED/mootdx），进 FMP 免费档只会 402 噪音+白耗配额；CN/.HK/.TDX
    同前排除。market 字段缺失时保守保留（向后兼容裸 dict 调用方）。"""
    skipped_markets = ("INDEX", "FUT", "FX", "CMDTY")
    return [
        item["ticker"]
        for item in watchlist
        if not item["ticker"].endswith(CN_SUFFIXES) and not item["ticker"].endswith(HK_SUFFIX)
        and not item["ticker"].endswith(".TDX")  # 板块指数不在 FMP，白占批量额度
        and item.get("market", "").strip().upper() not in skipped_markets
    ]


def build_snapshot(
    watchlist: list[dict[str, str]],
    api_key: str,
    tushare_token: str,
    env: dict[str, str],
    thresholds: dict[str, float],
    max_workers: int,
    include_earnings: bool,
) -> dict[str, Any]:
    watchlist_map = {item["ticker"]: item for item in watchlist}
    fmp_tickers = fmp_quote_tickers(watchlist)
    # A 股主源是 mootdx（TCP 无 Key，实时，覆盖 ETF）；tushare 降为首备用，
    # 只在主源路径没覆盖到时出手（.HK 票 mootdx 不服务，仍走 tushare 主源）。
    use_mootdx = mootdx_enabled(env)
    mootdx_tickers = (
        [item["ticker"] for item in watchlist if is_mootdx_ticker(item["ticker"])]
        if use_mootdx
        else []
    )
    tushare_tickers = [
        item["ticker"]
        for item in watchlist
        if (item["ticker"].endswith(CN_SUFFIXES) or item["ticker"].endswith(HK_SUFFIX))
        and item["ticker"] not in mootdx_tickers
    ]

    earnings_status: dict[str, Any] = {"state": "disabled"}
    cn_earnings_status: dict[str, Any] = {"state": "disabled"}
    quotes: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=4) as executor:
        quote_future = executor.submit(fetch_fmp_quotes, fmp_tickers, api_key, max_workers)
        mootdx_future = (
            executor.submit(fetch_mootdx_quotes, mootdx_tickers) if mootdx_tickers else None
        )
        tushare_future = executor.submit(
            fetch_tushare_quotes, tushare_tickers, tushare_token, max_workers
        )
        earnings_future = (
            executor.submit(fetch_earnings_calendar, api_key, watchlist_map, earnings_status)
            if include_earnings
            else None
        )
        cn_earnings_future = (
            executor.submit(
                fetch_cn_disclosure_calendar, watchlist_map, cn_earnings_status
            )
            if include_earnings
            else None
        )

        fmp_quotes = quote_future.result()
        # mootdx 全网不可用时（TCP 7709 被网络拦截等）这里会抛 RuntimeError——
        # 必须降级为空列表，让 CN 票落入 fallback 链（tushare→东财→…），
        # 而不是让整份日报 fail（对比 tushare 路径自身就是逐票 catch 的）。
        try:
            mootdx_quotes = mootdx_future.result() if mootdx_future else []
        except Exception as exc:  # noqa: BLE001
            log(f"Warning: mootdx primary batch failed; CN tickers go to fallback chain: {exc}")
            mootdx_quotes = []
        tushare_quotes = tushare_future.result()
        earnings = earnings_future.result() if earnings_future else []
        cn_earnings = cn_earnings_future.result() if cn_earnings_future else []
        earnings = earnings + cn_earnings
        earnings = _merge_earnings_status(earnings, earnings_status, cn_earnings_status)

    for raw in fmp_quotes:
        symbol = str(raw.get("symbol", "")).strip().upper()
        if symbol in watchlist_map:
            quotes.append(build_quote_record(raw, watchlist_map[symbol]))

    for raw in mootdx_quotes:
        symbol = str(raw.get("symbol", "")).strip().upper()
        if symbol in watchlist_map:
            quotes.append(build_quote_record(raw, watchlist_map[symbol]))

    for raw in tushare_quotes:
        symbol = str(raw.get("symbol", "")).strip().upper()
        if symbol in watchlist_map:
            quotes.append(build_quote_record(raw, watchlist_map[symbol]))

    fetched_tickers = {quote["ticker"] for quote in quotes}
    missing_items = [item for item in watchlist if item["ticker"] not in fetched_tickers]
    degradations: list[dict[str, Any]] = []
    if missing_items:
        log(
            f"Attempting fallback sources for {len(missing_items)} missing ticker(s): "
            f"{', '.join(item['ticker'] for item in missing_items)}"
        )
        fallback_raws = fetch_fallback_quotes(missing_items, env, max_workers, degradations)
        for raw in fallback_raws:
            symbol = str(raw.get("symbol", "")).strip().upper()
            if symbol in watchlist_map:
                quotes.append(build_quote_record(raw, watchlist_map[symbol]))
        still_missing = [
            item["ticker"]
            for item in missing_items
            if item["ticker"] not in {q["ticker"] for q in quotes}
        ]
        if still_missing:
            log(
                f"Warning: no quote data returned (even after fallbacks) for: "
                f"{', '.join(still_missing)}"
            )

    quotes.sort(key=lambda row: row["ticker"])
    movers = sorted(find_movers(quotes, thresholds), key=lambda row: abs(row["changesPercentage"]), reverse=True)
    return {
        "quotes": quotes,
        "movers": movers,
        "earnings": earnings,
        "meta": {
            "fetched_at": datetime.now(timezone.utc).isoformat(),
            "quotes": {
                "state": "ok" if len(quotes) == len(watchlist) else "partial" if quotes else "unavailable",
                "requested": len(watchlist), "received": len(quotes),
                "missing_tickers": [x["ticker"] for x in watchlist
                                    if x["ticker"] not in {q["ticker"] for q in quotes}],
                # spec §3.3 拍板 #2 ①：降级链结构化清单（曾试过而未命中的每一环），
                # persist 钩子透传成运行账本 data-close 的 missing 数组
                "degradations": sorted(degradations, key=lambda d: (d.get("ticker", ""), d.get("source_tried", ""))),
            },
            "earnings": earnings_status,
        },
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Fetch watchlist quotes, movers, and earnings")
    parser.add_argument(
        "--profile",
        metavar="TICKERS",
        help="Comma-separated tickers to fetch from FMP profile endpoint instead of quote mode",
    )
    parser.add_argument(
        "--max-workers",
        type=int,
        default=8,
        help="Maximum worker threads for parallel API calls",
    )
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    try:
        script_dir = Path(__file__).resolve().parent
        workspace_root = find_workspace_root(script_dir)
        config_dir = resolve_config_dir(workspace_root)
        config = load_config(resolve_config_path(config_dir))
        env = load_env(resolve_env_path(config_dir))
    except Exception as exc:  # noqa: BLE001
        log(f"Error: {exc}")
        return 1

    api_key = env["FMP_API_KEY"]
    tushare_token = env["TUSHARE_TOKEN"]
    config_thresholds = config.get("thresholds") or {}
    if not isinstance(config_thresholds, dict):
        log("Warning: config.thresholds is not a mapping, using defaults")
        config_thresholds = {}
    config_modules = config.get("modules") or {}
    if not isinstance(config_modules, dict):
        log("Warning: config.modules is not a mapping, using defaults")
        config_modules = {}
    thresholds = {
        **DEFAULT_THRESHOLDS,
        **config_thresholds,
    }

    try:
        if args.profile:
            tickers = parse_requested_tickers(args.profile)
            payload = {
                "profiles": fetch_profiles(
                    tickers, api_key, tushare_token, max(args.max_workers, 1)
                )
            }
        else:
            watchlist = parse_watchlist(resolve_watchlist_path(config_dir))
            payload = build_snapshot(
                watchlist=watchlist,
                api_key=api_key,
                tushare_token=tushare_token,
                env=env,
                thresholds=thresholds,
                max_workers=max(args.max_workers, 1),
                include_earnings=bool(config_modules.get("earnings", True)),
            )
    except Exception as exc:  # noqa: BLE001
        log(f"Error: {exc}")
        return 1

    json.dump(payload, sys.stdout, ensure_ascii=False, indent=2)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
