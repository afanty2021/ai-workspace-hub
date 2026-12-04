#!/usr/bin/env python3
"""飞书推送：把日报 Markdown 发到飞书（群自定义机器人 Webhook / 应用机器人 App Bot）。

参照 daily_stock_analysis（MIT，ZhuLinsen）的 notification_sender/feishu_sender.py：

- 路由：配了 FEISHU_WEBHOOK_URL 走群自定义机器人 Webhook；没配则走 App Bot 三元组
  FEISHU_APP_ID + FEISHU_APP_SECRET + FEISHU_CHAT_ID；都没配=跳过（exit 0）。
- 安全设置：签名校验（以 ``timestamp + "\\n" + secret`` 为密钥的 HmacSHA256，空消息，
  base64）与关键词前缀可同时生效，对应飞书机器人安全设置的同名两项。
- 版式：Markdown → lark_md（标题转加粗、列表转 •、引用去标记）；卡片（interactive）优先、
  纯文本兜底；超长按请求体字节数自动分片。卡片默认 JSON 2.0（``FEISHU_CARD_VERSION=2``，
  2026-12-03 试验卡实测 Webhook 收 2.0 卡 code=0、表格渲染正常）——表格保留 md 表格语法
  直排，超预算断表时每片重发表头；``FEISHU_CARD_VERSION=1`` 回滚旧版（表格转「列：值」行）。

与参照实现的三处差异（2026-12-03 接线）：

1. App Bot 不依赖 lark-oapi SDK，直接调同一 OpenAPI（im/v1/messages），零新增依赖。
2. 分片预算按「序列化后的实际请求体字节数」计量——官方限制是 Webhook 请求体整体
   ≤20KB、App Bot 卡片消息 ≤30KB；参照按正文字节计，漏算 JSON 包装与转义。
3. 本地发送账本 data/.state/feishu-sent.jsonl：同一内容整单推成功后自动跳过，分片
   半途失败则从断点续推——无人值守档重跑不会刷出重复卡片。

用法::

    feishu_notify.py --check                       # 只读诊断，不发消息
    feishu_notify.py --file output/daily-watch/2026-12/2026-12-03.md
    feishu_notify.py --file <报告.md> --dry-run    # 只分片不发送

退出码：0=已推送 / 跳过（未配置、已推过）；1=发送失败；2=用法或文件错误。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import json
import os
import re
import sys
import time
import uuid
from dataclasses import dataclass, replace
from io import StringIO
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit

import requests

from workspace_paths import ENV_FILE_CANDIDATES, find_workspace_root

# Windows 控制台可能默认 cp1252/GBK，统一 UTF-8 输出避免中文触发 UnicodeEncodeError
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

# 读取顺序：feishu.env 优先于 daily-watchlist.env / .env；进程环境变量最高。
FEISHU_ENV_FILES = ("feishu.env", *ENV_FILE_CANDIDATES)
LEDGER_REL = Path(".state") / "feishu-sent.jsonl"
DEFAULT_MAX_BYTES = 20000
DEFAULT_CARD_VERSION = 2
MIN_MAX_BYTES = 1000
# 飞书 JSON 2.0 卡官方限制：单张卡片最多 5 个表格组件（超限 HTTP 200 code=11246 / ErrCode 11310）
MAX_TABLES_PER_CARD = 5
REQUEST_TIMEOUT = 30
CHUNK_PAUSE_SECONDS = 1.0
RATE_LIMIT_RETRY_SECONDS = 2.0
APP_SEND_RETRIES = 3
APP_SEND_BACKOFF_SECONDS = (1.0, 2.0, 4.0)
CARD_SUBTITLE = "AI Workspace Hub 自动推送"
BASE_URLS = {"feishu": "https://open.feishu.cn", "lark": "https://open.larksuite.com"}
RECEIVE_ID_TYPES = ("chat_id", "open_id", "union_id", "user_id", "email")
PLACEHOLDER_PREFIXES = ("your_", "replace_")
# 飞书自定义机器人频控码（官方：单机器人 100 次/分钟、5 次/秒）
RATE_LIMIT_CODES = {11232}
ERROR_HINTS = {
    19024: "关键词校验失败——机器人开了「自定义关键词」，请在配置里补 FEISHU_WEBHOOK_KEYWORD",
    19021: "签名校验失败——机器人开了「签名校验」，请在配置里补 FEISHU_WEBHOOK_SECRET",
    19001: "Webhook 地址参数无效——核对 FEISHU_WEBHOOK_URL 是否完整、机器人是否已被移除",
    19002: "机器人不存在——到群设置里重新复制 Webhook 地址",
}

HEADING_RE = re.compile(r"^#{1,6}\s+(.+?)\s*#*\s*$")
SEPARATOR_ROW_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$")
BOLD_LINE_RE = re.compile(r"^\*\*[^*]+\*\*$")
H1_RE = re.compile(r"^#\s+(.+?)\s*$")
FRONTMATTER_RE = re.compile(r"\A---\n.*?\n---\n", re.S)


def log(message: str) -> None:
    print(f"[feishu] {message}", file=sys.stderr, flush=True)


def _nbytes(text: str) -> int:
    return len(text.encode("utf-8"))


def _dumps(obj: Any) -> str:
    # ensure_ascii=False：请求体按 UTF-8 原样发，字节数与本地计量一致（默认转义会让中文变 6 字节）
    return json.dumps(obj, ensure_ascii=False)


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class FeishuSettings:
    webhook_url: str = ""
    webhook_secret: str = ""
    webhook_keyword: str = ""
    app_id: str = ""
    app_secret: str = ""
    chat_id: str = ""
    receive_id_type: str = "chat_id"
    domain: str = "feishu"
    max_bytes: int = DEFAULT_MAX_BYTES
    card_version: int = DEFAULT_CARD_VERSION
    sources: tuple[str, ...] = ()

    @property
    def mode(self) -> str:
        """webhook / app_bot / 空串（未配置）。Webhook 优先，与参照实现一致。"""
        if self.webhook_url:
            return "webhook"
        if self.app_id and self.app_secret and self.chat_id:
            return "app_bot"
        return ""

    @property
    def app_bot_partial(self) -> bool:
        return not self.webhook_url and bool(
            self.app_id or self.app_secret or self.chat_id
        ) and self.mode != "app_bot"


def _usable(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or value.lower().startswith(PLACEHOLDER_PREFIXES):
        return ""
    return value


def _parse_env_text(raw_text: str) -> dict[str, str]:
    try:
        from dotenv import dotenv_values
    except ImportError:
        dotenv_values = None  # type: ignore[assignment]
    if dotenv_values is not None:
        return {k: v for k, v in dotenv_values(stream=StringIO(raw_text)).items() if v is not None}
    parsed: dict[str, str] = {}
    for line in raw_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        parsed[key.strip()] = value.strip().strip('"').strip("'")
    return parsed


def _load_env_file(path: Path) -> None:
    # 与 fetch_market_data.load_env_file 同约定：已存在的环境变量优先，文件只补空缺
    for key, value in _parse_env_text(path.read_text(encoding="utf-8-sig")).items():
        if key not in os.environ:
            os.environ[key] = value


def load_settings(config_dir: Path | None = None) -> FeishuSettings:
    if config_dir is None:
        try:
            config_dir = find_workspace_root(Path(__file__).resolve().parent) / "config"
        except FileNotFoundError:
            config_dir = Path.cwd() / "config"
    sources: list[str] = []
    # 文件只补环境变量里没有的键 → 先加载的优先级最高：feishu.env > daily-watchlist.env > .env
    for name in FEISHU_ENV_FILES:
        path = config_dir / name
        if path.is_file():
            _load_env_file(path)
            sources.append(f"config/{name}")
    raw_max = os.environ.get("FEISHU_MAX_BYTES", "").strip()
    try:
        max_bytes = int(raw_max) if raw_max else DEFAULT_MAX_BYTES
    except ValueError:
        log(f"FEISHU_MAX_BYTES={raw_max!r} 不是整数，回退 {DEFAULT_MAX_BYTES}")
        max_bytes = DEFAULT_MAX_BYTES

    raw_card = os.environ.get("FEISHU_CARD_VERSION", "").strip()
    card_version = DEFAULT_CARD_VERSION
    if raw_card:
        try:
            card_version = int(raw_card)
        except ValueError:
            card_version = -1
        if card_version not in (1, 2):
            log(f"FEISHU_CARD_VERSION={raw_card!r} 无效（只认 1/2），回退 {DEFAULT_CARD_VERSION}")
            card_version = DEFAULT_CARD_VERSION

    receive_id_type = (_usable("FEISHU_RECEIVE_ID_TYPE") or "chat_id").lower()
    if receive_id_type not in RECEIVE_ID_TYPES:
        log(f"FEISHU_RECEIVE_ID_TYPE={receive_id_type!r} 无效，回退 chat_id")
        receive_id_type = "chat_id"
    domain = (_usable("FEISHU_DOMAIN") or "feishu").lower()
    if domain not in BASE_URLS:
        log(f"FEISHU_DOMAIN={domain!r} 无效，回退 feishu")
        domain = "feishu"
    return FeishuSettings(
        webhook_url=_usable("FEISHU_WEBHOOK_URL"),
        # FEISHU_SECRET / FEISHU_KEYWORDS 是 daily_stock_analysis 早期文档里的旧名，一并认
        webhook_secret=_usable("FEISHU_WEBHOOK_SECRET") or _usable("FEISHU_SECRET"),
        webhook_keyword=_usable("FEISHU_WEBHOOK_KEYWORD") or _usable("FEISHU_KEYWORDS"),
        app_id=_usable("FEISHU_APP_ID"),
        app_secret=_usable("FEISHU_APP_SECRET"),
        chat_id=_usable("FEISHU_CHAT_ID"),
        receive_id_type=receive_id_type,
        domain=domain,
        max_bytes=max_bytes,
        card_version=card_version,
        sources=tuple(sources),
    )


def validate_webhook_url(url: str) -> str | None:
    """返回错误说明；None=合法。凭据只允许走 https，回环地址除外（单测用）。"""
    parts = urlsplit(url)
    if parts.scheme not in {"https", "http"} or not parts.hostname:
        return "FEISHU_WEBHOOK_URL 缺少协议头或主机名"
    if parts.scheme == "https":
        return None
    if parts.hostname.lower() in {"127.0.0.1", "localhost", "::1"}:
        return None
    return "FEISHU_WEBHOOK_URL 必须是 https（或 http 回环地址）"


# ---------------------------------------------------------------------------
# 版式：Markdown → lark_md
# ---------------------------------------------------------------------------


def strip_frontmatter(text: str) -> str:
    return FRONTMATTER_RE.sub("", text, count=1)


def split_table_row(line: str) -> list[str]:
    """按未转义竖线切单元格；`\\|` 还原为字面竖线。"""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    buf: list[str] = []
    i = 0
    while i < len(stripped):
        ch = stripped[i]
        if ch == "\\" and i + 1 < len(stripped) and stripped[i + 1] in "|\\":
            buf.append(stripped[i + 1])
            i += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
        else:
            buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _escape_cell(cell: str) -> str:
    # split_table_row 已把 `\|` 还原成字面竖线，重拼 md 表格时要再转义回去
    return cell.replace("|", "\\|")


def _flush_table(rows: list[str], out: list[str], table_style: str = "bullets") -> None:
    if not rows:
        return
    # 分隔行只按位置认（表格第 2 行）：数据区里全 `-` 的占位行是数据，不是分隔行
    rows = [row for index, row in enumerate(rows) if not (index == 1 and SEPARATOR_ROW_RE.match(row))]
    parsed = [split_table_row(row) for row in rows]
    if not parsed:
        out.extend(rows)
        return
    if table_style == "markdown":
        # 卡片 JSON 2.0 版式：表格保留 md 表格语法直排（实测渲染为真表格）
        width = max(len(cells) for cells in parsed)
        header = [
            (parsed[0][idx] if idx < len(parsed[0]) and parsed[0][idx] else f"列{idx + 1}")
            for idx in range(width)
        ]
        lines = [
            "| " + " | ".join(_escape_cell(cell) for cell in header) + " |",
            "| " + " | ".join(["---"] * width) + " |",
        ]
        for cells in parsed[1:]:
            cells = cells + [""] * (width - len(cells))
            lines.append("| " + " | ".join(_escape_cell(cell) for cell in cells) + " |")
        if out and out[-1].strip():
            # 表前补段落边界（2026-12-04 评审 I-1）：小标题/正文与表格之间没有空行时，整段首行不是
            # 竖线，is_table_block 判为非表格——既不计入单卡表数（JSON 2.0 卡最多 5 个表格组件），
            # 超预算时也不按数据行切
            out.append("")
        out.extend(lines)
        return
    header, body = parsed[0], parsed[1:]
    if not body:
        out.append("• " + " | ".join(header))
        return
    for cells in body:
        pairs = []
        # 短行按表头补齐空值（渲染器关闭态行会少格），长行多出的格用「列N」命名
        for idx in range(max(len(cells), len(header))):
            cell = cells[idx] if idx < len(cells) else ""
            key = header[idx] if idx < len(header) and header[idx] else f"列{idx + 1}"
            pairs.append(f"{key}：{cell}")
        out.append("• " + " | ".join(pairs))


def _convert_line(line: str) -> str:
    stripped = line.lstrip()
    indent = line[: len(line) - len(stripped)]
    heading = HEADING_RE.match(stripped)
    if heading:
        return f"**{heading.group(1).strip()}**"
    if stripped.startswith(">"):
        return indent + stripped.lstrip("> ").rstrip()
    if stripped.strip() in {"---", "***", "___"}:
        return "────────"
    if stripped.startswith("- "):
        return f"{indent}• {stripped[2:].strip()}"
    return line.rstrip()


def _close_table(rows: list[str], out: list[str], table_style: str, next_line: str = "") -> None:
    """表格段落收尾：刷出表格；v2 版式下若紧跟着非空行（正文/围栏），补一个空行作段落边界。

    表后边界让「表尾紧贴正文」不再粘进表格段落（渲染层可能把正文吞成表格行）。
    v1（bullets）不补，行为与修复前逐字节一致。
    """
    if not rows:
        return
    _flush_table(rows, out, table_style)
    if table_style == "markdown" and next_line.strip():
        out.append("")


def format_feishu_markdown(content: str, table_style: str = "bullets") -> str:
    """通用 Markdown → 飞书 lark_md：标题转加粗、列表转 •；管道表按 table_style 处理。

    ``table_style="bullets"``（卡片 v1）转「列：值」行；``"markdown"``（卡片 v2）保留
    md 表格语法直排，并保证表格前后有段落边界（表格自成一段，单卡表数才数得准）。
    """
    text = strip_frontmatter(content).replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    table: list[str] = []
    in_fence = False
    for raw in text.split("\n"):
        line = raw.rstrip()
        if line.lstrip().startswith("```"):
            _close_table(table, out, table_style, line)
            table = []
            in_fence = not in_fence
            out.append(line)
            continue
        if in_fence:
            out.append(line)
            continue
        if line.strip().startswith("|"):
            table.append(line)
            continue
        _close_table(table, out, table_style, line)
        table = []
        out.append(_convert_line(line))
    _flush_table(table, out, table_style)

    collapsed: list[str] = []
    prev_blank = False
    for line in out:
        blank = not line.strip()
        if blank and prev_blank:
            continue
        collapsed.append(line)
        prev_blank = blank
    return "\n".join(collapsed).strip()


def derive_title(text: str, path: Path) -> str:
    in_fence = False
    for line in strip_frontmatter(text).splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = H1_RE.match(line)
        if match:
            return match.group(1).strip()
    return path.stem


# ---------------------------------------------------------------------------
# 分片
# ---------------------------------------------------------------------------


def _is_heading_like(paragraph: str) -> bool:
    return bool(BOLD_LINE_RE.match(paragraph.strip()))


def is_table_block(paragraph: str) -> bool:
    """md 表格块：首行以竖线开头、第二行是分隔行（v2 版式保留的表格形态）。"""
    lines = paragraph.split("\n")
    return len(lines) >= 2 and lines[0].lstrip().startswith("|") and bool(
        SEPARATOR_ROW_RE.match(lines[1])
    )


def _split_table_rows(block: str, fits: Callable[[str], bool]) -> list[str] | None:
    """超预算表格按数据行切，每片重发表头+分隔行——单片仍是完整可渲染的表格。

    表头（连同探针里的片首小标题）连一个数据字符都装不下时返回 None，由调用方退回行/字符硬切。
    """
    lines = block.split("\n")
    head, data = lines[:2], lines[2:]
    pieces: list[str] = []
    current = list(head)
    for row in data:
        if fits("\n".join(current + [row])):
            current.append(row)
            continue
        if len(current) > len(head):
            pieces.append("\n".join(current))
            current = list(head)
        while row and not fits("\n".join(current + [row])):
            if len(current) > len(head):
                pieces.append("\n".join(current))
                current = list(head)
            if not fits("\n".join(current + [row[:1]])):
                # 表头（连同探针里的片首小标题）连一个字符都装不下：交调用方退回行/字符硬切
                return None
            piece, row = _hard_split_line(row, lambda s: fits("\n".join(current + [s])))
            pieces.append("\n".join(current + [piece]))
            current = list(head)
        if row:
            current.append(row)
    if len(current) > len(head):
        pieces.append("\n".join(current))
    return pieces


def _split_paragraphs(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]


def _hard_split_line(line: str, fits: Callable[[str], bool]) -> tuple[str, str]:
    """单行都超预算：二分找能装下的最长前缀（按码点切，不会切坏多字节字符）。"""
    if not fits(line[0]):
        raise ValueError("单片预算过小，连一个字符都装不下；调大 FEISHU_MAX_BYTES")
    lo, hi = 1, len(line)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fits(line[:mid]):
            lo = mid
        else:
            hi = mid - 1
    return line[:lo], line[lo:]


def _split_oversized(text: str, fits: Callable[[str], bool]) -> list[str]:
    """超预算段落按行硬分；片首小标题不让它单独成片（后续超长行的首段能跟着它就并进同一片）。"""
    pieces: list[str] = []
    current: list[str] = []
    for line in text.split("\n"):
        pending = line
        while True:
            if fits("\n".join(current + [pending])):
                current.append(pending)
                break
            if current:
                joined = "\n".join(current)
                core = joined.rstrip("\n")
                if core and _is_heading_like(core) and fits(core + "\n\n" + pending[:1]):
                    head, pending = _hard_split_line(pending, lambda s: fits(core + "\n\n" + s))
                    pieces.append(core + "\n\n" + head)
                    current = []
                    if not pending:
                        break
                    continue
                pieces.append(joined)
                current = []
                continue
            piece, pending = _hard_split_line(pending, fits)
            pieces.append(piece)
            if not pending:
                break
    if current:
        pieces.append("\n".join(current))
    return pieces or [""]


def chunk_text(text: str, fits: Callable[[str], bool], max_tables: int | None = None) -> list[str]:
    """贪心分块：段落装得下就装；段落单独超预算时降级——表格按数据行切（每片重发表头）、
    其余按行、再按字符硬切。

    ``fits(chunk)`` 由调用方按「加上包装后的实际请求体字节数 ≤ 上限」判定。
    ``max_tables`` 限制单片表格块数（飞书 JSON 2.0 卡官方上限 5 个表格组件，None=不限）——
    片内表数达上限时即使字节装得下也断片。
    断点优先落在段落边界，片尾不留孤立小标题（随下片走）。
    """
    chunks: list[str] = []
    current: list[str] = []
    tables_in_current = 0
    for paragraph in _split_paragraphs(text):
        is_table = is_table_block(paragraph)
        room_left = max_tables is None or tables_in_current + (1 if is_table else 0) <= max_tables
        if fits("\n\n".join(current + [paragraph])) and room_left:
            current.append(paragraph)
            tables_in_current += 1 if is_table else 0
            continue
        # 当前片装不下这一段（字节或表数超限）：先结算——尾部若是小标题则挪到下一片
        tail = [current.pop()] if current and _is_heading_like(current[-1]) else []
        if current:
            chunks.append("\n\n".join(current))
        current = tail
        tables_in_current = 0
        room_left = max_tables is None or (1 if is_table else 0) <= max_tables
        if fits("\n\n".join(current + [paragraph])) and room_left:
            current.append(paragraph)
            tables_in_current += 1 if is_table else 0
            continue
        # 这一段单独都超预算：表格按数据行切（每片重发表头），其余连同挪来的小标题按行硬分
        if is_table_block(paragraph):
            # 探针带上片首小标题：标题只会粘到首片，但每片都按最宽形态预留，保证不超限
            def table_fits(piece: str) -> bool:
                return fits("\n\n".join(current + [piece]))

            pieces = _split_table_rows(paragraph, table_fits)
            if not pieces:
                # 表头（连同片首小标题）装不下 / 仅表头无数据行：退回行/字符硬切（表格形态舍弃，内容不丢）
                pieces = _split_oversized("\n\n".join(current + [paragraph]), fits)
            else:
                if current:
                    pieces[0] = "\n\n".join(current + [pieces[0]])
                tables_in_current = 1  # 拆出的每片都是完整表格块；片尾这片计入下片表数
        else:
            pieces = _split_oversized("\n\n".join(current + [paragraph]), fits)
        chunks.extend(pieces[:-1])
        current = [pieces[-1]]
    if current:
        chunks.append("\n\n".join(current))
    return chunks


def page_marker(index: int, total: int) -> str:
    return f"\n\n📄 {index}/{total}"


# ---------------------------------------------------------------------------
# 发送
# ---------------------------------------------------------------------------


def build_sign_fields(secret: str, *, now: float | None = None) -> dict[str, str]:
    """飞书签名校验：HmacSHA256(key=timestamp+"\\n"+secret, msg=空) → base64。"""
    timestamp = str(int(time.time() if now is None else now))
    digest = hmac.new(f"{timestamp}\n{secret}".encode("utf-8"), digestmod=hashlib.sha256)
    return {"timestamp": timestamp, "sign": base64.b64encode(digest.digest()).decode("ascii")}


def build_card(title: str, body: str, card_version: int = DEFAULT_CARD_VERSION) -> dict[str, Any]:
    """卡片 JSON：v2（默认）走 schema 2.0（markdown 元素，表格直排）；v1 为旧版 div+lark_md。"""
    header = {
        "title": {"tag": "plain_text", "content": title},
        "subtitle": {"tag": "plain_text", "content": CARD_SUBTITLE},
        "template": "blue",
    }
    if card_version >= 2:
        return {
            "schema": "2.0",
            "config": {"update_multi": True},
            "header": header,
            "body": {"direction": "vertical", "elements": [{"tag": "markdown", "content": body}]},
        }
    return {
        "config": {"wide_screen_mode": True},
        "header": header,
        "elements": [{"tag": "div", "text": {"tag": "lark_md", "content": body}}],
    }


def _post_json(
    url: str, payload: dict[str, Any], *, headers: dict[str, str] | None = None,
    timeout: float = REQUEST_TIMEOUT,
) -> tuple[int, Any]:
    data = _dumps(payload).encode("utf-8")
    merged = {"Content-Type": "application/json; charset=utf-8", **(headers or {})}
    response = requests.post(url, data=data, headers=merged, timeout=timeout)
    try:
        parsed = response.json()
    except ValueError:
        parsed = None
    return response.status_code, parsed


def _result_of(parsed: Any) -> tuple[Any, str]:
    if not isinstance(parsed, dict):
        return None, ""
    code = parsed.get("code", parsed.get("StatusCode"))
    message = parsed.get("msg") or parsed.get("StatusMessage") or ""
    return code, str(message)


class Sender:
    mode = ""
    target = ""

    def __init__(self, settings: FeishuSettings, title: str, max_bytes: int) -> None:
        if max_bytes < MIN_MAX_BYTES:
            raise ValueError(f"单片预算 {max_bytes} 字节低于下限 {MIN_MAX_BYTES}")
        self.settings = settings
        self.title = title
        self.max_bytes = max_bytes
        self.keyword = settings.webhook_keyword

    def _decorate(self, body: str) -> str:
        """关键词前缀：飞书只校验文本类字段，每条消息（含兜底文本）都要带。"""
        return f"{self.keyword}\n{body}" if self.keyword else body

    def body_bytes(self, title: str, body: str) -> int:
        """实际请求体字节数（body 为已加前缀的最终文本）。"""
        raise NotImplementedError

    def measure(self, title: str, body: str) -> int:
        return self.body_bytes(title, self._decorate(body))

    def fits(self, chunk: str) -> bool:
        # 预留最宽的页码标记与标题后缀，保证分片数确定后实际发送仍不超限
        return self.measure(self.title + "（99/99）", chunk + page_marker(99, 99)) <= self.max_bytes

    def send_chunk(self, title: str, body: str) -> tuple[bool, str]:
        raise NotImplementedError


class WebhookSender(Sender):
    mode = "webhook"

    def __init__(self, settings: FeishuSettings, title: str, max_bytes: int) -> None:
        super().__init__(settings, title, max_bytes)
        self.url = settings.webhook_url
        self.target = settings.webhook_url
        self.secret = settings.webhook_secret
        # 签名字段每片现算；fits 探针按已带签名的最宽形态预留
        self.extra = build_sign_fields(self.secret) if self.secret else {}

    def _payload(self, title: str, body: str, *, card: bool) -> dict[str, Any]:
        if card:
            payload: dict[str, Any] = {
                "msg_type": "interactive",
                "card": build_card(title, body, self.settings.card_version),
            }
        else:
            payload = {"msg_type": "text", "content": {"text": body}}
        return {**self.extra, **payload}

    def body_bytes(self, title: str, body: str) -> int:
        return _nbytes(_dumps(self._payload(title, self._decorate(body), card=True)))

    def send_chunk(self, title: str, body: str) -> tuple[bool, str]:
        body = self._decorate(body)
        if self.secret:
            self.extra = build_sign_fields(self.secret)
        ok, detail = self._post(self._payload(title, body, card=True))
        if ok:
            return True, "card"
        ok_text, detail_text = self._post(self._payload(title, body, card=False))
        if ok_text:
            return True, f"text-fallback（卡片失败：{detail}）"
        return False, f"卡片：{detail}；文本：{detail_text}"

    def _post(self, payload: dict[str, Any]) -> tuple[bool, str]:
        for attempt in range(2):
            try:
                status, parsed = _post_json(self.url, payload)
            except requests.RequestException as exc:
                return False, f"网络异常 {type(exc).__name__}"
            code, message = _result_of(parsed)
            if status == 200 and code == 0:
                return True, "ok"
            rate_limited = status == 429 or code in RATE_LIMIT_CODES
            if rate_limited and attempt == 0:
                time.sleep(RATE_LIMIT_RETRY_SECONDS)
                continue
            hint = ERROR_HINTS.get(code)
            detail = f"HTTP {status} code={code}"
            if message:
                detail += f" msg={message}"
            if hint:
                detail += f"（{hint}）"
            return False, detail
        return False, "限流重试后仍失败"


class AppBotSender(Sender):
    mode = "app_bot"

    def __init__(self, settings: FeishuSettings, title: str, max_bytes: int) -> None:
        super().__init__(settings, title, max_bytes)
        self.base_url = BASE_URLS[settings.domain]
        self.target = f"{settings.app_id}|{settings.receive_id_type}:{settings.chat_id}"
        self._token: str | None = None

    def _request_payload(self, msg_type: str, content: str, send_uuid: str) -> dict[str, Any]:
        return {
            "receive_id": self.settings.chat_id,
            "msg_type": msg_type,
            "content": content,
            "uuid": send_uuid,
        }

    def body_bytes(self, title: str, body: str) -> int:
        payload = self._request_payload(
            "interactive", _dumps(build_card(title, body, self.settings.card_version)), "0" * 32,
        )
        return _nbytes(_dumps(payload))

    def _tenant_token(self) -> str:
        if self._token:
            return self._token
        url = f"{self.base_url}/open-apis/auth/v3/tenant_access_token/internal"
        status, parsed = _post_json(
            url, {"app_id": self.settings.app_id, "app_secret": self.settings.app_secret},
        )
        code, message = _result_of(parsed)
        token = parsed.get("tenant_access_token") if isinstance(parsed, dict) else None
        if status != 200 or code != 0 or not token:
            raise RuntimeError(f"获取 tenant_access_token 失败：HTTP {status} code={code} msg={message}")
        self._token = str(token)
        return self._token

    def send_chunk(self, title: str, body: str) -> tuple[bool, str]:
        body = self._decorate(body)
        try:
            token = self._tenant_token()
        except (requests.RequestException, RuntimeError) as exc:
            return False, f"{type(exc).__name__}: {exc}"
        # 同一片的卡片与文本兜底共用 uuid：卡片其实已送达只是回包丢失时，兜底会被飞书按 uuid 去重
        send_uuid = uuid.uuid4().hex
        ok, detail = self._post(
            token, "interactive", _dumps(build_card(title, body, self.settings.card_version)),
            send_uuid,
        )
        if ok:
            return True, "card"
        ok_text, detail_text = self._post(
            token, "text", _dumps({"text": body}), send_uuid
        )
        if ok_text:
            return True, f"text-fallback（卡片失败：{detail}）"
        return False, f"卡片：{detail}；文本：{detail_text}"

    def _post(
        self, token: str, msg_type: str, content: str, send_uuid: str,
    ) -> tuple[bool, str]:
        url = f"{self.base_url}/open-apis/im/v1/messages?receive_id_type={self.settings.receive_id_type}"
        headers = {"Authorization": f"Bearer {token}"}
        payload = self._request_payload(msg_type, content, send_uuid)
        last = ""
        for attempt in range(APP_SEND_RETRIES):
            try:
                status, parsed = _post_json(url, payload, headers=headers)
            except requests.RequestException as exc:
                last = f"网络异常 {type(exc).__name__}"
            else:
                code, message = _result_of(parsed)
                if status == 200 and code == 0:
                    return True, "ok"
                last = f"HTTP {status} code={code}"
                if message:
                    last += f" msg={message}"
            if attempt < APP_SEND_RETRIES - 1:
                time.sleep(APP_SEND_BACKOFF_SECONDS[min(attempt, len(APP_SEND_BACKOFF_SECONDS) - 1)])
        return False, last


def make_sender(settings: FeishuSettings, title: str, max_bytes: int | None = None) -> Sender:
    sender_cls: type[Sender]
    if settings.mode == "webhook":
        error = validate_webhook_url(settings.webhook_url)
        if error:
            raise ValueError(error)
        sender_cls = WebhookSender
    elif settings.mode == "app_bot":
        sender_cls = AppBotSender
    else:
        raise ValueError("飞书未配置：请在 config/feishu.env 填 FEISHU_WEBHOOK_URL 或 App Bot 三元组")
    return sender_cls(settings, title, settings.max_bytes if max_bytes is None else max_bytes)


def sender_fingerprint(sender: Sender, formatted: str) -> str:
    """发送账本的键：模式 + 目标 + 标题 + 预算 + 关键词 + 卡片版式 + 域 + 签名密钥 + 版式化正文
    ——任一变化即视为新内容（配置半途切换后按新单整推，避免断点续推错位）。"""
    parts = [
        sender.mode, sender.target, sender.title, str(sender.max_bytes), sender.keyword,
        str(sender.settings.card_version), sender.settings.domain, sender.settings.webhook_secret,
        formatted,
    ]
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# 发送账本（去重 + 断点续推）
# ---------------------------------------------------------------------------


def ledger_write(
    path: Path | None, key: str, *, status: str, done: int, total: int,
    mode: str, title: str, report: str, via: list[str] | None = None,
) -> None:
    if path is None:
        return
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "key": key, "status": status, "done": done, "total": total,
        "mode": mode, "title": title, "report": report,
    }
    if via is not None:
        entry["via"] = list(via)  # 每片版式（card / text-fallback…）——账本只证送达，版式看这里
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(_dumps(entry) + "\n")
    except OSError as exc:
        log(f"发送账本写入失败（{exc}）——已发片未记账，重跑会重发")


def ledger_latest(path: Path | None, key: str) -> dict[str, Any] | None:
    if path is None or not path.is_file():
        return None
    latest: dict[str, Any] | None = None
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("key") == key:
            latest = entry
    return latest


def push_report(
    settings: FeishuSettings,
    report_text: str,
    *,
    title: str,
    ledger: Path | None = None,
    force: bool = False,
    dry_run: bool = False,
    max_bytes: int | None = None,
    sleep: Callable[[float], None] = time.sleep,
    report: str = "",
) -> dict[str, Any]:
    table_style = "markdown" if settings.card_version >= 2 else "bullets"
    formatted = format_feishu_markdown(report_text, table_style=table_style)
    if not formatted:
        raise ValueError("报告去版式后内容为空")
    sender = make_sender(settings, title, max_bytes)
    chunks = chunk_text(
        formatted, sender.fits,
        max_tables=MAX_TABLES_PER_CARD if settings.card_version >= 2 else None,
    )
    total = len(chunks)
    key = sender_fingerprint(sender, formatted)
    result: dict[str, Any] = {
        "ok": True, "skipped": False, "reason": "", "mode": sender.mode,
        "title": title, "chunks": total, "sent": 0, "resumed_from": 0, "detail": "",
        "card_version": settings.card_version,
        "via": [] if not dry_run else None,
    }
    start = 0
    previous: dict[str, Any] | None = None
    if not force:
        previous = ledger_latest(ledger, key)
        if previous and previous.get("status") == "ok":
            try:
                done = int(previous.get("done", total))
            except (TypeError, ValueError):
                log(f"账本 done 字段异常（{previous.get('done')!r}），按全量已发处理")
                done = total
            result.update(skipped=True, reason="already_sent", sent=max(0, done))
            return result
        if previous:
            try:
                done = int(previous.get("done", 0))
            except (TypeError, ValueError):
                log(f"账本 done 字段异常（{previous.get('done')!r}），按 0 重推")
                done = 0
            start = max(0, min(done, total))
    result["resumed_from"] = start
    result["bytes"] = [
        sender.measure(
            title + (f"（{index + 1}/{total}）" if total > 1 else ""),
            chunks[index] + (page_marker(index + 1, total) if total > 1 else ""),
        )
        for index in range(total)
    ]
    if dry_run:
        result.update(skipped=True, reason="dry_run")
        return result
    if start > 0:
        # 续推承接前序片的版式记录：ok 行的 via 自足，只读 ok 行判降级时不漏早前片的 text-fallback；
        # 旧账本行没有 via 的片记 "unknown"
        carried = (previous or {}).get("via")
        carried = [str(via) for via in carried[:start]] if isinstance(carried, list) else []
        result["via"] = carried + ["unknown"] * (start - len(carried))

    def record(status: str, done: int) -> None:
        ledger_write(
            ledger, key, status=status, done=done, total=total,
            mode=sender.mode, title=title, report=report, via=result["via"],
        )

    sent = 0
    for index in range(start, total):
        body = chunks[index] + (page_marker(index + 1, total) if total > 1 else "")
        chunk_title = title + (f"（{index + 1}/{total}）" if total > 1 else "")
        ok, detail = sender.send_chunk(chunk_title, body)
        if not ok:
            result.update(ok=False, sent=sent, detail=detail)
            record("partial", done=index)
            return result
        sent += 1
        result["via"].append(detail)
        finished = index + 1 == total
        record("ok" if finished else "partial", done=index + 1)
        if not finished:
            sleep(CHUNK_PAUSE_SECONDS)
    result["sent"] = sent
    if previous is not None and 0 < total <= start:
        # 遗留/手编账本里 done==total 的 partial 行：没有剩余片可发，补一行 ok 让账本收敛
        record("ok", done=total)
    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def missing_app_bot_keys(settings: FeishuSettings) -> list[str]:
    return [
        name for name, value in (
            ("FEISHU_APP_ID", settings.app_id),
            ("FEISHU_APP_SECRET", settings.app_secret),
            ("FEISHU_CHAT_ID", settings.chat_id),
        ) if not value
    ]


def run_check(settings: FeishuSettings) -> int:
    print("飞书推送配置检查（只读，不发送）")
    if settings.sources:
        print(f"  配置来源：{', '.join(settings.sources)} + 环境变量")
    else:
        print("  配置来源：仅环境变量（config/ 下未找到 feishu.env / daily-watchlist.env）")
    if settings.app_bot_partial:
        print(f"  [FAIL] App Bot 凭据不全，缺：{', '.join(missing_app_bot_keys(settings))}")
        return 1
    if settings.mode == "webhook":
        error = validate_webhook_url(settings.webhook_url)
        print(f"  [{'OK' if not error else 'FAIL'}] 模式：群自定义机器人 Webhook")
        if error:
            print(f"         {error}")
            return 1
        print(f"  [OK] 签名校验：{'已配置' if settings.webhook_secret else '未配置'}"
              "（机器人若开了「签名校验」须配置 FEISHU_WEBHOOK_SECRET，否则发送报 19021）")
        print(f"  [OK] 关键词：{settings.webhook_keyword or '未配置'}"
              "（机器人若开了「自定义关键词」须配置 FEISHU_WEBHOOK_KEYWORD，否则发送报 19024）")
    elif settings.mode == "app_bot":
        print(f"  [OK] 模式：应用机器人（{settings.receive_id_type}={settings.chat_id}，domain={settings.domain}）")
        print("       需应用已开机器人能力并授予 im:message / im:message:send_as_bot，"
              "接收者须在应用可用范围内")
    else:
        print("  [FAIL] 未配置：请复制 tools/daily-watch/config-examples/feishu.env.example "
              "到 config/feishu.env 并填写")
        return 1
    if settings.max_bytes < MIN_MAX_BYTES:
        print(f"  [FAIL] 单片上限：{settings.max_bytes} 字节低于下限 {MIN_MAX_BYTES}"
              "——实际推送会被拒绝，请调大 FEISHU_MAX_BYTES")
        return 1
    print(f"  [OK] 单片上限：{settings.max_bytes} 字节（按请求体计，超长自动分片）")
    version_note = "JSON 2.0，表格直排" if settings.card_version >= 2 else "旧版 v1，表格转「列：值」行"
    print(f"  [OK] 卡片版式：v{settings.card_version}（{version_note}）")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="把日报 Markdown 推送到飞书（Webhook 优先，App Bot 次之）",
    )
    parser.add_argument("--file", help="要推送的 Markdown 报告路径")
    parser.add_argument("--title", help="卡片标题；缺省取报告首个一级标题")
    parser.add_argument("--check", action="store_true", help="只读诊断配置，不发送")
    parser.add_argument("--dry-run", action="store_true", help="只做版式转换与分片，不发送")
    parser.add_argument("--force", action="store_true", help="忽略发送账本，整单重发")
    parser.add_argument("--max-bytes", type=int, help="覆盖单片请求体上限（字节）")
    parser.add_argument(
        "--card-version", type=int, choices=(1, 2),
        help="覆盖卡片版式（缺省取 FEISHU_CARD_VERSION，默认 2=JSON 2.0 表格直排）",
    )
    parser.add_argument(
        "--ledger", help="发送账本路径（缺省 <workspace>/data/.state/feishu-sent.jsonl）",
    )
    return parser


def resolve_ledger_path(arg: str | None) -> Path | None:
    if arg:
        return Path(arg)
    try:
        root = find_workspace_root(Path(__file__).resolve().parent)
    except FileNotFoundError:
        root = Path.cwd()
    return root / "data" / LEDGER_REL


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = load_settings()
    if args.card_version:
        settings = replace(settings, card_version=args.card_version)
    if args.max_bytes is not None:
        settings = replace(settings, max_bytes=args.max_bytes)  # --check 也吃 --max-bytes：诊断与实发同一口径
    if args.check:
        return run_check(settings)
    if not args.file:
        log("缺少 --file（只看配置请用 --check）")
        return 2
    path = Path(args.file)
    if not path.is_file():
        log(f"文件不存在：{path}")
        return 2
    text = path.read_text(encoding="utf-8")
    title = args.title or derive_title(text, path)
    ledger = resolve_ledger_path(args.ledger)
    if not settings.mode:
        if settings.app_bot_partial:
            log("飞书 App Bot 凭据不全，缺 "
                + ", ".join(missing_app_bot_keys(settings)) + "——未推送")
            print(_dumps({
                "ok": False, "skipped": True, "reason": "app_bot_partial", "mode": "",
                "title": title, "chunks": 0, "sent": 0, "via": None, "detail": "",
            }))
            return 1
        log("飞书未配置（config/feishu.env），跳过推送")
        print(_dumps({
            "ok": True, "skipped": True, "reason": "not_configured", "mode": "",
            "title": title, "chunks": 0, "sent": 0, "via": None, "detail": "",
        }))
        return 0
    try:
        result = push_report(
            settings, text, title=title, ledger=ledger, report=str(path.resolve()),
            force=args.force, dry_run=args.dry_run, max_bytes=args.max_bytes,
        )
    except ValueError as exc:
        log(str(exc))
        print(_dumps({
            "ok": False, "skipped": True, "reason": "error", "mode": settings.mode,
            "title": title, "chunks": 0, "sent": 0, "via": None, "detail": str(exc),
        }))
        return 2
    print(_dumps(result))
    if result["skipped"]:
        log(f"跳过推送（{result['reason']}）")
    elif result["ok"]:
        log(f"已推送 {result['sent']}/{result['chunks']} 片（{result['mode']}）")
        for index, via in enumerate(result.get("via") or [], 1):
            if "text-fallback" in via:
                log(f"⚠️ 第 {index} 片卡片发送失败已降级文本——{via}")
    else:
        log(f"推送失败：{result['detail']}")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
