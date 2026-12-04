"""append_frontmatter 工具测试（EXP-08-01 修根第②件：替代手工 Edit 列表）。"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from _test_paths import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "system" / "scripts"))
import yaml  # noqa: E402

_SPEC = importlib.util.spec_from_file_location(
    "append_frontmatter", REPO_ROOT / "system/scripts/append_frontmatter.py"
)
assert _SPEC and _SPEC.loader
APPEND = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(APPEND)


def write(tmp: Path, name: str, frontmatter: str, body: str = "# note\n") -> Path:
    path = tmp / name
    path.write_text(f"---\n{frontmatter.strip()}\n---\n\n{body}", encoding="utf-8")
    return path


def meta(path: Path) -> dict:
    raw = path.read_text(encoding="utf-8").split("---")[1]
    return yaml.safe_load(raw)


class AppendListTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_append_to_indented_list_keeps_style_and_count(self) -> None:
        path = write(
            self.root,
            "a.md",
            """
id: E1
ticker:
  - 601899.SH
  - 600660.SH
related:
  - '[[601899]]'
""",
        )
        result = APPEND.append_to_file(path, list_field="ticker", items=["002714.SZ"])
        self.assertTrue(result["written"])
        m = meta(path)
        self.assertEqual(m["ticker"], ["601899.SH", "600660.SH", "002714.SZ"])
        # 新项继承本块 2 缩进
        self.assertIn("  - 002714.SZ", path.read_text(encoding="utf-8"))
        # 其他字段不受影响
        self.assertEqual(m["related"], ["[[601899]]"])

    def test_append_to_zero_indent_list(self) -> None:
        path = write(
            self.root,
            "b.md",
            "id: E2\nbased_on:\n- a.md\n- b.md\n",
        )
        APPEND.append_to_file(path, list_field="based_on", items=["c.md"])
        m = meta(path)
        self.assertEqual(m["based_on"], ["a.md", "b.md", "c.md"])
        self.assertIn("\n- c.md", path.read_text(encoding="utf-8"))

    def test_idempotent_skip_existing(self) -> None:
        path = write(self.root, "c.md", "id: E3\nticker:\n- 601899.SH\n")
        result = APPEND.append_to_file(path, list_field="ticker", items=["601899.SH"])
        self.assertFalse(result["written"])
        self.assertEqual(meta(path)["ticker"], ["601899.SH"])

    def test_new_field_created_at_zero_indent(self) -> None:
        path = write(self.root, "d.md", "id: E4\ntitle: t\n")
        APPEND.append_to_file(path, list_field="concepts", items=["双分位镜像"])
        m = meta(path)
        self.assertEqual(m["concepts"], ["双分位镜像"])

    def test_inline_list_converted_to_block(self) -> None:
        path = write(self.root, "e.md", "id: E5\nticker: [601899.SH, 600660.SH]\n")
        APPEND.append_to_file(path, list_field="ticker", items=["002714.SZ"])
        m = meta(path)
        self.assertEqual(m["ticker"], ["601899.SH", "600660.SH", "002714.SZ"])

    def test_scalar_field_refused(self) -> None:
        path = write(self.root, "f.md", "id: E6\nticker: 601899.SH\n")
        with self.assertRaises(SystemExit):
            APPEND.append_to_file(path, list_field="ticker", items=["002714.SZ"])

    def test_dry_run_writes_nothing(self) -> None:
        path = write(self.root, "g.md", "id: E7\nticker:\n- 601899.SH\n")
        before = path.read_text(encoding="utf-8")
        result = APPEND.append_to_file(
            path, list_field="ticker", items=["002714.SZ"], dry_run=True
        )
        self.assertEqual(path.read_text(encoding="utf-8"), before)
        self.assertFalse(result["written"])


class AppendMapTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_append_nested_mapping_entry(self) -> None:
        path = write(
            self.root,
            "h.md",
            "id: E8\nentity_salience:\n  601899.SH: core\ntags:\n- a\n",
        )
        result = APPEND.append_to_file(
            path, map_field="entity_salience", entries=[("002714.SZ", "core")]
        )
        self.assertTrue(result["written"])
        m = meta(path)
        self.assertEqual(
            m["entity_salience"], {"601899.SH": "core", "002714.SZ": "core"}
        )
        self.assertEqual(m["tags"], ["a"])

    def test_map_skip_existing_key(self) -> None:
        path = write(
            self.root, "i.md", "id: E9\nentity_salience:\n  601899.SH: core\n"
        )
        result = APPEND.append_to_file(
            path, map_field="entity_salience", entries=[("601899.SH", "mention")]
        )
        self.assertFalse(result["written"])
        self.assertEqual(meta(path)["entity_salience"], {"601899.SH": "core"})


class RendererAndEncodingTests(unittest.TestCase):
    """评审 I-2/I-3 + --entry 可重复（2026-11-13 max 评审当日尾批）。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_special_yaml_chars_quoted_stay_str(self) -> None:
        path = write(
            self.root,
            "q.md",
            """
id: E1
concepts:
- 双高型战略溢价定价
""",
        )
        APPEND.append_to_file(
            path,
            list_field="concepts",
            items=["a: b", "[x]", "*ref", "#注释", "分位差 >40pct 时（分裂）"],
        )
        m = meta(path)
        tail = m["concepts"][1:]
        self.assertTrue(all(isinstance(c, str) for c in tail))
        self.assertIn("a: b", tail)
        self.assertIn("[x]", tail)
        self.assertIn("*ref", tail)
        self.assertIn("#注释", tail)

    def test_repeatable_map_entries_all_applied(self) -> None:
        path = write(
            self.root,
            "m.md",
            """
id: E1
entity_salience:
  601899.SH: core
""",
        )
        result = APPEND.append_to_file(
            path,
            map_field="entity_salience",
            entries=[("000333.SZ", "core"), ("600900.SH", "core")],
        )
        self.assertEqual(len(result["applied"]), 2)
        self.assertEqual(
            meta(path)["entity_salience"],
            {"601899.SH": "core", "000333.SZ": "core", "600900.SH": "core"},
        )

    def test_bom_and_crlf_preserved(self) -> None:
        path = self.root / "bom.md"
        path.write_bytes(
            b"\xef\xbb\xbf"
            + "---\r\nid: E1\r\nticker:\r\n- 601899.SH\r\n---\r\n\r\n# note\r\n".encode(
                "utf-8"
            )
        )
        APPEND.append_to_file(path, list_field="ticker", items=["600900.SH"])
        raw = path.read_bytes()
        self.assertTrue(raw.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", raw)
        self.assertNotIn(b"\n600900", raw.replace(b"\r\n", b""))
        m = yaml.safe_load(raw.decode("utf-8-sig").split("---")[1])
        self.assertEqual(m["ticker"], ["601899.SH", "600900.SH"])


class InlineQuotedCommaTests(unittest.TestCase):
    """内联列表引号内逗号不切（2026-11-13 max 评审 Minor）。"""

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_quoted_comma_kept_in_one_item(self) -> None:
        path = write(
            self.root,
            "i.md",
            "id: E1\nrelated: ['a, b', c]",
        )
        APPEND.append_to_file(path, list_field="related", items=["d"])
        self.assertEqual(meta(path)["related"], ["a, b", "c", "d"])


class SelectorOnceGuardTests(unittest.TestCase):
    """字段选择器旗标重复/混用=parse 阶段响亮失败（2026-12-02 第 2 案修根）。

    第 1 案 2026-11-15（伊利落卡）、第 2 案 2026-12-02（迈威落卡）：重复
    --list/--map 时 argparse 末值生效，全部 --item/--entry 静默错归最后一个
    字段，「项数恰好 +N」校验拦不住（总数对、归属错）。修根=选择器重复或
    混用一律 exit 2 不落盘；契约=一次调用只配一个 --list 或 --map。
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _run_cli(self, argv: list[str]):
        with mock.patch.object(sys, "argv", ["append_frontmatter.py"] + argv):
            return APPEND.main()

    def test_repeated_list_flag_errors_and_writes_nothing(self) -> None:
        path = write(
            self.root,
            "a.md",
            "id: E1\nbased_on:\n- x.md\nticker:\n- 601899.SH\n",
        )
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self._run_cli(
                [
                    str(path),
                    "--list", "based_on", "--item", "y.md",
                    "--list", "ticker", "--item", "600660.SH",
                ]
            )
        self.assertEqual(cm.exception.code, 2)
        # parse 阶段拦截：文件一个字节不动（第 1/2 案的事故形态=错归写盘）
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_repeated_map_flag_errors_and_writes_nothing(self) -> None:
        path = write(
            self.root,
            "b.md",
            "id: E2\nentity_salience:\n  601899.SH: core\n",
        )
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self._run_cli(
                [
                    str(path),
                    "--map", "entity_salience", "--entry", "600660.SH=core",
                    "--map", "tagging", "--entry", "completed=x",
                ]
            )
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_list_and_map_mixed_in_one_call_errors(self) -> None:
        path = write(self.root, "c.md", "id: E3\nticker:\n- 601899.SH\n")
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            self._run_cli(
                [
                    str(path),
                    "--list", "ticker", "--item", "600660.SH",
                    "--map", "entity_salience", "--entry", "600660.SH=core",
                ]
            )
        self.assertEqual(cm.exception.code, 2)
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_single_field_cli_still_works(self) -> None:
        path = write(self.root, "d.md", "id: E4\nticker:\n- 601899.SH\n")
        self._run_cli([str(path), "--list", "ticker", "--item", "600660.SH"])
        self.assertEqual(meta(path)["ticker"], ["601899.SH", "600660.SH"])


class SelectorPairingGuardTests(unittest.TestCase):
    """选择器×值参数配对契约（2026-12-02 晚场 max 评审 A-M3/A-M4 修根）。

    _StoreOnce 之后仍剩四条静默路径：①`--list ""` 空串以 truthy 假值绕过混用
    检查，与 --map 并传后拼出非法空键 `:`（只靠 YAML 复验兜底）；②跨模式冗余
    参数（--list+--entry / --map+--item）被静默丢弃；③`--list` 缺 `--item` 与
    ④`--map` 缺 `--entry` 在 API 层是静默空转（written=False、exit 0）——③的 CLI
    检查此前零锁（席 A 变异 M-C4 存活）。修根：CLI 与 Python API 在动文件之前
    执行同一份契约，一律 exit 2 / SystemExit 且文件零字节变动。
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _fixture(self) -> Path:
        return write(
            self.root,
            "pair.md",
            "id: E1\nbased_on:\n- x.md\nticker:\n- 601899.SH\nentity_salience:\n  601899.SH: core\n",
        )

    def _assert_cli_rejected(self, argv: list[str]) -> None:
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            with mock.patch.object(sys, "argv", ["append_frontmatter.py"] + argv):
                APPEND.main()
        self.assertEqual(cm.exception.code, 2, argv)
        self.assertEqual(path.read_text(encoding="utf-8"), before, argv)

    def test_empty_list_selector_with_map_is_rejected(self) -> None:
        # 形态①：空串 --list 不得以假值绕过混用检查（旧代码靠 YAML 复验 rc=1 兜底）
        self._assert_cli_rejected(
            [str(self._fixture()), "--list", "", "--item", "BOOM",
             "--map", "entity_salience", "--entry", "600660.SH=core"]
        )

    def test_empty_selector_alone_is_rejected(self) -> None:
        self._assert_cli_rejected([str(self._fixture()), "--list", "", "--item", "BOOM"])
        self._assert_cli_rejected([str(self._fixture()), "--map", " ", "--entry", "a=b"])

    def test_list_without_item_is_rejected(self) -> None:
        # 形态③ / 变异 M-C4：删掉 main 的「--list 需要 --item」后，旧 API 静默空转
        # 返回 exit 0——本锁要求 exit 2。
        self._assert_cli_rejected([str(self._fixture()), "--list", "ticker"])

    def test_map_without_entry_is_rejected(self) -> None:
        self._assert_cli_rejected([str(self._fixture()), "--map", "entity_salience"])

    def test_cross_mode_redundant_flags_are_rejected(self) -> None:
        # 形态②：--list 模式带 --entry、--map 模式带 --item，此前被静默丢弃
        self._assert_cli_rejected(
            [str(self._fixture()), "--list", "ticker", "--item", "600660.SH",
             "--entry", "600660.SH=core"]
        )
        self._assert_cli_rejected(
            [str(self._fixture()), "--map", "entity_salience",
             "--entry", "600660.SH=core", "--item", "600660.SH"]
        )

    def test_api_enforces_same_contract_before_touching_file(self) -> None:
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        bad_calls = [
            dict(list_field="ticker", items=["600660.SH"],
                 map_field="entity_salience", entries=[("600660.SH", "core")]),
            dict(list_field="", items=["BOOM"], map_field="entity_salience",
                 entries=[("600660.SH", "core")]),
            # 字面形态单独命中（变异验证抓出的零锁）：list_field 空串且不并传 map_field——
            # 上面那条先被互斥检查拦下，这条才直接考验空串判定本身。
            dict(list_field="", items=["BOOM"]),
            dict(list_field="ticker"),                      # 缺 items
            dict(map_field="entity_salience"),              # 缺 entries
            dict(list_field="  ", items=["BOOM"]),
            dict(map_field="", entries=[("a", "b")]),
        ]
        for kwargs in bad_calls:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(SystemExit) as ctx:
                    APPEND.append_to_file(path, **kwargs)
                # 锁的是前置校验门而非 YAML 复验兜底：变异验证抓出零锁——空串判定退回
                # truthy 时，非法空键 `:` 会一路写进 frontmatter、由 YAML 复验拦下，同样
                # 抛 SystemExit 且不落盘；只断言异常类型区分不了两道门。
                self.assertIn("ERROR:", str(ctx.exception.code))
                self.assertNotIn("合法 YAML", str(ctx.exception.code), f"被 YAML 兜底拦下而非前置校验：{kwargs}")
                self.assertEqual(path.read_text(encoding="utf-8"), before)
                self.assertFalse(path.with_suffix(".md.tmp-append").exists())

    def test_api_empty_selector_with_other_field_reports_mutual_exclusion_first(self) -> None:
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        # A-M3 字面形态：空串选择器与另一字段并传，必须先报「互斥」而非「空串」——
        # 原 truthy 写法下 `--list ""` 假值绕过混用检查、与 --map 并传后拼出非法空键。
        with self.assertRaises(SystemExit) as ctx:
            APPEND.append_to_file(path, list_field="", items=["BOOM"],
                                  map_field="entity_salience", entries=[("600660.SH", "core")])
        self.assertIn("不能同时指定", str(ctx.exception.code))
        self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_api_single_field_calls_still_work(self) -> None:
        path = self._fixture()
        self.assertTrue(
            APPEND.append_to_file(path, list_field="ticker", items=["600660.SH"])["written"]
        )
        self.assertTrue(
            APPEND.append_to_file(
                path, map_field="entity_salience", entries=[("600660.SH", "core")]
            )["written"]
        )
        m = meta(path)
        self.assertEqual(m["ticker"], ["601899.SH", "600660.SH"])
        self.assertEqual(m["entity_salience"], {"601899.SH": "core", "600660.SH": "core"})



class BlankValueGuardTests(unittest.TestCase):
    """值空值家族契约（2026-12-03 max 评审 C-M2 修根）。

    选择器空串已堵（A-M3），但值侧四形态此前放行：`--item ''` → 写 `- ''`、
    `--item '  '` → 写纯空白、`--entry '=v'` → 写空键、`--entry 'k='` → 写空值
    （根因 `not args.item` 对 [""] 为假值、`=` 检查只验分隔符不验两侧；Python API
    同样放行）。修根：契约判定落在 CLI 与 API 共用的 append_to_file 里，四形态
    一律 SystemExit 且文件零字节变动。
    """

    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _fixture(self) -> Path:
        return write(
            self.root,
            "blank.md",
            "id: E1\nbased_on:\n- x.md\nticker:\n- 601899.SH\n",
        )

    def _assert_rejected(self, argv: list[str]) -> None:
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        with self.assertRaises(SystemExit) as cm:
            with mock.patch.object(sys, "argv", ["append_frontmatter.py"] + argv):
                APPEND.main()
        self.assertEqual(cm.exception.code, 2, argv)
        self.assertEqual(path.read_text(encoding="utf-8"), before, argv)

    def test_cli_blank_item_empty_string_rejected(self) -> None:
        self._assert_rejected([str(self._fixture()), "--list", "based_on", "--item", ""])

    def test_cli_blank_item_whitespace_only_rejected(self) -> None:
        self._assert_rejected([str(self._fixture()), "--list", "based_on", "--item", "  "])

    def test_cli_blank_entry_key_rejected(self) -> None:
        self._assert_rejected([str(self._fixture()), "--map", "entity_salience", "--entry", "=core"])

    def test_cli_blank_entry_value_rejected(self) -> None:
        self._assert_rejected([str(self._fixture()), "--map", "entity_salience", "--entry", "600660.SH="])
        self._assert_rejected([str(self._fixture()), "--map", "entity_salience", "--entry", "600660.SH=  "])

    def test_api_enforces_same_blank_value_contract(self) -> None:
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        for kwargs in (
            {"list_field": "based_on", "items": [""]},
            {"list_field": "based_on", "items": [" "]},
            {"map_field": "entity_salience", "entries": [(" ", "core")]},
            {"map_field": "entity_salience", "entries": [("600660.SH", "")]},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(SystemExit):
                    APPEND.append_to_file(path, **kwargs)
                self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_api_rejects_non_string_values_before_touching_file(self) -> None:
        # Python API 传非字符串 / 非（键, 值）二元组：同样 SystemExit 且文件零字节变动，
        # 不等到 .strip() 抛 AttributeError、或解包时抛 ValueError
        path = self._fixture()
        before = path.read_text(encoding="utf-8")
        for kwargs in (
            {"list_field": "based_on", "items": [3]},
            {"map_field": "entity_salience", "entries": [("600660.SH", 1)]},
            {"map_field": "entity_salience", "entries": [("600660.SH",)]},
            {"map_field": "entity_salience", "entries": ["600660.SH=core"]},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(SystemExit) as cm:
                    APPEND.append_to_file(path, **kwargs)
                self.assertIn("ERROR", str(cm.exception.code))
                self.assertEqual(path.read_text(encoding="utf-8"), before)

    def test_nonblank_values_still_accepted(self) -> None:
        path = self._fixture()
        result = APPEND.append_to_file(path, list_field="based_on", items=["值得写的条目"])
        self.assertTrue(result["written"])
        self.assertIn("- 值得写的条目", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
