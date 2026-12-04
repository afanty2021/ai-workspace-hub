"""feishu_notify 单测（2026-12-03 飞书推送接线）：全封闭不联网。

真实 HTTP 路径走本机回环 mock server（Webhook 与 App Bot 两条链都按线上同款
`requests.post` 发请求），不 mock requests 本身。覆盖：

- lark_md 版式转换：标题/管道表（含转义竖线、短行补齐、仅表头）/列表/引用/围栏/frontmatter；
- 按请求体字节分片：段落优先、片尾不留孤立小标题、单行硬切不切坏多字节字符、内容零丢失；
- 签名金标准（openssl 独立算出的向量，非与实现同构互证）与关键词前缀；
- Webhook：卡片优先文本兜底、限流重试一次、非 JSON/HTTP 5xx/连接拒绝；
- App Bot：tenant_access_token → im/v1/messages、Bearer、uuid 幂等键、重试与兜底；
- 配置：文件优先级、环境变量最高、占位值忽略、旧键名别名、App Bot 凭据不全；
- 发送账本：整单去重、--force 重发、分片半途失败断点续推、内容变化即新单；
- CLI：--check / --dry-run / 退出码（0 已推或跳过、1 失败、2 用法错误）。
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import hmac
import io
import json
import os
import re
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from unittest.mock import patch

import _test_paths  # noqa: F401  （tools/daily-watch/scripts 上 sys.path）
import feishu_notify as fn

# openssl 独立计算：printf '' | openssl dgst -sha256 -hmac $'1700000000\nsecret123' -binary | base64
GOLDEN_SIGN = "/qnGl0ezH88t9JGJ/HtmF1mRPPq+U3DcSYxJ7gTFN08="
GOLDEN_TS = 1700000000
GOLDEN_SECRET = "secret123"


def _squash(text: str) -> str:
    """去全部空白后的字符序列——中文无空格分词，按 token 比对会误判。"""
    return re.sub(r"\s+", "", text)


def _card_md(card: dict[str, Any]) -> str:
    """卡片正文文本，v2（schema 2.0 / body.elements / markdown）与 v1（div/lark_md）两版通吃。"""
    if card.get("schema") == "2.0":
        return card["body"]["elements"][0]["content"]
    return card["elements"][0]["text"]["content"]


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 （http.server 约定命名）
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length)
        server: _MockFeishu = self.server  # type: ignore[assignment]
        server.requests.append({
            "path": self.path,
            "auth": self.headers.get("Authorization"),
            "ctype": self.headers.get("Content-Type"),
            "raw": raw,
            "body": json.loads(raw.decode("utf-8")),
        })
        if self.path == "/open-apis/auth/v3/tenant_access_token/internal":
            body = server.requests[-1]["body"]
            ok = body.get("app_id") == "cli_ok" and body.get("app_secret") == "sec_ok" \
                and not server.token_fail
            payload = ({"code": 0, "msg": "ok", "tenant_access_token": "t-test-token", "expire": 7200}
                       if ok else {"code": 10003, "msg": "app secret invalid"})
            self._send_json(200, payload)
            return
        script = server.responses.pop(0) if server.responses else {"status": 200, "json": {"code": 0}}
        if "raw" in script:
            data = script["raw"].encode("utf-8")
            self.send_response(script.get("status", 200))
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return
        self._send_json(script.get("status", 200), script["json"])

    def _send_json(self, status: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args: Any) -> None:  # 静默访问日志
        return


class _MockFeishu(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Handler)
        self.requests: list[dict[str, Any]] = []
        self.responses: list[dict[str, Any]] = []
        self.token_fail = False
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)
        self._thread.start()

    @property
    def base(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"

    def close(self) -> None:
        self.shutdown()
        self.server_close()
        self._thread.join(timeout=5)


class _ServerCase(unittest.TestCase):
    def setUp(self) -> None:
        self.server = _MockFeishu()
        self.addCleanup(self.server.close)
        # 重试/分片间隔退避全部免等待
        patcher = patch.object(fn.time, "sleep", lambda _s: None)
        patcher.start()
        self.addCleanup(patcher.stop)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def webhook(self, **kwargs: Any) -> fn.FeishuSettings:
        return fn.FeishuSettings(webhook_url=f"{self.server.base}/open-apis/bot/v2/hook/test", **kwargs)

    def appbot(self, **kwargs: Any) -> fn.FeishuSettings:
        return fn.FeishuSettings(
            app_id="cli_ok", app_secret="sec_ok", chat_id="ou_me", receive_id_type="open_id", **kwargs
        )

    def push(self, settings: fn.FeishuSettings, text: str, **kwargs: Any) -> dict[str, Any]:
        kwargs.setdefault("ledger", self.tmp / "ledger.jsonl")
        kwargs.setdefault("sleep", lambda _s: None)
        kwargs.setdefault("title", "T")
        return fn.push_report(settings, text, **kwargs)


# ---------------------------------------------------------------------------
# 版式
# ---------------------------------------------------------------------------


class FormatTests(unittest.TestCase):
    def test_headings_quotes_rules_bullets(self) -> None:
        src = (
            "# 一级\n\n## 二级 ###\n\n> 引用一行\n>>   \n\n---\n\n- 甲\n  - 乙\n1. 丙\n\n正文\r\n"
        )
        out = fn.format_feishu_markdown(src)
        self.assertEqual(
            out,
            "**一级**\n\n**二级**\n\n引用一行\n\n────────\n\n• 甲\n  • 乙\n1. 丙\n\n正文",
        )

    def test_table_to_key_value_rows(self) -> None:
        src = (
            "| 代码 | 名称 | 备注 |\n"
            "|:-----|:----:|-----:|\n"
            "| 600519 | 贵州茅台 | `a\\|b` |\n"
            "| 000001 | 平安银行 |\n"
            "| 300750 | 宁德时代 | x | 多出一格 |\n"
        )
        out = fn.format_feishu_markdown(src)
        self.assertEqual(
            out,
            "• 代码：600519 | 名称：贵州茅台 | 备注：`a|b`\n"
            "• 代码：000001 | 名称：平安银行 | 备注：\n"
            "• 代码：300750 | 名称：宁德时代 | 备注：x | 列4：多出一格",
        )

    def test_header_only_table_and_table_after_blank_line(self) -> None:
        self.assertEqual(fn.format_feishu_markdown("| 甲 | 乙 |\n|---|---|\n"), "• 甲 | 乙")
        self.assertEqual(
            fn.format_feishu_markdown("段落\n\n| 甲 |\n|---|\n| 1 |\n\n尾声"),
            "段落\n\n• 甲：1\n\n尾声",
        )

    def test_dash_placeholder_data_rows_are_kept(self) -> None:
        # A-I2：分隔行只按位置认（表格第 2 行）；数据区里全 `-` 的占位行是数据，不得静默吞掉
        src = "| 甲 | 乙 |\n|---|---|\n| - | - |\n| 1 | 2 |"
        self.assertEqual(fn.format_feishu_markdown(src), "• 甲：- | 乙：-\n• 甲：1 | 乙：2")
        out = fn.format_feishu_markdown(src, table_style="markdown")
        self.assertEqual(out.split("\n")[2], "| - | - |")

    def test_fenced_code_block_untouched(self) -> None:
        src = "```\n# 不是标题\n| 不是 | 表格 |\n```\n\n# 是标题"
        self.assertEqual(fn.format_feishu_markdown(src), "```\n# 不是标题\n| 不是 | 表格 |\n```\n\n**是标题**")

    def test_frontmatter_stripped_and_blank_lines_collapsed(self) -> None:
        src = "---\ntitle: x\n---\n\n\n\n# 标题\n\n\n正文\n"
        self.assertEqual(fn.format_feishu_markdown(src), "**标题**\n\n正文")

    def test_split_table_row_trailing_escaped_pipe(self) -> None:
        self.assertEqual(fn.split_table_row("| a | b\\| |"), ["a", "b|"])
        self.assertEqual(fn.split_table_row("a|b"), ["a", "b"])

    def test_derive_title(self) -> None:
        text = "```\n# 代码里的\n```\n\n# 真标题  \n正文"
        self.assertEqual(fn.derive_title(text, Path("x/2026-12-03-premarket.md")), "真标题")
        self.assertEqual(fn.derive_title("无标题", Path("x/stem.md")), "stem")


class FormatV2Tests(unittest.TestCase):
    """table_style="markdown"（卡片 JSON 2.0 版式）：表格保留 md 语法直排。"""

    def test_table_kept_as_markdown_with_separator_normalized(self) -> None:
        src = "| 代码 | 名称 |\n|:--|--:|\n| 600519 | 贵州茅台 |\n| 000001 | 平安银行 |"
        out = fn.format_feishu_markdown(src, table_style="markdown")
        lines = out.split("\n")
        self.assertEqual(lines[0], "| 代码 | 名称 |")
        self.assertEqual(lines[1], "| --- | --- |")
        self.assertEqual(lines[2:], ["| 600519 | 贵州茅台 |", "| 000001 | 平安银行 |"])
        self.assertTrue(fn.is_table_block(out))

    def test_ragged_rows_padded_and_extra_columns_named(self) -> None:
        src = "| 甲 | 乙 |\n|---|---|\n| 1 |\n| 2 | x | 多格 |"
        out = fn.format_feishu_markdown(src, table_style="markdown")
        self.assertEqual(
            out,
            "| 甲 | 乙 | 列3 |\n| --- | --- | --- |\n| 1 |  |  |\n| 2 | x | 多格 |",
        )

    def test_empty_header_cell_named(self) -> None:
        out = fn.format_feishu_markdown("| | 乙 |\n|---|---|\n| 1 | 2 |", table_style="markdown")
        self.assertTrue(out.startswith("| 列1 | 乙 |"), out[:30])

    def test_literal_pipe_in_cell_re_escaped(self) -> None:
        out = fn.format_feishu_markdown("| 备注 |\n|---|\n| a\\|b |", table_style="markdown")
        self.assertEqual(out.split("\n")[2], "| a\\|b |")

    def test_header_only_table_emits_header_and_separator(self) -> None:
        out = fn.format_feishu_markdown("| 甲 | 乙 |\n|---|---|", table_style="markdown")
        self.assertEqual(out, "| 甲 | 乙 |\n| --- | --- |")
        self.assertTrue(fn.is_table_block(out))

    def test_other_conversions_still_apply_around_tables(self) -> None:
        src = "# 标题\n\n| 甲 |\n|---|\n| 1 |\n\n- 列表"
        out = fn.format_feishu_markdown(src, table_style="markdown")
        self.assertEqual(out, "**标题**\n\n| 甲 |\n| --- |\n| 1 |\n\n• 列表")

    def test_fenced_table_untouched_in_v2(self) -> None:
        src = "```\n| 不是 | 表格 |\n|---|---|\n```\n\n# 标题"
        out = fn.format_feishu_markdown(src, table_style="markdown")
        self.assertIn("| 不是 | 表格 |\n|---|---|", out)

    def test_glued_table_gets_paragraph_boundaries_in_v2(self) -> None:
        # I-1：v2 版式保证表格前后有段落边界——小标题/正文与表格同段（无空行）时表格自成一段，
        # is_table_block 才认得出、单卡表数才数得准
        src = "**小标题**\n| 甲 | 乙 |\n|---|---|\n| 1 | 2 |\n表后紧贴的正文"
        out = fn.format_feishu_markdown(src, table_style="markdown")
        self.assertEqual(out, "**小标题**\n\n| 甲 | 乙 |\n| --- | --- |\n| 1 | 2 |\n\n表后紧贴的正文")
        self.assertTrue(fn.is_table_block(out.split("\n\n")[1]))

    def test_table_before_fence_gets_boundary_in_v2(self) -> None:
        out = fn.format_feishu_markdown("| 甲 |\n|---|\n| 1 |\n```\n代码\n```", table_style="markdown")
        self.assertEqual(out, "| 甲 |\n| --- |\n| 1 |\n\n```\n代码\n```")

    def test_v1_bullets_layout_untouched_by_boundary_fix(self) -> None:
        # v1 不补边界：表格转「列：值」行，与修复前逐字节一致
        src = "**小标题**\n| 甲 | 乙 |\n|---|---|\n| 1 | 2 |\n表后紧贴的正文"
        self.assertEqual(
            fn.format_feishu_markdown(src, table_style="bullets"),
            "**小标题**\n• 甲：1 | 乙：2\n表后紧贴的正文",
        )


class CardVersionTests(unittest.TestCase):
    def test_v2_card_schema_structure(self) -> None:
        card = fn.build_card("标题", "正文", 2)
        self.assertEqual(card["schema"], "2.0")
        self.assertEqual(card["config"], {"update_multi": True})
        self.assertEqual(card["header"]["title"]["content"], "标题")
        self.assertEqual(card["header"]["template"], "blue")
        self.assertEqual(card["body"]["direction"], "vertical")
        self.assertEqual(card["body"]["elements"], [{"tag": "markdown", "content": "正文"}])
        self.assertNotIn("elements", card)  # 旧版顶层 elements 不应出现

    def test_v1_card_unchanged_and_default_is_v2(self) -> None:
        v1 = fn.build_card("标题", "正文", 1)
        self.assertNotIn("schema", v1)
        self.assertEqual(v1["config"], {"wide_screen_mode": True})
        self.assertEqual(v1["elements"][0]["text"]["tag"], "lark_md")
        self.assertEqual(
            fn.build_card("T", "B"), fn.build_card("T", "B", fn.DEFAULT_CARD_VERSION),
        )


# ---------------------------------------------------------------------------
# 分片
# ---------------------------------------------------------------------------


def _fits(limit: int):
    return lambda chunk: len(chunk.encode("utf-8")) <= limit


class ChunkTests(unittest.TestCase):
    def test_small_text_single_chunk(self) -> None:
        self.assertEqual(fn.chunk_text("短文本\n\n第二段", _fits(100)), ["短文本\n\n第二段"])

    def test_breaks_at_paragraph_boundary_and_keeps_every_token(self) -> None:
        paras = [f"段落{i}：" + "字" * 40 for i in range(12)]
        text = "\n\n".join(paras)
        chunks = fn.chunk_text(text, _fits(200))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 200)
            self.assertTrue(chunk.startswith("段落"), chunk[:20])  # 断点落在段落边界
        self.assertEqual(_squash("".join(chunks)), _squash(text))

    def test_heading_not_orphaned_at_chunk_tail(self) -> None:
        text = "开头" + "甲" * 60 + "\n\n**小标题**\n\n" + "乙" * 400
        chunks = fn.chunk_text(text, _fits(100))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertFalse(chunk.rstrip().endswith("**小标题**"), chunk[-30:])
        holders = [c for c in chunks if "**小标题**" in c]
        self.assertEqual(len(holders), 1)
        self.assertTrue(holders[0].startswith("**小标题**"), holders[0][:40])
        self.assertEqual(_squash("".join(chunks)), _squash(text))

    def test_oversized_paragraph_split_by_line(self) -> None:
        lines = [f"行{i:02d}" + "数" * 30 for i in range(20)]
        chunks = fn.chunk_text("\n".join(lines), _fits(100))
        self.assertGreater(len(chunks), 1)
        self.assertEqual([c for c in chunks], ["\n".join(c.split("\n")) for c in chunks])
        self.assertEqual(_squash("".join(chunks)), _squash("".join(lines)))
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 100)

    def test_oversized_line_hard_split_never_breaks_multibyte_char(self) -> None:
        line = "漢字ETF📈" * 200
        chunks = fn.chunk_text(line, _fits(37))
        self.assertGreater(len(chunks), 10)
        self.assertEqual("".join(chunks), line)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 37)
            self.assertNotIn("\ufffd", chunk)

    def test_budget_too_small_raises(self) -> None:
        with self.assertRaises(ValueError):
            fn.chunk_text("中文", lambda _c: False)

    def test_webhook_chunks_respect_real_request_body_limit(self) -> None:
        settings = fn.FeishuSettings(webhook_url="https://example.invalid/hook", webhook_keyword="关键词",
                                     webhook_secret="s")
        text = "# 标题\n\n" + "\n\n".join(
            f"| a{i} | b{i} | {i} | {i} | {i} |\n|---|---|---|---|---|" for i in range(600)
        )
        sender = fn.make_sender(settings, "标题" * 20)
        chunks = fn.chunk_text(fn.format_feishu_markdown(text), sender.fits)
        self.assertGreater(len(chunks), 1)
        for index, chunk in enumerate(chunks):
            total = len(chunks)
            body = chunk + (fn.page_marker(index + 1, total) if total > 1 else "")
            self.assertLessEqual(sender.measure(f"{'标题' * 20}（{index + 1}/{total}）", body), 20000)


class TableChunkTests(unittest.TestCase):
    """v2 表格分片：表格是原子段落，超预算按数据行切且每片重发表头。"""

    @staticmethod
    def _table(rows: int) -> str:
        head = "| 代码 | 名称 |\n| --- | --- |"
        return head + "\n" + "\n".join(
            f"| {i:03d} | 名称{i:03d}" + "长" * 20 + " |" for i in range(rows)
        )

    def test_is_table_block(self) -> None:
        self.assertTrue(fn.is_table_block("| a |\n|---|\n| 1 |"))
        self.assertFalse(fn.is_table_block("| a |\n| 1 |"))  # 无分隔行
        self.assertFalse(fn.is_table_block("正文\n\n| a |\n|---|"))  # 首行非竖线
        self.assertFalse(fn.is_table_block("| a |"))  # 单行

    def test_split_table_rows_repeats_header_every_piece(self) -> None:
        block = self._table(40)
        pieces = fn._split_table_rows(block, _fits(600))
        self.assertGreater(len(pieces), 2)
        for piece in pieces:
            self.assertLessEqual(len(piece.encode("utf-8")), 600)
            self.assertTrue(fn.is_table_block(piece), piece[:30])
            self.assertTrue(piece.startswith("| 代码 | 名称 |"), piece[:30])
        rows = [line for piece in pieces for line in piece.split("\n")[2:]]
        self.assertEqual(_squash("".join(rows)), _squash("".join(block.split("\n")[2:])))

    def test_chunk_text_never_breaks_table_mid_row(self) -> None:
        text = "开头段\n\n" + self._table(30)
        chunks = fn.chunk_text(text, _fits(700))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks[1:]:
            self.assertTrue(chunk.startswith("| 代码 | 名称 |"), chunk[:30])
        # 断表重发表头是设计内：从尾部剥掉重复表头（保留首个）后应与原文逐字一致
        joined = _squash("".join(chunks))
        header_sq = _squash("| 代码 | 名称 |\n| --- | --- |")
        for _ in range(len(chunks) - 2):  # 首个表格片带原表头，其余每片多一份
            pos = joined.rfind(header_sq)
            self.assertGreaterEqual(pos, 0)
            joined = joined[:pos] + joined[pos + len(header_sq):]
        self.assertEqual(joined, _squash(text))

    def test_heading_before_table_moves_with_first_table_piece(self) -> None:
        text = "**小标题**\n\n" + self._table(30)
        chunks = fn.chunk_text(text, _fits(700))
        self.assertGreater(len(chunks), 1)
        self.assertTrue(chunks[0].startswith("**小标题**"))
        self.assertTrue(chunks[0].split("\n\n")[1].startswith("| 代码 | 名称 |"))
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 700)

    def test_header_only_oversized_table_falls_back_to_hard_split(self) -> None:
        huge = "| " + "超" * 300 + " | 乙 |\n| --- | --- |"
        chunks = fn.chunk_text(huge, _fits(200))
        self.assertGreater(len(chunks), 1)
        self.assertEqual(_squash("".join(chunks)), _squash(huge))
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 200)

    def test_header_only_table_with_heading_keeps_heading(self) -> None:
        # A-I1(b)：仅表头的超预算表 + 片首小标题——退行硬切后小标题不得被覆盖丢失
        text = "**小标题**\n\n| " + "超" * 300 + " | 乙 |\n| --- | --- |"
        chunks = fn.chunk_text(text, _fits(200))
        self.assertGreater(len(chunks), 1)
        self.assertTrue(chunks[0].startswith("**小标题**"), chunks[0][:40])
        self.assertEqual(_squash("".join(chunks)), _squash(text))

    def test_oversized_table_header_with_data_rows_no_valueerror(self) -> None:
        # A-I1(a)：宽表头 + 数据行、预算卡在表头内——不得抛「单片预算过小」ValueError 整单不发；
        # 退行硬切后字符守恒、每片 ≤ 预算
        block = "| " + "宽" * 150 + " | 乙 |\n| --- | --- |\n| 1 | 2 |\n| 3 | 4 |"
        chunks = fn.chunk_text(block, _fits(400))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 400)
        self.assertEqual(_squash("".join(chunks)), _squash(block))
        self.assertIsNone(fn._split_table_rows(block, _fits(400)))  # None 契约：表头+1 字符都装不下

    def test_table_single_oversized_row_hard_split_conserves(self) -> None:
        # A-I3 M13：表格中部单行超预算——该行必须被硬切，单片不得超预算、内容零丢失
        block = (
            "| 代码 | 名称 |\n| --- | --- |\n"
            "| 1 | 2 |\n"
            "| " + "长" * 150 + " | x |\n"
            "| 3 | 4 |"
        )
        chunks = fn.chunk_text(block, _fits(300))
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 300)
        header_sq = _squash("| 代码 | 名称 |\n| --- | --- |")
        joined = _squash("".join(chunks))
        for _ in range(len(chunks) - 1):  # 剥掉每片重复表头后再比对
            pos = joined.rfind(header_sq)
            self.assertGreaterEqual(pos, 0)
            joined = joined[:pos] + joined[pos + len(header_sq):]
        self.assertEqual(joined, _squash(block))


class ProbeBoundaryTests(unittest.TestCase):
    """A-I3：fits 探针的承重预留——标题后缀（99/99）与页码标记（99/99）必须计入探针。

    用真实 WebhookSender 的 fits（不联网）：构造恰好卡在「宽探针超限、真实发送形态
    不超」窗口里的文本，探针少算任一预留即假绿（分片数确定后实际发送超限）。
    """

    @staticmethod
    def _sender(max_bytes: int) -> fn.Sender:
        settings = fn.FeishuSettings(webhook_url="https://example.invalid/hook")
        return fn.make_sender(settings, "标题", max_bytes=max_bytes)

    def test_probe_reserves_title_suffix_and_page_marker(self) -> None:
        sender = self._sender(2000)
        real_overhead = sender.measure("标题（1/2）", fn.page_marker(1, 2))
        wide_overhead = sender.measure("标题（99/99）", fn.page_marker(99, 99))
        self.assertGreater(wide_overhead, real_overhead)
        # 取 n 使「真实形态差 1 字节内不超限、宽探针超限」：3n + real ≤ 1999 且 3n + wide > 2000
        n = (1999 - real_overhead) // 3
        chunk = "字" * n
        self.assertFalse(sender.fits(chunk))  # 宽探针判定超限 → 必须分片
        self.assertLessEqual(sender.measure("标题（1/2）", chunk + fn.page_marker(1, 2)), 2000)
        chunks = fn.chunk_text(chunk, sender.fits)
        self.assertGreater(len(chunks), 1)
        self.assertEqual("".join(chunks), chunk)  # 硬切字符守恒
        total = len(chunks)
        for index, piece in enumerate(chunks):
            body = piece + (fn.page_marker(index + 1, total) if total > 1 else "")
            self.assertLessEqual(sender.measure(f"标题（{index + 1}/{total}）", body), 2000)

    def test_table_probe_includes_leading_heading(self) -> None:
        sender = self._sender(1000)
        heading = "**" + "标" * 30 + "**"
        rows = "\n".join(f"| r{i:02d} | {'值' * 13} |" for i in range(30))
        text = heading + "\n\n| 代码 | 名称 |\n| --- | --- |\n" + rows
        chunks = fn.chunk_text(text, sender.fits)
        self.assertGreater(len(chunks), 2)
        self.assertTrue(chunks[0].startswith(heading))
        total = len(chunks)
        for index, piece in enumerate(chunks):  # 每片按真实发送形态计量不得超限（M15 杀手）
            body = piece + fn.page_marker(index + 1, total)
            self.assertLessEqual(sender.measure(f"标题（{index + 1}/{total}）", body), 1000)


class MaxTablesChunkTests(unittest.TestCase):
    """A-I4(a)：飞书 JSON 2.0 卡单卡最多 5 个表格组件——chunk_text 按 max_tables 断片。"""

    @staticmethod
    def _tables(count: int) -> str:
        return "\n\n".join(f"| 表{i} |\n| --- |\n| {i}-甲 | {i}-乙 |" for i in range(count))

    @staticmethod
    def _table_blocks(chunk: str) -> int:
        return sum(1 for part in fn._split_paragraphs(chunk) if fn.is_table_block(part))

    def test_six_tables_split_into_two_chunks(self) -> None:
        chunks = fn.chunk_text(self._tables(6), _fits(100000), max_tables=5)
        self.assertEqual(len(chunks), 2)
        for chunk in chunks:
            self.assertLessEqual(self._table_blocks(chunk), 5)
        self.assertEqual(_squash("".join(chunks)), _squash(self._tables(6)))

    def test_max_tables_none_keeps_single_chunk(self) -> None:
        self.assertEqual(len(fn.chunk_text(self._tables(6), _fits(100000))), 1)

    def test_table_limit_interacts_with_byte_budget(self) -> None:
        # 两个约束同时生效：第 6 张表自身超字节 → 先按表数断片，新片内再按数据行拆表
        big = "| 大表 |\n| --- |\n" + "\n".join(f"| {i} | {'值' * 50} |" for i in range(40))
        text = self._tables(5) + "\n\n" + big
        chunks = fn.chunk_text(text, _fits(600), max_tables=5)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertLessEqual(self._table_blocks(chunk), 5)
            self.assertLessEqual(len(chunk.encode("utf-8")), 600)
        joined = _squash("".join(chunks))
        for i in range(40):  # 大表每个数据行都完整出现在拼接里（重发表头不计）
            self.assertIn(_squash(f"| {i} |"), joined)

    def test_split_table_tail_counts_toward_next_chunk(self) -> None:
        # I-2：大表按行拆完后，片尾那张完整表计入下片表数——漏计会让下片塞进 6 张表撞单卡上限。
        # 片 3 = 大表尾片 + 4 张小表（恰好 5 表），第 5 张小表被顶到新片
        big = "| 大表 |\n| --- |\n" + "\n".join(f"| {i} | {'值' * 40} |" for i in range(6))
        small = ["| 表%d |\n| --- |\n| %d-甲 |" % (i, i) for i in range(6)]
        text = "\n\n".join([small[0], big] + small[1:])
        chunks = fn.chunk_text(text, _fits(600), max_tables=5)
        counts = [self._table_blocks(chunk) for chunk in chunks]
        self.assertEqual(counts, [1, 1, 5, 1])
        self.assertGreater(counts[2], counts[1])  # 尾片确实吸收了后续小表，而不是被字节预算顶走

    def test_table_count_resets_after_each_settlement(self) -> None:
        # 结除断片后表数清零：11 张表、字节都放得下 → 恰好 3 片（5/5/1）；不清零会过度分片
        chunks = fn.chunk_text(self._tables(11), _fits(100000), max_tables=5)
        self.assertEqual([self._table_blocks(chunk) for chunk in chunks], [5, 5, 1])

    def test_glued_heading_table_counts_after_v2_format(self) -> None:
        # I-1 端到端：小标题与表格同段（无空行）——v2 版式补段界后每张表都被计数，
        # 7 张表 → 2 片（5/2），而不是整段计 0 表拼成 1 片
        src = "\n\n".join(f"**小标题{i}**\n| 表{i} |\n| --- |\n| {i}-甲 |" for i in range(7))
        formatted = fn.format_feishu_markdown(src, table_style="markdown")
        chunks = fn.chunk_text(formatted, _fits(100000), max_tables=5)
        self.assertEqual([self._table_blocks(chunk) for chunk in chunks], [5, 2])


# ---------------------------------------------------------------------------
# 签名 / 关键词
# ---------------------------------------------------------------------------


class SignTests(unittest.TestCase):
    def test_golden_vector_from_openssl(self) -> None:
        self.assertEqual(
            fn.build_sign_fields(GOLDEN_SECRET, now=GOLDEN_TS),
            {"timestamp": str(GOLDEN_TS), "sign": GOLDEN_SIGN},
        )

    def test_timestamp_changes_with_clock(self) -> None:
        first = fn.build_sign_fields("s", now=1000)
        second = fn.build_sign_fields("s", now=1060)
        self.assertNotEqual(first["sign"], second["sign"])
        self.assertEqual(first["timestamp"], "1000")


# ---------------------------------------------------------------------------
# Webhook 链
# ---------------------------------------------------------------------------


class WebhookSendTests(_ServerCase):
    def _lark_md(self, request: dict[str, Any]) -> str:
        return _card_md(request["body"]["card"])

    def test_card_success_utf8_body_no_security_fields(self) -> None:
        settings = self.webhook()
        result = self.push(settings, "# 晨报\n\n- 中文内容📈", title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["via"], ["card"])
        self.assertEqual(result["title"], "晨报")
        (request,) = self.server.requests
        body = request["body"]
        self.assertEqual(body["msg_type"], "interactive")
        self.assertEqual(body["card"]["header"]["title"]["content"], "晨报")
        self.assertEqual(self._lark_md(request), "**晨报**\n\n• 中文内容📈")
        self.assertNotIn("sign", body)
        self.assertNotIn("timestamp", body)
        # ensure_ascii=False：中文按 UTF-8 原样上线，字节数与本地计量一致
        self.assertIn("中文内容📈".encode("utf-8"), request["raw"])
        self.assertEqual(len(request["raw"]), result["bytes"][0])
        self.assertTrue((request["ctype"] or "").startswith("application/json"))

    def test_signature_fields_valid(self) -> None:
        self.push(self.webhook(webhook_secret=GOLDEN_SECRET), "正文")
        body = self.server.requests[0]["body"]
        expected = base64.b64encode(hmac.new(
            f"{body['timestamp']}\n{GOLDEN_SECRET}".encode(), digestmod=hashlib.sha256,
        ).digest()).decode()
        self.assertEqual(body["sign"], expected)
        self.assertEqual(len(body["timestamp"]), 10)

    def test_keyword_prefixed_on_card_and_fallback_text(self) -> None:
        self.server.responses = [{"json": {"code": 19024, "msg": "Key Words Not Found"}}]
        result = self.push(self.webhook(webhook_keyword="股票"), "正文")
        self.assertTrue(result["ok"])
        self.assertTrue(result["via"][0].startswith("text-fallback"))
        self.assertEqual(self._lark_md(self.server.requests[0]), "股票\n正文")
        fallback = self.server.requests[1]["body"]
        self.assertEqual(fallback["msg_type"], "text")
        self.assertEqual(fallback["content"]["text"], "股票\n正文")

    def test_both_card_and_text_fail_reports_first_error_code(self) -> None:
        self.server.responses = [
            {"json": {"code": 19021, "msg": "sign match fail"}},
            {"json": {"code": 19021, "msg": "sign match fail"}},
        ]
        result = self.push(self.webhook(), "正文")
        self.assertFalse(result["ok"])
        self.assertIn("code=19021", result["detail"])
        self.assertIn("FEISHU_WEBHOOK_SECRET", result["detail"])
        self.assertEqual(len(self.server.requests), 2)

    def test_http_500_and_non_json(self) -> None:
        for script in ({"status": 500, "json": {}}, {"status": 200, "raw": "<html>oops</html>"}):
            with self.subTest(script=script):
                self.server.requests.clear()
                self.server.responses = [script, script]
                result = self.push(self.webhook(), "正文")
                self.assertFalse(result["ok"])
                self.assertEqual(len(self.server.requests), 2)

    def test_rate_limit_retried_once_then_success(self) -> None:
        self.server.responses = [{"json": {"code": 11232, "msg": "too many request"}},
                                 {"json": {"code": 0, "msg": "success"}}]
        result = self.push(self.webhook(), "正文")
        self.assertTrue(result["ok"])
        # 必须是卡片重试后成功：若限流不重试，卡片失败→文本兜底会吃到同一个成功响应而假绿
        self.assertEqual(result["via"], ["card"])
        self.assertEqual(len(self.server.requests), 2)

    def test_rate_limit_twice_falls_back_to_text(self) -> None:
        self.server.responses = [{"json": {"code": 11232}}, {"json": {"code": 11232}}]
        result = self.push(self.webhook(), "正文")
        self.assertTrue(result["ok"])
        self.assertEqual([r["body"]["msg_type"] for r in self.server.requests],
                         ["interactive", "interactive", "text"])

    def test_connection_refused_is_failure_not_exception(self) -> None:
        dead = _MockFeishu()
        url = f"{dead.base}/hook"
        dead.close()
        result = self.push(fn.FeishuSettings(webhook_url=url), "正文")
        self.assertFalse(result["ok"])
        self.assertIn("网络异常", result["detail"])

    def test_multi_chunk_titles_markers_and_pause(self) -> None:
        pauses: list[float] = []
        text = "\n\n".join(f"段{i}" + "字" * 60 for i in range(30))
        result = self.push(self.webhook(), text, max_bytes=2000, sleep=pauses.append)
        self.assertGreater(result["chunks"], 1)
        self.assertEqual(result["sent"], result["chunks"])
        self.assertEqual(pauses, [fn.CHUNK_PAUSE_SECONDS] * (result["chunks"] - 1))
        total = result["chunks"]
        for index, request in enumerate(self.server.requests):
            title = request["body"]["card"]["header"]["title"]["content"]
            self.assertEqual(title, f"T（{index + 1}/{total}）")
            self.assertIn(f"📄 {index + 1}/{total}", self._lark_md(request))
        self.assertLessEqual(max(result["bytes"]), 2000)

    def test_plain_http_non_loopback_rejected(self) -> None:
        with self.assertRaises(ValueError):
            fn.make_sender(fn.FeishuSettings(webhook_url="http://example.com/hook"), "T")
        self.assertIsNone(fn.validate_webhook_url("https://open.feishu.cn/open-apis/bot/v2/hook/x"))
        self.assertIsNone(fn.validate_webhook_url("http://[::1]:8080/hook"))
        self.assertIsNotNone(fn.validate_webhook_url("open.feishu.cn/x"))

    def test_v2_card_payload_structure_and_table_passthrough(self) -> None:
        text = "# 晨报\n\n| 甲 | 乙 |\n|---|---|\n| 1 | 2 |"
        result = self.push(self.webhook(), text, title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["card_version"], 2)
        (request,) = self.server.requests
        card = request["body"]["card"]
        self.assertEqual(card["schema"], "2.0")
        self.assertEqual(card["header"]["title"]["content"], "晨报")
        self.assertEqual(card["body"]["elements"][0]["tag"], "markdown")
        self.assertNotIn("elements", card)
        content = self._lark_md(request)
        self.assertIn("| 甲 | 乙 |", content)
        self.assertIn("| 1 | 2 |", content)

    def test_card_version_1_rolls_back_layout(self) -> None:
        text = "# 晨报\n\n| 甲 | 乙 |\n|---|---|\n| 1 | 2 |"
        result = self.push(self.webhook(card_version=1), text, title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["card_version"], 1)
        card = self.server.requests[0]["body"]["card"]
        self.assertNotIn("schema", card)
        self.assertEqual(self._lark_md(self.server.requests[0]), "**晨报**\n\n• 甲：1 | 乙：2")

    def test_v2_push_splits_at_max_tables_per_card(self) -> None:
        # A-I4(a)：v2 卡六张小表（远小于字节预算）→ 按单卡 5 表上限断成两片
        text = "# 晨报\n\n" + "\n\n".join(f"| 表{i} |\n| --- |\n| {i} |" for i in range(6))
        result = self.push(self.webhook(), text, title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["chunks"], 2)
        for request in self.server.requests:
            content = self._lark_md(request)
            self.assertLessEqual(content.count("\n| --- |"), 5)

    def test_v1_push_not_limited_by_table_count(self) -> None:
        text = "# 晨报\n\n" + "\n\n".join(f"| 表{i} |\n| --- |\n| {i} |" for i in range(6))
        result = self.push(self.webhook(card_version=1), text, title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["chunks"], 1)


# ---------------------------------------------------------------------------
# App Bot 链
# ---------------------------------------------------------------------------


class AppBotSendTests(_ServerCase):
    def setUp(self) -> None:
        super().setUp()
        patcher = patch.object(fn, "BASE_URLS", {"feishu": self.server.base, "lark": self.server.base})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_token_then_message_with_bearer_and_uuid(self) -> None:
        settings = self.appbot()
        result = self.push(settings, "# 晨报\n\n正文", title="晨报")
        self.assertTrue(result["ok"])
        self.assertEqual(result["mode"], "app_bot")
        token_req, msg_req = self.server.requests
        self.assertEqual(token_req["body"], {"app_id": "cli_ok", "app_secret": "sec_ok"})
        self.assertEqual(
            msg_req["path"], "/open-apis/im/v1/messages?receive_id_type=open_id")
        self.assertEqual(msg_req["auth"], "Bearer t-test-token")
        self.assertEqual(msg_req["body"]["receive_id"], "ou_me")
        self.assertEqual(msg_req["body"]["msg_type"], "interactive")
        self.assertEqual(len(msg_req["body"]["uuid"]), 32)
        card = json.loads(msg_req["body"]["content"])
        self.assertEqual(card["header"]["title"]["content"], "晨报")

    def test_card_failure_falls_back_to_text_with_same_uuid(self) -> None:
        # 卡片先重试满 APP_SEND_RETRIES 次，再降级文本
        self.server.responses = (
            [{"json": {"code": 230001, "msg": "card invalid"}}] * fn.APP_SEND_RETRIES
            + [{"json": {"code": 0, "msg": "success"}}]
        )
        result = self.push(self.appbot(), "正文")
        self.assertTrue(result["ok"])
        self.assertTrue(result["via"][0].startswith("text-fallback"))
        card_req = self.server.requests[1]
        text_req = self.server.requests[1 + fn.APP_SEND_RETRIES]
        self.assertEqual(len(self.server.requests), 2 + fn.APP_SEND_RETRIES)
        self.assertEqual(card_req["body"]["uuid"], text_req["body"]["uuid"])
        self.assertEqual(text_req["body"]["msg_type"], "text")
        self.assertEqual(json.loads(text_req["body"]["content"]), {"text": "正文"})

    def test_retries_three_times_each_then_fails(self) -> None:
        self.server.responses = [{"json": {"code": 99991, "msg": "err"}}] * 6
        result = self.push(self.appbot(), "正文")
        self.assertFalse(result["ok"])
        self.assertIn("code=99991", result["detail"])
        self.assertEqual(len(self.server.requests), 1 + fn.APP_SEND_RETRIES * 2)

    def test_token_failure_no_message_attempt(self) -> None:
        self.server.token_fail = True
        result = self.push(self.appbot(), "正文")
        self.assertFalse(result["ok"])
        self.assertIn("tenant_access_token", result["detail"])
        self.assertEqual(len(self.server.requests), 1)

    def test_keyword_prefix_applied(self) -> None:
        self.push(self.appbot(webhook_keyword="股票"), "正文")
        card = json.loads(self.server.requests[1]["body"]["content"])
        self.assertEqual(_card_md(card), "股票\n正文")

    def test_v2_card_content_structure(self) -> None:
        self.push(self.appbot(), "# 晨报\n\n正文", title="晨报")
        card = json.loads(self.server.requests[1]["body"]["content"])
        self.assertEqual(card["schema"], "2.0")
        self.assertEqual(_card_md(card), "**晨报**\n\n正文")

    def test_token_fetched_once_across_multi_chunk_send(self) -> None:
        # A-I3 M22：tenant_access_token 必须缓存——多片发送只请求一次
        text = "\n\n".join(f"段{i}" + "字" * 60 for i in range(30))
        result = self.push(self.appbot(), text, max_bytes=2000)
        self.assertTrue(result["ok"])
        self.assertGreater(result["chunks"], 1)
        token_calls = [r for r in self.server.requests
                       if r["path"].startswith("/open-apis/auth/v3/tenant_access_token")]
        self.assertEqual(len(token_calls), 1)


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------


@contextlib.contextmanager
def _clean_env():
    with patch.dict(os.environ, {}, clear=True):
        yield


class SettingsTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name)
        ctx = _clean_env()
        ctx.__enter__()
        self.addCleanup(ctx.__exit__, None, None, None)

    def _write(self, name: str, body: str) -> None:
        (self.config / name).write_text(body, encoding="utf-8")

    def test_unconfigured(self) -> None:
        settings = fn.load_settings(self.config)
        self.assertEqual(settings.mode, "")
        self.assertFalse(settings.app_bot_partial)
        self.assertEqual(settings.max_bytes, fn.DEFAULT_MAX_BYTES)

    def test_file_priority_env_wins_placeholders_ignored(self) -> None:
        self._write("daily-watchlist.env", "FEISHU_WEBHOOK_URL=https://a.invalid/hook\nTUSHARE_TOKEN=t\n")
        self._write("feishu.env", "FEISHU_WEBHOOK_URL=https://b.invalid/hook\nFMP_API_KEY=your_fmp_api_key\n")
        self.assertEqual(fn.load_settings(self.config).webhook_url, "https://b.invalid/hook")
        with _clean_env():  # 清场后 feishu.env 不含该键 → 轮到 daily-watchlist.env 补位
            self._write("feishu.env", "FMP_API_KEY=your_fmp_api_key\n")
            self.assertEqual(fn.load_settings(self.config).webhook_url, "https://a.invalid/hook")
        with patch.dict(os.environ, {"FEISHU_WEBHOOK_URL": "https://c.invalid/hook"}, clear=True):
            self.assertEqual(fn.load_settings(self.config).webhook_url, "https://c.invalid/hook")

    def test_legacy_aliases_and_priority_over_webhook(self) -> None:
        self._write("feishu.env", "\n".join([
            "FEISHU_WEBHOOK_URL=https://a.invalid/hook",
            "FEISHU_SECRET=old-secret",
            "FEISHU_KEYWORDS='股票'",
            "FEISHU_APP_ID=cli_x",
            "FEISHU_APP_SECRET=s",
            'FEISHU_CHAT_ID="oc_1"',
            "FEISHU_MAX_BYTES=5000",
        ]))
        settings = fn.load_settings(self.config)
        self.assertEqual(settings.mode, "webhook")
        self.assertEqual(settings.webhook_secret, "old-secret")
        self.assertEqual(settings.webhook_keyword, "股票")
        self.assertEqual(settings.max_bytes, 5000)
        self.assertEqual(fn.load_settings(self.config).sources, ("config/feishu.env",))

    def test_app_bot_mode_and_partial_triad(self) -> None:
        self._write("feishu.env", "FEISHU_APP_ID=cli_x\nFEISHU_APP_SECRET=s\nFEISHU_CHAT_ID=oc_1\n"
                                  "FEISHU_RECEIVE_ID_TYPE=OPEN_ID\n")
        settings = fn.load_settings(self.config)
        self.assertEqual(settings.mode, "app_bot")
        self.assertEqual(settings.receive_id_type, "open_id")
        self._write("feishu.env", "FEISHU_APP_ID=cli_x\nFEISHU_APP_SECRET=s\n")
        with _clean_env():  # 文件值会进 os.environ，二次加载前清场
            partial = fn.load_settings(self.config)
        self.assertEqual(partial.mode, "")
        self.assertTrue(partial.app_bot_partial)

    def test_invalid_values_fall_back(self) -> None:
        os.environ.update({"FEISHU_APP_ID": "a", "FEISHU_APP_SECRET": "b", "FEISHU_CHAT_ID": "c",
                           "FEISHU_RECEIVE_ID_TYPE": "bogus", "FEISHU_DOMAIN": "mars",
                           "FEISHU_MAX_BYTES": "abc"})
        settings = fn.load_settings(self.config)
        self.assertEqual(settings.receive_id_type, "chat_id")
        self.assertEqual(settings.domain, "feishu")
        self.assertEqual(settings.max_bytes, fn.DEFAULT_MAX_BYTES)

    def test_simple_parser_without_dotenv(self) -> None:
        self._write("feishu.env", "# 注释\nFEISHU_WEBHOOK_URL = 'https://q.invalid/hook' \nBAD LINE\n")
        with patch.dict("sys.modules", {"dotenv": None}):
            settings = fn.load_settings(self.config)
        self.assertEqual(settings.webhook_url, "https://q.invalid/hook")

    def test_card_version_parsing_and_fallback(self) -> None:
        self.assertEqual(fn.FeishuSettings().card_version, fn.DEFAULT_CARD_VERSION)
        with patch.dict(os.environ, {"FEISHU_CARD_VERSION": "1"}, clear=True):
            self.assertEqual(fn.load_settings(self.config).card_version, 1)
        with patch.dict(os.environ, {"FEISHU_CARD_VERSION": "abc"}, clear=True):
            self.assertEqual(fn.load_settings(self.config).card_version, fn.DEFAULT_CARD_VERSION)
        with patch.dict(os.environ, {"FEISHU_CARD_VERSION": "3"}, clear=True):
            self.assertEqual(fn.load_settings(self.config).card_version, fn.DEFAULT_CARD_VERSION)


# ---------------------------------------------------------------------------
# 发送账本
# ---------------------------------------------------------------------------


class LedgerTests(_ServerCase):
    LONG = "\n\n".join(f"段{i}" + "字" * 60 for i in range(30))

    def test_same_content_skipped_without_network(self) -> None:
        settings = self.webhook()
        first = self.push(settings, "# 晨报\n\n正文")
        second = self.push(settings, "# 晨报\n\n正文")
        self.assertTrue(first["ok"])
        self.assertTrue(second["skipped"])
        self.assertEqual(second["reason"], "already_sent")
        self.assertEqual(len(self.server.requests), 1)

    def test_force_resends_and_changed_content_is_new(self) -> None:
        settings = self.webhook()
        self.push(settings, "# 晨报\n\n正文")
        self.push(settings, "# 晨报\n\n正文", force=True)
        self.assertEqual(len(self.server.requests), 2)
        third = self.push(settings, "# 晨报\n\n正文已修订")
        self.assertFalse(third["skipped"])
        self.assertEqual(len(self.server.requests), 3)

    def test_partial_failure_then_resume_from_breakpoint(self) -> None:
        self.server.responses = [{"json": {"code": 0}}] + [{"json": {"code": 99999, "msg": "boom"}}] * 2
        first = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertFalse(first["ok"])
        self.assertGreater(first["chunks"], 2)
        self.assertEqual(first["sent"], 1)
        self.assertEqual(len(self.server.requests), 3)  # 片1 卡片 + 片2 卡片失败 + 片2 文本失败
        entries = [json.loads(line) for line in (self.tmp / "ledger.jsonl").read_text().splitlines()]
        self.assertEqual([(e["status"], e["done"]) for e in entries], [("partial", 1), ("partial", 1)])
        self.assertEqual(entries[-1]["report"], "")

        # 重跑：只补发片 2..N，不重发片 1
        second = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertTrue(second["ok"])
        self.assertEqual(second["resumed_from"], 1)
        self.assertEqual(second["sent"], second["chunks"] - 1)
        titles = [r["body"]["card"]["header"]["title"]["content"] for r in self.server.requests[3:]]
        self.assertEqual(titles, [f"T（{i}/{second['chunks']}）" for i in range(2, second["chunks"] + 1)])
        last = json.loads((self.tmp / "ledger.jsonl").read_text().splitlines()[-1])
        self.assertEqual((last["status"], last["done"]), ("ok", second["chunks"]))

    def test_no_ledger_means_no_dedupe(self) -> None:
        settings = self.webhook()
        self.push(settings, "正文", ledger=None)
        self.push(settings, "正文", ledger=None)
        self.assertEqual(len(self.server.requests), 2)

    def test_ledger_records_via_per_chunk(self) -> None:
        # A-I4(c)：账本行带 via 字段——`ok` 只证送达，卡片/文本兜底看这里
        self.push(self.webhook(), "# 晨报\n\n正文")
        entry = json.loads((self.tmp / "ledger.jsonl").read_text().splitlines()[-1])
        self.assertEqual(entry["via"], ["card"])
        self.server.responses = [{"json": {"code": 19024, "msg": "Key Words Not Found"}}]
        second = self.push(self.webhook(), "# 晨报\n\n第二单", force=True)
        self.assertTrue(second["ok"])
        last = json.loads((self.tmp / "ledger.jsonl").read_text().splitlines()[-1])
        self.assertTrue(last["via"][0].startswith("text-fallback"), last["via"])

    def test_resume_tolerates_bad_done_values(self) -> None:
        # A-M14：断点续推遇 done 负数 / 非整数 → 钳位按 0 重推，不越界不炸
        self.server.responses = [{"json": {"code": 0}}] + [{"json": {"code": 99999}}] * 2
        first = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertFalse(first["ok"])
        ledger = self.tmp / "ledger.jsonl"
        for bad in (-1, "bad"):
            entries = [json.loads(line) for line in ledger.read_text().splitlines()]
            entries[-1]["done"] = bad
            ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
                              encoding="utf-8")
            with self.subTest(bad=bad):
                second = self.push(self.webhook(), self.LONG, max_bytes=2000)
                self.assertTrue(second["ok"])
                self.assertEqual(second["resumed_from"], 0)

    def test_already_sent_tolerates_bad_done(self) -> None:
        self.push(self.webhook(), "# 晨报\n\n正文")
        ledger = self.tmp / "ledger.jsonl"
        entries = [json.loads(line) for line in ledger.read_text().splitlines()]
        entries[-1]["done"] = "bad"
        ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
                          encoding="utf-8")
        second = self.push(self.webhook(), "# 晨报\n\n正文")
        self.assertTrue(second["skipped"])

    def test_ledger_write_failure_is_logged_not_raised(self) -> None:
        # A-M14：账本写失败（路径是目录）不炸——发送照常完成，stderr 有警告可见
        blocked = self.tmp / "dir-as-ledger"
        blocked.mkdir()
        logs: list[str] = []
        with patch.object(fn, "log", logs.append):
            result = self.push(self.webhook(), "# 晨报\n\n正文", ledger=blocked)
        self.assertTrue(result["ok"])
        self.assertEqual(len(self.server.requests), 1)
        self.assertTrue(any("账本写入失败" in message for message in logs), logs)

    def test_fingerprint_changes_with_card_config(self) -> None:
        # A-M4：卡片版式 / 域 / 签名密钥变化 → 新单，避免半途改配置后续推错位
        base = fn.FeishuSettings(webhook_url="https://a.invalid/hook", webhook_secret="s1")
        variants = (
            fn.FeishuSettings(webhook_url="https://a.invalid/hook", webhook_secret="s1", card_version=1),
            fn.FeishuSettings(webhook_url="https://a.invalid/hook", webhook_secret="s1", domain="lark"),
            fn.FeishuSettings(webhook_url="https://a.invalid/hook", webhook_secret="s2"),
        )
        baseline = fn.sender_fingerprint(fn.make_sender(base, "T"), "body")
        for variant in variants:
            other = fn.sender_fingerprint(fn.make_sender(variant, "T"), "body")
            self.assertNotEqual(baseline, other, msg=str(variant))

    def test_already_sent_negative_done_clamps_to_zero(self) -> None:
        self.push(self.webhook(), "# 晨报\n\n正文")
        ledger = self.tmp / "ledger.jsonl"
        entries = [json.loads(line) for line in ledger.read_text().splitlines()]
        entries[-1]["done"] = -3
        ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
                          encoding="utf-8")
        second = self.push(self.webhook(), "# 晨报\n\n正文")
        self.assertTrue(second["skipped"])
        self.assertEqual(second["sent"], 0)

    def test_resumed_ok_row_via_covers_all_chunks(self) -> None:
        # 片 1 卡片被拒降级文本、片 2 两种版式都失败 → 续推完成后 ok 行的 via 覆盖全部片，
        # 并保留片 1 的降级记录（只读 ok 行判降级不再漏）
        self.server.responses = [
            {"json": {"code": 19024, "msg": "Key Words Not Found"}},  # 片 1 卡片被拒
            {"json": {"code": 0}},                                    # 片 1 文本兜底成功
            {"json": {"code": 99999}}, {"json": {"code": 99999}},    # 片 2 卡片、文本都失败
        ]
        first = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertFalse(first["ok"])
        self.assertEqual(first["sent"], 1)
        second = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertTrue(second["ok"])
        self.assertEqual(second["resumed_from"], 1)
        last = json.loads((self.tmp / "ledger.jsonl").read_text().splitlines()[-1])
        self.assertEqual((last["status"], last["done"]), ("ok", second["chunks"]))
        self.assertEqual(len(last["via"]), second["chunks"])
        self.assertTrue(last["via"][0].startswith("text-fallback"), last["via"][0])
        self.assertEqual(last["via"][1:], ["card"] * (second["chunks"] - 1))

    def test_resume_marks_unknown_for_legacy_rows_without_via(self) -> None:
        # 修复前的账本行没有 via：续推后 ok 行对早前片记 "unknown"，长度仍与片数对齐
        self.server.responses = [{"json": {"code": 0}}] + [{"json": {"code": 99999}}] * 2
        first = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertFalse(first["ok"])
        ledger = self.tmp / "ledger.jsonl"
        entries = [json.loads(line) for line in ledger.read_text().splitlines()]
        for entry in entries:
            entry.pop("via", None)
        ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
                          encoding="utf-8")
        second = self.push(self.webhook(), self.LONG, max_bytes=2000)
        self.assertTrue(second["ok"])
        last = json.loads(ledger.read_text().splitlines()[-1])
        self.assertEqual(last["via"][0], "unknown")
        self.assertEqual(len(last["via"]), second["chunks"])

    def test_partial_row_at_total_converges_to_ok_without_resending(self) -> None:
        # 手编/遗留账本：partial 行 done==total（没有剩余片可发）→ 不重发，账本补一行 ok 收敛
        self.push(self.webhook(), "# 晨报\n\n正文")
        ledger = self.tmp / "ledger.jsonl"
        entries = [json.loads(line) for line in ledger.read_text().splitlines()]
        entries[-1]["status"] = "partial"
        ledger.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
                          encoding="utf-8")
        second = self.push(self.webhook(), "# 晨报\n\n正文")
        self.assertTrue(second["ok"])
        self.assertEqual(second["sent"], 0)
        self.assertEqual(len(self.server.requests), 1)
        last = json.loads(ledger.read_text().splitlines()[-1])
        self.assertEqual((last["status"], last["done"], last["total"]), ("ok", 1, 1))


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


class CliTests(_ServerCase):
    def _run(self, argv: list[str], settings: fn.FeishuSettings) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with patch.object(fn, "load_settings", lambda: settings), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = fn.main(argv)
        return code, out.getvalue(), err.getvalue()

    def _report(self, body: str = "# 晨报\n\n正文") -> Path:
        path = self.tmp / "2026-12-03-premarket.md"
        path.write_text(body, encoding="utf-8")
        return path

    def test_check_unconfigured_exit_1_no_network(self) -> None:
        code, out, _ = self._run(["--check"], fn.FeishuSettings())
        self.assertEqual(code, 1)
        self.assertIn("[FAIL] 未配置", out)
        self.assertEqual(self.server.requests, [])

    def test_check_webhook_reports_security_fields(self) -> None:
        code, out, _ = self._run(["--check"], self.webhook(webhook_keyword="股票"))
        self.assertEqual(code, 0)
        self.assertIn("Webhook", out)
        self.assertIn("关键词：股票", out)
        self.assertIn("签名校验：未配置", out)
        self.assertIn("卡片版式：v2", out)
        self.assertEqual(self.server.requests, [])

    def test_missing_file_exit_2(self) -> None:
        code, _, err = self._run(["--file", str(self.tmp / "nope.md")], self.webhook())
        self.assertEqual(code, 2)
        self.assertIn("文件不存在", err)
        self.assertEqual(self.server.requests, [])

    def test_unconfigured_push_skips_exit_0(self) -> None:
        code, out, err = self._run(["--file", str(self._report()), "--ledger", str(self.tmp / "l.jsonl")],
                                   fn.FeishuSettings())
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual(payload["reason"], "not_configured")
        self.assertIsNone(payload["via"])  # A-M11：契约键补齐
        self.assertEqual(payload["detail"], "")
        self.assertIn("跳过", err)
        self.assertEqual(self.server.requests, [])

    def test_partial_app_bot_is_failure_exit_1(self) -> None:
        settings = fn.FeishuSettings(app_id="cli_x", app_secret="s")
        code, out, err = self._run(["--file", str(self._report()), "--ledger", str(self.tmp / "l.jsonl")], settings)
        self.assertEqual(code, 1)
        payload = json.loads(out)
        self.assertEqual(payload["reason"], "app_bot_partial")
        self.assertIsNone(payload["via"])  # A-M11：契约键补齐
        self.assertIn("FEISHU_CHAT_ID", err)

    def test_dry_run_no_network(self) -> None:
        argv = ["--file", str(self._report()), "--dry-run", "--ledger", str(self.tmp / "l.jsonl")]
        code, out, _ = self._run(argv, self.webhook())
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertTrue(payload["skipped"])
        self.assertEqual(payload["reason"], "dry_run")
        self.assertEqual(payload["chunks"], 1)
        self.assertEqual(self.server.requests, [])

    def test_push_success_json_and_title_override(self) -> None:
        argv = ["--file", str(self._report()), "--title", "自定义标题", "--ledger", str(self.tmp / "l.jsonl")]
        code, out, err = self._run(argv, self.webhook())
        self.assertEqual(code, 0)
        payload = json.loads(out)
        self.assertEqual((payload["ok"], payload["sent"], payload["title"]), (True, 1, "自定义标题"))
        self.assertIn("已推送 1/1", err)
        self.assertEqual(self.server.requests[0]["body"]["card"]["header"]["title"]["content"], "自定义标题")
        entry = json.loads((self.tmp / "l.jsonl").read_text())
        self.assertTrue(entry["report"].endswith("2026-12-03-premarket.md"))

    def test_push_failure_exit_1(self) -> None:
        self.server.responses = [{"json": {"code": 19024, "msg": "Key Words Not Found"}}] * 2
        argv = ["--file", str(self._report()), "--ledger", str(self.tmp / "l.jsonl")]
        code, out, err = self._run(argv, self.webhook())
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["ok"])
        self.assertIn("FEISHU_WEBHOOK_KEYWORD", err)

    def test_cli_card_version_override(self) -> None:
        body = "# 晨报\n\n| 甲 | 乙 |\n|---|---|\n| 1 | 2 |"
        base = ["--file", str(self._report(body))]
        code, out, _ = self._run(
            base + ["--ledger", str(self.tmp / "l1.jsonl"), "--card-version", "1"], self.webhook(),
        )
        self.assertEqual(code, 0)
        self.assertNotIn("schema", self.server.requests[0]["body"]["card"])
        code, out, _ = self._run(
            base + ["--ledger", str(self.tmp / "l2.jsonl"), "--card-version", "2"], self.webhook(),
        )
        self.assertEqual(code, 0)
        self.assertEqual(self.server.requests[1]["body"]["card"]["schema"], "2.0")

    def test_check_flags_max_bytes_below_floor(self) -> None:
        # A-M6：--check 校验预算下限——不再打印 OK 却在推送时才被拒绝
        code, out, _ = self._run(["--check"], self.webhook(max_bytes=500))
        self.assertEqual(code, 1)
        self.assertIn("低于下限", out)

    def test_push_value_error_emits_contract_json_exit_2(self) -> None:
        # A-M11：ValueError 路径也输出一行契约 JSON（ok/skipped/sent/chunks/via/detail）
        path = self.tmp / "empty.md"
        path.write_text("---\ntitle: x\n---\n", encoding="utf-8")
        code, out, err = self._run(
            ["--file", str(path), "--ledger", str(self.tmp / "l.jsonl")], self.webhook(),
        )
        self.assertEqual(code, 2)
        self.assertIn("内容为空", err)
        payload = json.loads(out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["reason"], "error")
        self.assertIsNone(payload["via"])
        self.assertIn("内容为空", payload["detail"])

    def test_push_brief_highlights_text_fallback(self) -> None:
        # A-I4(c)：降级文本在简报里高亮，不再只躺在 stdout JSON 的 via 里
        self.server.responses = [{"json": {"code": 19024, "msg": "Key Words Not Found"}}]
        code, out, err = self._run(
            ["--file", str(self._report()), "--ledger", str(self.tmp / "l.jsonl")],
            self.webhook(webhook_keyword="股票"),
        )
        self.assertEqual(code, 0)
        self.assertIn("降级文本", err)
        self.assertIn("text-fallback", err)

    def test_check_honors_max_bytes_override(self) -> None:
        # --check 也吃 --max-bytes：诊断与实发同一口径，不再出现「--check 绿、推送时才被拒」
        code, out, _ = self._run(["--check", "--max-bytes", "500"], self.webhook())
        self.assertEqual(code, 1)
        self.assertIn("500 字节低于下限", out)
        code, out, _ = self._run(["--check", "--max-bytes", "40000"], self.webhook(max_bytes=500))
        self.assertEqual(code, 0)
        self.assertIn("40000 字节", out)


if __name__ == "__main__":
    unittest.main()
