"""接线登记契约（2026-11-23 max 评审 r3 修根 B 刀；I-1/I-2 同族第 2 次后的机械兜底）：

① run_archive kind 白名单 ↔ object-model.md `kind` 枚举行全等——11-22 I-2 与
   11-23 I-1 两轮同为「接线新 kind 漏登 object-model」，除 skill checklist ⑥
   （同日新增的人工面）外加机械网。
② 18:25 档两脚本（update_us_liquidity / update_damodaran_erp）+ 18:10 链内
   update_money_etf_premium 的 data/custom 序列名 ↔ 三文档登记（README /
   DATA-SOURCES / skill）——11-23 I-2「README 零同步」系 11-22 I-2 同族第 2
   次，硬规则要求修根不止于补丁。2026-11-28 评审：发现约定放宽为「以 SERIES
   结尾的大写常量」（原 [A-Z_]*SERIES 不容数字，PREM_511880_SERIES 型名字
   逃逸发现靠手工 PINNED；ump 常量已按约定改名，DISCOVERY 扩第三脚本）。
③ 关键事实值锁（2026-11-28 评审 I-10 新增）：四处同源行（AGENTS/CLAUDE +
   system/templates 双模板）的触发线数值与代码常量对拍——原 token 级存在性
   断言对「四处一起改事实」（D08：<-5bp 漂到 <-3bp）全绿，点锁不是面锁。

已知限制（与 test_changelog_freshness 限制③同款先例，评审 A 侧人工兜底）：
- 序列自动发现只认脚本内「以 SERIES 结尾的大写常量 = 序列 id」命名约定；
  新脚本或新命名约定逃逸发现，须同步扩 DISCOVERY_SCRIPTS / PINNED_SERIES。
- cn 侧 update_cn_liquidity 序列按内容名（Shibor/社融/中国 10Y）而非序列 id
  登记，不在本机械网内。
- cron prompt 一致性（checklist ⑥ 的另一半）无可解析本地载体，仍靠人工核对
  （skill checklist ⑥ 已改为点名三份 prompt + 列 kind 名去计数词）。

变异验证：HUB_REPO_ROOT 指向 /tmp 仓库副本、改副本内文档应红（doc 侧两方向
均验证过：object-model 删 kind → test①红；README 删序列名 → test②红；
2026-11-28：AGENTS/CLAUDE 触发线数值漂移 → test③红，四处同改事实同红）。
2026-11-28 评审 B-I7 修根：网自身配置原无自保护——发现正则回退旧约定、清单
缩减、事实值文档集缩水，全量均绿（9 发变异全零锁）。NetSelfCheckTests 把
三份清单与字面量元组对拍、发现集 ⊇ 已接线序列字面量（首发即抓到 us-rrp-daily
常量名裸 SERIES 逃逸发现）、发现脚本缺失即红。
"""

from __future__ import annotations

import os
import re
import tempfile
import unicodedata
import unittest
from pathlib import Path

import _test_paths  # noqa: F401  （tools/daily-watch/scripts 上 sys.path）
import batch_ledger

ROOT = Path(os.environ.get("HUB_REPO_ROOT",
                           Path(__file__).resolve().parents[1]))

# data/custom 序列发现脚本（18:25 档两脚本 + 18:10 第 4 条链内货币ETF +
# us-321-crack 手工档裂解价差（2026-11-28 接线 Q-20261128-04）；
# cn 侧 update_cn_liquidity 见模块 docstring 限制）
DISCOVERY_SCRIPTS = ("update_us_liquidity.py", "update_damodaran_erp.py",
                     "update_money_etf_premium.py", "update_crack_spread.py")
# 命名约定逃逸时的手工钉入位（当前为空——ump 常量已按约定改名）
PINNED_SERIES: tuple[str, ...] = ()
DOC_FILES = ("tools/daily-watch/README.md", "DATA-SOURCES.md",
             "system/skills/daily-watch.md")

_KIND_ENUM_RE = re.compile(r"`kind`\s*[^\s：`]+：`([^`]+)`")
_SERIES_CONST_RE = re.compile(
    r'^[A-Z][A-Z0-9_]*SERIES\s*=\s*"([a-z0-9][a-z0-9-]*)"', re.M)

# 事实值锁（I-10）：四处同源行所在文件——触发线数值以 ump 常量为真值来源；
# 2026-11-30 B-I6：skill:133 货币ETF 段（散文行）一并入锁（B 实验 f4：skill 触发线
# 改 <-3bp 原全绿）。DATA-SOURCES 宏观行数值仍不在锁内（已知限制：f2 族）。
FACT_VALUE_DOCS = ("AGENTS.md", "CLAUDE.md",
                   "system/templates/AGENTS.md", "system/templates/CLAUDE.md",
                   "system/skills/daily-watch.md")


class KindEnumContractTests(unittest.TestCase):
    def test_object_model_kind_enum_equals_run_archive_kinds(self) -> None:
        doc = ROOT / "system" / "integrations" / "object-model.md"
        m = _KIND_ENUM_RE.search(doc.read_text(encoding="utf-8"))
        self.assertIsNotNone(
            m, "object-model.md 找不到 `kind` 枚举行——漏登或格式漂移")
        doc_kinds = {k.strip() for k in m.group(1).split("/")}
        kinds = set(batch_ledger._load_run_archive().KINDS)  # 生产同款加载路径
        self.assertEqual(
            doc_kinds, kinds,
            f"object-model kind 枚举与 run_archive.KINDS 漂移（skill 文档同步硬规则⑥）："
            f"只在文档={sorted(doc_kinds - kinds)} 只在代码={sorted(kinds - doc_kinds)}")


class SeriesRegistrationContractTests(unittest.TestCase):
    def _discovered(self) -> set[str]:
        return _discovered_series(ROOT)

    def test_1825_series_registered_in_three_docs(self) -> None:
        missing = _missing_series(ROOT)
        self.assertEqual(
            missing, {},
            f"18:25 档序列未按 checklist ①②③ 落三文档：{missing}")

    def test_net_goes_red_on_missing_series(self) -> None:
        # 2026-11-30 评审 B-M8：登记网自保护二选一取「元测试」——对照要能变红。
        # NetSelfCheckTests 只把配置钉成字面量（同步漂移罩不住）；本例用合成最小仓
        # 证明网本身活着：文档缺序列名必须被报出且点名缺的文档，补齐必须干净。
        names = [f"demo-series-{i}" for i in range(len(DISCOVERY_SCRIPTS))]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tools" / "daily-watch" / "scripts").mkdir(parents=True)
            for i, fname in enumerate(DISCOVERY_SCRIPTS):
                (root / "tools" / "daily-watch" / "scripts" / fname).write_text(
                    f'DEMO_{i}_SERIES = "{names[i]}"\n', encoding="utf-8")
            for doc in DOC_FILES:
                p = root / doc
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text("占位\n", encoding="utf-8")
            self.assertEqual(sorted(_missing_series(root)), sorted(names))  # 全缺=全报
            full = " ".join(names)
            for doc in DOC_FILES[:-1]:
                (root / doc).write_text(full, encoding="utf-8")
            miss = _missing_series(root)
            self.assertEqual(sorted(miss), sorted(names))                 # 仅末文档缺
            self.assertTrue(all(v == [DOC_FILES[-1]] for v in miss.values()), miss)
            (root / DOC_FILES[-1]).write_text(full, encoding="utf-8")
            self.assertEqual(_missing_series(root), {})                   # 补齐=干净


def _discovered_series(root: Path, scripts: tuple[str, ...] = DISCOVERY_SCRIPTS) -> set[str]:
    names: set[str] = set()
    for fname in scripts:
        path = root / "tools" / "daily-watch" / "scripts" / fname
        # B-I7：发现脚本缺失=配置漂移，直接 fail（原静默跳过=网可被整体关掉）
        if not path.exists():
            raise AssertionError(f"发现脚本不存在（路径漂移？）: {fname}")
        names |= set(_SERIES_CONST_RE.findall(path.read_text(encoding="utf-8")))
    return names


def _missing_series(root: Path) -> dict[str, list[str]]:
    missing: dict[str, list[str]] = {}
    for name in sorted(_discovered_series(root) | set(PINNED_SERIES)):
        for doc in DOC_FILES:
            path = root / doc
            if not path.exists():
                raise AssertionError(f"{doc} 不存在（路径漂移？）")
            if name not in path.read_text(encoding="utf-8"):
                missing.setdefault(name, []).append(doc)
    return missing


class NetSelfCheckTests(unittest.TestCase):
    """登记网自身配置的自保护（2026-11-28 评审 B-I7）：改测试自身 9 发变异
    全零锁——发现正则回退、清单缩减、事实值文档集缩水全量均绿。本组把配置
    钉进字面量：改网先红在这里。"""

    def test_config_lists_locked_by_literals(self) -> None:
        self.assertEqual(DISCOVERY_SCRIPTS,
                         ("update_us_liquidity.py", "update_damodaran_erp.py",
                          "update_money_etf_premium.py", "update_crack_spread.py"))
        self.assertEqual(DOC_FILES,
                         ("tools/daily-watch/README.md", "DATA-SOURCES.md",
                          "system/skills/daily-watch.md"))
        self.assertEqual(FACT_VALUE_DOCS,
                         ("AGENTS.md", "CLAUDE.md",
                          "system/templates/AGENTS.md", "system/templates/CLAUDE.md",
                          "system/skills/daily-watch.md"))
        self.assertEqual(PINNED_SERIES, ())

    def test_discovered_covers_all_wired_series(self) -> None:
        # ⊇ 已接线序列字面量：命名约定逃逸（如裸 SERIES 常量）在此先行暴露
        discovered = SeriesRegistrationContractTests()._discovered()
        required = {"us-rrp-daily", "us-hy-oas", "us-erp-monthly",
                    "us-321-crack", "cn-money-etf-prem-511880",
                    "cn-money-etf-prem-511990"}
        self.assertTrue(required <= discovered,
                        f"已接线序列逃逸发现约定（须改常量名或钉入 PINNED_SERIES）："
                        f"{sorted(required - discovered)}")


class NetSelfCheckMetaPinsTests(unittest.TestCase):
    """R 族元钉（2026-11-30 评审 B-M8 二选一取「元测试钉死」）——R07（⊇ 方向
    反转）/R09（删债跌反向锚）/R11（required 单点缩水）单点变异不再零锁：
    关键事实在第二处独立持有，改网须两处同改才可能静默。"""

    def test_discovered_series_pinned_exactly(self) -> None:
        # 第二份字面+等值断言：R11 缩 NetSelfCheck 的 required、R07 翻 ⊇ 方向，
        # 任何单点都动不了这里——新序列逃逸发现约定仍会被本行抓红
        discovered = SeriesRegistrationContractTests()._discovered()
        self.assertEqual(
            sorted(discovered),
            ["cn-money-etf-prem-511880", "cn-money-etf-prem-511990",
             "us-321-crack", "us-erp-monthly", "us-hy-oas", "us-rrp-daily"])

    def test_cn10y_riskoff_anchor_pinned_here_too(self) -> None:
        # R09：债跌阈值反向锚在第二处持有（删原断言后本行仍红）——常量与文档
        # needle 两侧各留一份独立字面
        import update_money_etf_premium as ump
        self.assertEqual(ump.CN10Y_RISKOFF_UP_BP, 3.0)
        self.assertEqual(ump.REPAIR_FAIL_POISON_BP, 30)
        self.assertEqual(ump.POISON_PREM_BP, 200)
        self.assertEqual(ump.TRIGGER_MAX_DAY_GAP, 14)
        self.assertEqual(ump.ALERT_THRESH_BP, -5.0)
        root = Path(__file__).resolve().parents[1]
        for doc in ("AGENTS.md", "DATA-SOURCES.md"):
            self.assertIn("10Y 单日上行 ≥+3bp", (root / doc).read_text(encoding="utf-8"),
                          f"{doc} 债跌 needle 漂移")

    def test_intraday_cutover_pinned_in_doc_rows(self) -> None:
        # 2026-12-01 复查 r2（R2-M2，B-I6「四常量入文档行」余项）：盘中闸 15:05
        # 此前只在代码里——常量与四处同源行各留一份独立字面，单点改任一侧即红
        import update_money_etf_premium as ump
        self.assertEqual(ump.INTRADAY_CUTOVER, "15:05")
        root = Path(__file__).resolve().parents[1]
        for doc in ("AGENTS.md", "CLAUDE.md", "system/templates/AGENTS.md",
                    "system/templates/CLAUDE.md", "DATA-SOURCES.md"):
            self.assertIn("盘中闸门=北京时间 <15:05", (root / doc).read_text(encoding="utf-8"),
                          f"{doc} 盘中闸 needle 漂移")


class FactValueContractTests(unittest.TestCase):
    """关键事实值锁（2026-11-28 评审 I-10，B 席 D08 判例；2026-11-30 评审 B-I6 重构）。

    原实现=精确子串 needle。B 席文档实验（doc-experiments d 系列）证实它是
    「关键词锁」：token 空壳（关键词在、语义句被掏空）、HTML 注释藏匿（事实整段
    挪进 <!-- -->）、矛盾共存（<-5bp 与 <-3bp 并存）全部照绿，而事实不变的改写
    （空格 / 3.0bp / 全角）反而红。本版四道：①只看货币ETF 同源行，先剥 HTML
    注释、NFKC 归一；②每个事实用正则捕数值、与代码常量按数值相等比较（排版
    无关）；③否定断言：同一事实行内不得出现第二个不同阈值、不得残留旧值；
    ④语义 token 最低信息量（失败语义、asof 对齐、分支、弃行）不得被掏空。
    值真值来源=ump 常量；四处同源行「一起改事实」同样红（I-10 原语义保留）。"""

    @staticmethod
    def _fact_rows() -> dict[str, str]:
        """每份文档取承载货币ETF 事实的那一行：入口文档=数据源表行（| 开头），
        skill=含触发线句的散文行（同文件 L86 账本段也点名序列，故加触发线锚）。"""
        rows: dict[str, str] = {}
        for doc in FACT_VALUE_DOCS:
            path = ROOT / doc
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                if "cn-money-etf-prem-511880" not in line:
                    continue
                if doc.endswith("daily-watch.md"):
                    if "触发线=连续" in line:
                        rows[doc] = line
                elif line.lstrip().startswith("|"):
                    rows[doc] = line
        return rows

    @staticmethod
    def _visible(line: str) -> str:
        line = re.sub(r"<!--.*?-->", "", line, flags=re.S)  # HTML 注释藏匿
        return unicodedata.normalize("NFKC", line)           # 全角/兼容字形归一

    def test_money_etf_row_present_in_all_four_docs(self) -> None:
        self.assertEqual(set(self._fact_rows()), set(FACT_VALUE_DOCS),
                         "同源行缺失（序列名漂移/被改成非表格行）")

    def test_fact_values_match_code(self) -> None:
        import update_money_etf_premium as ump
        num = r"(\d+(?:\.\d+)?)"
        for doc, raw in self._fact_rows().items():
            text = self._visible(raw)
            with self.subTest(doc=doc):
                trig = [(int(n), float(t)) for n, t in re.findall(
                    rf"连续\s*(\d+)\s*(?:个)?(?:交易)?日\s*<\s*-?\s*{num}\s*bp", text)]
                self.assertEqual(trig, [(ump.CONSEC_DAYS, abs(ump.ALERT_THRESH_BP))],
                                 "触发线数值漂移/矛盾共存（行内须恰一组）")
                poison = sorted({float(x) for x in re.findall(rf"±\s*{num}\s*bp", text)})
                self.assertEqual(
                    poison, sorted([ump.POISON_PREM_BP, ump.REPAIR_FAIL_POISON_BP]),
                    "±bp 阈值集合与常量不符（漂移/旧值残留/缺 ±30bp 弃行规则）")
                self.assertEqual([float(x) for x in re.findall(
                    rf"10Y 单日上行\s*≥\s*\+?\s*{num}\s*bp", text)],
                    [ump.CN10Y_RISKOFF_UP_BP], "债跌阈值漂移或矛盾共存")
                self.assertEqual({float(x) for x in re.findall(r"≥\s*\+?\s*(\d+(?:\.\d+)?)\s*bp", text)},
                                 {ump.CN10Y_RISKOFF_UP_BP}, "行内出现第二个 ≥Nbp 阈值（矛盾共存）")
                self.assertEqual([float(x) for x in re.findall(
                    r"固定净值型\s*(\d+)\s*锚", text)], [ump.NAV_511990_ANCHOR], "100 锚漂移")
                self.assertEqual([float(x) for x in re.findall(
                    r"P5\s*=\s*(-?\d+(?:\.\d+)?)\s*bp", text)], [ump.BASELINE_P5_BP])
                self.assertEqual([float(x) for x in re.findall(
                    rf"P95\s*=\s*\+?\s*{num}\s*bp", text)], [ump.BASELINE_P95_BP])
                self.assertEqual([float(x) for x in re.findall(
                    rf"回落\s*≥\s*{num}%\s*才算除权", text)],
                    [ump.EXDIV_MIN_DROP_RATIO * 100], "除权回落比漂移")
                for tok in ("双基金同向", "相邻交易日", "risk-on", "risk-off", "方向不明",
                            "语境按读数日 asof 对齐", "读数截至上一交易日",
                            "cn-money-etf-prem-511990", "弃行",
                            "主锚 511880 失败=非零", "第二腿 511990 失败只告警"):
                    self.assertIn(tok, text, f"语义 token 被掏空: {tok}")
                self.assertNotIn("±50bp", text, "旧守卫阈值残留")
                self.assertNotRegex(text, r"连续\s*\d+\s*日\s*>", "触发方向被对调")

    def test_visible_text_ignores_html_comments_and_fullwidth(self) -> None:
        # 锁的自检：注释藏匿与全角改写按预期处理（事实在注释里=不算数；全角/
        # 无空格是排版差异，数值照常捕到）
        self.assertNotIn("<-5bp", self._visible("触发线 <!-- 连续 2 日 <-5bp --> 且"))
        self.assertEqual(self._visible("连续２日＜－５bp"), "连续2日<-5bp")
        num = r"(\d+(?:\.\d+)?)"
        self.assertEqual(re.findall(rf"连续\s*(\d+)\s*(?:个)?(?:交易)?日\s*<\s*-?\s*{num}\s*bp",
                                    self._visible("连续２日＜－５bp")), [("2", "5")])

    def test_trigger_threshold_matches_code(self) -> None:
        # 代码侧反向锚：常量被误改（如 -3.0）而四处文档没跟 → 本组也红
        import update_money_etf_premium as ump
        self.assertEqual(ump.ALERT_THRESH_BP, -5.0,
                         "触发线阈值漂移须四处同源行+skill+CHANGELOG 同步")
        self.assertEqual(ump.CONSEC_DAYS, 2)
        self.assertEqual(ump.CN10Y_RISKOFF_UP_BP, 3.0,
                         "债跌阈值漂移须四处同源行+skill+CHANGELOG 同步（#14 预注册）")
        self.assertEqual(ump.REPAIR_FAIL_POISON_BP, 30.0,
                         "±30bp 弃行阈值漂移须四处同源行+skill 同步（A-I1/A-I2）")
        self.assertEqual(ump.POISON_PREM_BP, 200.0)
        self.assertEqual(ump.EXDIV_MIN_DROP_RATIO, 0.0005)


if __name__ == "__main__":
    unittest.main()
