from __future__ import annotations

import importlib.util
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from _test_paths import REPO_ROOT


SPEC = importlib.util.spec_from_file_location(
    "research_preflight", REPO_ROOT / "system/scripts/research_preflight.py"
)
assert SPEC and SPEC.loader
PREFLIGHT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREFLIGHT)
DOCTOR_SPEC = importlib.util.spec_from_file_location(
    "preflight_doctor", REPO_ROOT / "system/scripts/workspace_doctor.py"
)
assert DOCTOR_SPEC and DOCTOR_SPEC.loader
DOCTOR = importlib.util.module_from_spec(DOCTOR_SPEC)
DOCTOR_SPEC.loader.exec_module(DOCTOR)


def write_page(path: Path, frontmatter: str, body: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"---\n{frontmatter.strip()}\n---\n\n{body.strip()}\n", encoding="utf-8"
    )


class ResearchPreflightTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "workspace-root"
        (self.root / "workspace").mkdir(parents=True)
        (self.root / "workspace/workspace-config.md").write_text(
            "- wiki_root: `./wiki`\n", encoding="utf-8"
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_preflight_combines_rules_and_regular_wiki_scan(self) -> None:
        write_page(
            self.root / "wiki/rules/power-bottleneck.md",
            """
id: RULE-20260721-01
type: rule
title: 先验证瓶颈再映射龙头
status: active
summary: 架构升级先验证关键器件供给约束
scope: 功率半导体
review_due: 2099-01-01
recall_signals: [800V, 功率器件瓶颈]
decision_scenarios: [公司研究]
invalidation_signals: [供给快速宽松]
""",
            "# 先验证瓶颈再映射龙头\n\n规则正文。",
        )
        write_page(
            self.root / "wiki/entities/ifx.md",
            """
title: 英飞凌
type: entity
status: current
ticker: [IFX.DE]
concepts: [功率半导体, 碳化硅]
tags: [800V]
""",
            "# 英飞凌\n\n功率半导体与碳化硅供应商。",
        )
        write_page(
            self.root / "wiki/concepts/800v.md",
            """
title: 800V 电源架构
type: concept
status: stable
concepts: [高压电源, 碳化硅]
""",
            "# 800V 电源架构\n\nAI 服务器电源架构升级。",
        )
        write_page(
            self.root / "wiki/sources/unrelated.md",
            """
title: 医药行业周报
type: source-summary
status: processed
source_url: https://example.com/health
""",
            "# 医药行业周报\n\n医保政策与创新药进展。",
        )

        result = PREFLIGHT.build_preflight(
            self.root,
            context="英飞凌 IFX.DE 800V 功率半导体 碳化硅 公司研究",
            research_id="R20260721-01",
            tickers=["IFX.DE"],
        )

        self.assertEqual([item["id"] for item in result["knowledge"]], ["RULE-20260721-01"])
        paths = {item["path"] for item in result["wiki_matches"]}
        self.assertIn("wiki/entities/ifx.md", paths)
        self.assertIn("wiki/concepts/800v.md", paths)
        self.assertNotIn("wiki/sources/unrelated.md", paths)
        self.assertEqual(result["scanned"]["sources"], 1)

    def test_external_wiki_root_is_resolved_from_workspace_config(self) -> None:
        external = self.root.parent / "personal-wiki"
        write_page(
            external / "entities/ifx.md",
            "title: 英飞凌\nticker: [IFX.DE]\nstatus: current",
            "# 英飞凌\n\n外部 Wiki 页面。",
        )
        (self.root / "workspace/workspace-config.md").write_text(
            "- wiki_root: `../personal-wiki`\n", encoding="utf-8"
        )

        resolved = PREFLIGHT.resolve_wiki_root(self.root)
        result = PREFLIGHT.build_preflight(
            self.root,
            context="英飞凌 IFX.DE",
            research_id="R-EXT",
        )

        self.assertEqual(resolved, external.resolve())
        self.assertEqual(len(result["wiki_matches"]), 1)
        self.assertEqual(Path(result["wiki_root"]), external.resolve())

    def test_review_flags_and_receipt_are_verifiable(self) -> None:
        write_page(
            self.root / "wiki/entities/old-company.md",
            """
title: 旧公司判断
status: stale
ticker: [OLD]
review_due: 2020-01-01
""",
            """
# 旧公司判断

## 反方证据

最新数据与旧判断冲突。
""",
        )
        result = PREFLIGHT.build_preflight(
            self.root,
            context="OLD 旧公司判断",
            research_id="R-FLAG",
        )
        receipt = PREFLIGHT.save_receipt(self.root, result)
        text = receipt.read_text(encoding="utf-8")

        self.assertEqual(len(result["review_flags"]), 1)
        flags = result["review_flags"][0]["flags"]
        self.assertTrue(any("stale" in item for item in flags))
        self.assertTrue(any("复审已到期" in item for item in flags))
        self.assertTrue(any("反方" in item for item in flags))
        self.assertIn("wiki_pages_loaded:", text)
        self.assertIn("Wiki check:", text)

    def test_legacy_knowledge_match_surfaces_missing_lifecycle_fields(self) -> None:
        write_page(
            self.root / "wiki/explorations/legacy.md",
            "title: 800V 旧判断\ntype: exploration\nstatus: tentative",
            "# 800V 旧判断\n\n尚未迁移生命周期字段。",
        )
        result = PREFLIGHT.build_preflight(
            self.root, context="800V 电源架构", research_id="R-LEGACY"
        )
        self.assertEqual(len(result["knowledge"]), 1)
        flags = result["knowledge"][0]["flags"]
        self.assertIn("缺少稳定知识 ID", flags)
        self.assertIn("缺少复审日期", flags)
        self.assertIn("缺少召回信号", flags)

    def test_recorded_knowledge_usage_remains_append_only(self) -> None:
        match = {
            "id": "RULE-1",
            "type": "rule",
            "title": "规则",
            "status": "active",
            "summary": "摘要",
            "scope": "测试",
            "review_due": "2099-01-01",
            "failure_signals": [],
            "path": "wiki/rules/rule.md",
            "score": 10,
            "matched_by": ["召回信号"],
            "flags": [],
            "content": "# rule",
        }
        invocation = PREFLIGHT.lifecycle.record_load(
            self.root, "测试", [match], "R-1"
        )
        event = json.loads(
            (self.root / "workspace/knowledge-usage.jsonl").read_text(encoding="utf-8")
        )
        self.assertTrue(invocation.startswith("KU-"))
        self.assertEqual(event["knowledge_ids"], ["RULE-1"])

    def test_research_report_receives_preflight_links(self) -> None:
        report = self.root / "output/research/ifx.md"
        report.parent.mkdir(parents=True)
        report.write_text(
            "---\nid: R-IFX\nstatus: draft\npreflight_id:\n"
            "knowledge_used: []\nwiki_pages_loaded: []\n---\n\n# IFX\n",
            encoding="utf-8",
        )
        result = {
            "id": "PF-R-IFX-1234",
            "research_id": "R-IFX",
            "knowledge": [{"id": "RULE-1"}],
            "wiki_matches": [{"path": "wiki/entities/ifx.md"}],
        }
        updated = PREFLIGHT.update_research_file(self.root, report, result)
        content = updated.read_text(encoding="utf-8")

        self.assertIn("preflight_id: PF-R-IFX-1234", content)
        self.assertIn('knowledge_used: ["RULE-1"]', content)
        self.assertIn('wiki_pages_loaded: ["wiki/entities/ifx.md"]', content)

        result["research_id"] = "R-OTHER"
        with self.assertRaisesRegex(ValueError, "research id mismatch"):
            PREFLIGHT.update_research_file(self.root, report, result)

    def test_cli_record_writes_receipt_usage_and_report(self) -> None:
        report = self.root / "output/research/ifx.md"
        report.parent.mkdir(parents=True)
        report.write_text(
            "---\nid: R-CLI\nstatus: draft\npreflight_id:\n"
            "knowledge_used: []\nwiki_pages_loaded: []\n---\n\n# IFX\n",
            encoding="utf-8",
        )
        write_page(
            self.root / "wiki/entities/ifx.md",
            "title: 英飞凌\nticker: [IFX.DE]\nstatus: current",
            "# 英飞凌\n\n功率半导体。",
        )
        argv = [
            "research_preflight.py",
            "--root",
            str(self.root),
            "--context",
            "英飞凌 IFX.DE 功率半导体",
            "--research-id",
            "R-CLI",
            "--research-file",
            str(report),
            "--record",
            "--json",
        ]
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            code = PREFLIGHT.main()

        self.assertEqual(code, 0, stderr.getvalue())
        payload = json.loads(stdout.getvalue())
        self.assertTrue((self.root / payload["receipt_path"]).is_file())
        self.assertTrue((self.root / "workspace/knowledge-usage.jsonl").is_file())
        self.assertIn("preflight_id: PF-R-CLI-", report.read_text(encoding="utf-8"))

    def test_cli_rejects_research_id_already_taken_by_another_report(self) -> None:
        # 撞号回归：并行会话已在子目录占用同一 R-ID 时，后到者必须被拒绝，
        # 否则回执 preflight/{R-ID}.md 会互相覆盖（2026-11-07 ST人福/宁德案）。
        existing = self.root / "output/research/2026-11/other-session.md"
        existing.parent.mkdir(parents=True)
        existing.write_text(
            "---\nid: R-TAKEN\nstatus: draft\n---\n\n# 并行会话报告\n",
            encoding="utf-8",
        )
        # own 放更早的月份子目录，让 sorted rglob 先扫到它：若 own 排除逻辑
        # 被删，先报出的会是自己的路径，断言 other-session.md 即失败——锁死排除行为。
        mine = self.root / "output/research/2026-10/my-report.md"
        mine.parent.mkdir(parents=True, exist_ok=True)
        mine.write_text(
            "---\nid: R-TAKEN\nstatus: draft\npreflight_id:\n"
            "knowledge_used: []\nwiki_pages_loaded: []\n---\n\n# 我的报告\n",
            encoding="utf-8",
        )
        argv = [
            "research_preflight.py",
            "--root",
            str(self.root),
            "--context",
            "撞号测试",
            "--research-id",
            "R-TAKEN",
            "--research-file",
            str(mine),
            "--record",
        ]
        stdout = io.StringIO()
        stderr = io.StringIO()
        with patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
            code = PREFLIGHT.main()

        self.assertEqual(code, 2)
        self.assertIn("已被占用", stderr.getvalue())
        self.assertIn("other-session.md", stderr.getvalue())
        self.assertFalse((self.root / "output/research/preflight/R-TAKEN.md").exists())

    def test_cli_record_refuses_overwrite_of_existing_receipt(self) -> None:
        # 2026-12-31 覆盖事故修根（Q-20261231-02 选 a）：重跑同 ID 研究默认
        # 拒绝覆盖已存在回执——原始扫描记录不可再生且目录未入 git；守卫须
        # 先于 update_research_file，拒绝路径下报告/回执/usage 三面零改动；
        # --force 是唯一覆盖通道（显式逃生门）。
        report = self.root / "output/research/ifx-overwrite.md"
        report.parent.mkdir(parents=True)
        report.write_text(
            "---\nid: R-OVR\nstatus: draft\npreflight_id:\n"
            "knowledge_used: []\nwiki_pages_loaded: []\n---\n\n# IFX\n",
            encoding="utf-8",
        )
        write_page(
            self.root / "wiki/entities/ifx.md",
            "title: 英飞凌\nticker: [IFX.DE]\nstatus: current",
            "# 英飞凌\n\n功率半导体。",
        )

        def run(context: str, extra: list[str]) -> tuple[int, str, str]:
            argv = [
                "research_preflight.py",
                "--root",
                str(self.root),
                "--context",
                context,
                "--research-id",
                "R-OVR",
                "--research-file",
                str(report),
                "--record",
                *extra,
            ]
            stdout = io.StringIO()
            stderr = io.StringIO()
            with patch("sys.argv", argv), redirect_stdout(stdout), redirect_stderr(stderr):
                code = PREFLIGHT.main()
            return code, stdout.getvalue(), stderr.getvalue()

        code, stdout, stderr = run("英飞凌 IFX.DE 功率半导体", [])
        self.assertEqual(code, 0, stderr)
        receipt = self.root / "output/research/preflight/R-OVR.md"
        self.assertTrue(receipt.is_file())
        usage = self.root / "workspace/knowledge-usage.jsonl"
        first_receipt = receipt.read_text(encoding="utf-8")
        first_report = report.read_text(encoding="utf-8")

        # 第二次异 context 重跑：拒绝覆盖、三面零改动。异 context 令 PF-ID 非幂等
        # ——若守卫被后移到 update_research_file 之后，报告会先被改写为新 PF-ID，
        # 「报告逐字节不变」断言即红（r9 I-1：锁守卫顺序义务，g12b 变异可检出）。
        code, stdout, stderr = run("英飞凌 IFX.DE 功率半导体 碳化硅", [])
        self.assertEqual(code, 2)
        self.assertIn("拒绝覆盖", stderr)
        self.assertIn("--force", stderr)
        self.assertIn("--save", stderr)
        self.assertEqual(receipt.read_text(encoding="utf-8"), first_receipt)
        self.assertEqual(report.read_text(encoding="utf-8"), first_report)
        self.assertEqual(len(usage.read_text(encoding="utf-8").strip().splitlines()), 1)

        # --force + 不同 context：唯一覆盖通道，回执与报告 PF-ID 均推进
        code, stdout, stderr = run("英飞凌 IFX.DE 功率半导体 碳化硅", ["--force"])
        self.assertEqual(code, 0, stderr)
        second_receipt = receipt.read_text(encoding="utf-8")
        self.assertNotEqual(second_receipt, first_receipt)
        self.assertIn("PF-R-OVR-", second_receipt)
        self.assertIn("preflight_id: PF-R-OVR-", report.read_text(encoding="utf-8"))

    def test_save_receipt_exists_raises_without_force(self) -> None:
        # r9 M-3：save_receipt 的 ReceiptExistsError 兜底是「防直调方绕过 CLI
        # 预检」的第二道防线——CLI 层拒绝覆盖已有锁（test_cli_record_refuses_
        # overwrite_of_existing_receipt），但兜底自身此前无直调测试（被 main()
        # 的 CLI 预检遮蔽，删兜底变异 0 红）。本发直调断言兜底承重 + force 通道。
        result = PREFLIGHT.build_preflight(
            self.root, context="兜底直调测试", research_id="R-BK"
        )
        first = PREFLIGHT.save_receipt(self.root, result)
        self.assertTrue(first.is_file())
        with self.assertRaises(PREFLIGHT.ReceiptExistsError):
            PREFLIGHT.save_receipt(self.root, result)
        overwritten = PREFLIGHT.save_receipt(self.root, result, force=True)
        self.assertEqual(overwritten, first)

    def test_doctor_verifies_report_against_preflight_receipt(self) -> None:
        report = self.root / "output/research/doctor.md"
        report.parent.mkdir(parents=True)
        report.write_text(
            "---\nid: R-DOC\nstatus: active\nlinked_hypotheses: []\n"
            "preflight_id:\nknowledge_used: []\nwiki_pages_loaded: []\n---\n\n# Doctor\n",
            encoding="utf-8",
        )
        result = PREFLIGHT.build_preflight(
            self.root, context="本地扫描测试", research_id="R-DOC"
        )
        PREFLIGHT.save_receipt(self.root, result)
        PREFLIGHT.update_research_file(self.root, report, result)

        valid = DOCTOR.validate(self.root)
        self.assertEqual(valid["errors"], 0, valid["findings"])
        content = report.read_text(encoding="utf-8")
        content = PREFLIGHT.lifecycle.replace_frontmatter_scalar(
            content, "wiki_pages_loaded", '["wiki/entities/missing.md"]'
        )
        report.write_text(content, encoding="utf-8")
        invalid = DOCTOR.validate(self.root)
        codes = {item["code"] for item in invalid["findings"]}
        self.assertIn("preflight-load-mismatch", codes)


class FedSourceHintTests(unittest.TestCase):
    """Fed 一手源提示（2026-11-22 接线）：命中词条件渲染，未命中零噪音。"""

    def test_hint_flag_and_receipt_section_on_fed_context(self) -> None:
        self.assertTrue(PREFLIGHT.fed_source_hint("美联储加息路径对铜价的影响"))
        self.assertTrue(PREFLIGHT.fed_source_hint("ON RRP 用量与流动性缓冲垫"))

    def test_no_hint_on_pure_a_share_context(self) -> None:
        self.assertFalse(PREFLIGHT.fed_source_hint("贵州茅台批价与经销商打款"))

    def test_receipt_renders_section_conditionally(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "workspace-root"
            (root / "workspace").mkdir(parents=True)
            hit = PREFLIGHT.build_preflight(root, context="FOMC 12 月加息预期")
            self.assertTrue(hit["fed_sources"])
            self.assertIn("Fed 一手源", PREFLIGHT.render_receipt(hit))
            miss = PREFLIGHT.build_preflight(root, context="圆通速递单票扣非")
            self.assertFalse(miss["fed_sources"])
            self.assertNotIn("Fed 一手源", PREFLIGHT.render_receipt(miss))


if __name__ == "__main__":
    unittest.main()
