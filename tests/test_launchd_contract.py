"""launchd 试点工件契约网（r8 M-13/M-9，2026-12-27）。

背景：r8 评审席 B B5 证实 launchd 迁移四档的 shell 包装器×4 / plist×4 / 两份生产
prompt / install_launchd.sh 此前零测试锁（tests 引用全 0 行，阳性对照过）——label
指向、排程工件语法、PLISTS 数组与目录一致性、prompt 关键锚点全部靠人工核对。本文件
补一层静态契约网（不触 launchctl、不装档、CI 缺工具自动跳过）：

- bash -n 语法：四件包装器/安装器（缺 bash 或 windows 跳过——windows 的 bash
  对 launchd/macOS 工件无判别力，CI 52220101294 实证）
- plutil -lint：四份 plist（缺 plutil〔非 macOS〕跳过）
- install_launchd.sh PLISTS 数组 == tools/cron/launchd/*.plist 实际文件集
- 每份 plist ProgramArguments 引用的 .sh 在仓内存在（按 basename 对齐）
- 两份生产 prompt 关键锚点：盘前含 automation_runs_health.py（r5 D8/r6 I-5 检出网
  接线），收盘含 update_cross_asset_history（第 3 条跨资产回补环节）
- ts 格式写↔读契约（r8 M-9）：三包装器写侧 ``date '+%F %T'``（=``%Y-%m-%d %H:%M:%S``）
  与 automation_runs_health.py 读侧 ``strptime("%Y-%m-%d %H:%M:%S")`` 成对——写侧漂移
  会让全行「不可解析」点名（可见但计数爆炸），此锁防无声漂移
- 模型面钉档（Q-20261230-01）：tools/cron/*.js 过 ``node --check``（缺 node 跳过；
  平台中立、无 bash -n 的 windows 判读力问题）；run_zcode_prompt.sh 引用
  pin_cron_model.js 的锚+该文件仓内存在——wrapper 引用改名/删除后的 js=每次
  派发走「钉档失败退回宿主缺省」分支，钉档静默失效
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
CRON_DIR = REPO_ROOT / "tools" / "cron"
PLIST_DIR = CRON_DIR / "launchd"
WRAPPER_SCRIPTS = (
    "run_zcode_prompt.sh",
    "us_liquidity_slot.sh",
    "qlib_download.sh",
    "install_launchd.sh",
)


def _plists() -> list[Path]:
    return sorted(PLIST_DIR.glob("*.plist"))


class ShellSyntaxTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("bash"), "缺 bash：跳过")
    @unittest.skipIf(
        sys.platform == "win32",
        "Windows 跳过：四件 .sh 是 launchd/macOS 工件，windows 的 bash 对其无判别力"
        "（CI 52220101294 实证 bash -n rc=1 且 stderr 空——ubuntu 同测试绿、macOS 本地绿，"
        "非脚本语法问题；嫌疑=bash 解析到 WSL 启动器面或 CRLF 行尾，均在跳过面内）")
    def test_shell_scripts_pass_bash_n(self) -> None:
        for name in WRAPPER_SCRIPTS:
            path = CRON_DIR / name
            proc = subprocess.run(
                ["bash", "-n", str(path)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"{name} bash -n 失败:\n{proc.stderr}")


class PlistContractTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("plutil"), "缺 plutil（非 macOS）：跳过")
    def test_plists_pass_plutil_lint(self) -> None:
        plists = _plists()
        self.assertEqual(len(plists), 4, "launchd plist 应为四档")
        for plist in plists:
            proc = subprocess.run(
                ["/usr/bin/plutil", "-lint", str(plist)],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"{plist.name} lint 失败:\n{proc.stderr}")

    def test_install_plists_array_matches_directory(self) -> None:
        # install_launchd.sh 的 PLISTS 数组与 launchd/ 目录实际文件集一致——
        # 加档只补数组不落文件（或反之）=静默半装态
        text = (CRON_DIR / "install_launchd.sh").read_text(encoding="utf-8")
        listed = [
            ln.strip().rstrip(",")
            for ln in text.split("PLISTS=(")[1].split(")")[0].splitlines()
            if ln.strip() and not ln.strip().startswith("#")
        ]
        self.assertEqual(sorted(listed), sorted(p.name for p in _plists()))

    def test_plist_program_arguments_reference_repo_scripts(self) -> None:
        # 每份 plist 的 ProgramArguments 至少引用一个仓内 .sh（basename 对齐）——
        # plist 指向不存在/改名后的脚本=launchd 起作业即败（无头 1 秒即死同族）
        for plist in _plists():
            text = plist.read_text(encoding="utf-8")
            args_block = text.split("<key>ProgramArguments</key>")[1]
            args_block = args_block.split("</array>")[0]
            refs = [ln.strip().removeprefix("<string>").removesuffix("</string>")
                    for ln in args_block.splitlines()
                    if ln.strip().startswith("<string>") and ".sh" in ln]
            self.assertTrue(refs, f"{plist.name} ProgramArguments 未引用任何 .sh")
            for ref in refs:
                candidate = REPO_ROOT / "tools" / "cron" / Path(ref).name
                self.assertTrue(
                    candidate.exists(),
                    f"{plist.name} 引用的 {Path(ref).name} 不在 tools/cron/ 下")


class PromptAnchorTests(unittest.TestCase):
    def test_premarket_prompt_has_health_anchor(self) -> None:
        # 盘前 f 项=launchd 失败检出网的唯一消费者（r5 D8/r6 I-5）——prompt 回退
        # （如 automation_runs_health.py 行被删）会让检出网静默失去点名出口
        text = (CRON_DIR / "prompts" / "premarket-0835.txt").read_text(
            encoding="utf-8")
        self.assertIn("automation_runs_health.py", text)

    def test_close_prompt_has_crossasset_anchor(self) -> None:
        text = (CRON_DIR / "prompts" / "close-of-day-1810.txt").read_text(
            encoding="utf-8")
        self.assertIn("update_cross_asset_history", text)


class NodeContractTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_node_scripts_pass_node_check(self) -> None:
        # 与 bash -n 腿对称；node --check 平台中立，无 windows 判读力问题
        js_files = sorted(CRON_DIR.glob("*.js"))
        self.assertTrue(js_files, "tools/cron/ 下应有 js 工件（pin_cron_model.js）")
        for js in js_files:
            proc = subprocess.run(
                [shutil.which("node"), "--check", str(js)],
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, f"{js.name} node --check 失败:\n{proc.stderr}")

    def test_wrapper_model_pin_helper_anchor(self) -> None:
        # Q-20261230-01：wrapper 钉档走 pin_cron_model.js——引用与实体成对，
        # 断链=钉档静默失效（每次派发退回宿主缺省，不报红）
        wrapper = (CRON_DIR / "run_zcode_prompt.sh").read_text(encoding="utf-8")
        self.assertIn("pin_cron_model.js", wrapper)
        self.assertTrue(
            (CRON_DIR / "pin_cron_model.js").exists(),
            "run_zcode_prompt.sh 引用的 pin_cron_model.js 不在 tools/cron/ 下")


class TimestampContractTests(unittest.TestCase):
    def test_wrapper_write_side_matches_reader_strptime(self) -> None:
        # r8 M-9：写侧 ``date '+%F %T'``（=%Y-%m-%d %H:%M:%S）↔ 读侧 strptime
        # 成对锁（文本级契约；写侧漂移=全行「不可解析」，本锁防无声漂移）
        reader = (REPO_ROOT / "system" / "scripts" / "automation_runs_health.py"
                  ).read_text(encoding="utf-8")
        self.assertIn('strptime(ts_str, "%Y-%m-%d %H:%M:%S")', reader)
        for name in ("run_zcode_prompt.sh", "us_liquidity_slot.sh",
                     "qlib_download.sh"):
            text = (CRON_DIR / name).read_text(encoding="utf-8")
            self.assertIn("date '+%F %T'", text,
                          f"{name} 写侧 ts 格式漂移（契约=date '+%F %T'）")


if __name__ == "__main__":
    unittest.main()
