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
- r9 复查补锁（2027-01-01）：pin 副本路径 per-label 后缀锚（r9 M-6 修复本体，
  回退共享路径曾 0 红）；盘前 plist 排程语义锁（Q-20261230-02 拍板值
  Weekday 1-5×08:00，Minute 0→35 全回退曾 0 红）；钉档常量结构锚（M-11 作废后
  的等价承接，只锁在场不锁具体值）；pin js dst=symlink→src 拒绝（r9 复查 M-1
  realpath 统一的行为锁，修复前 rc=0 原地覆写 src）
"""

from __future__ import annotations

import json
import plistlib
import shutil
import subprocess
import sys
import tempfile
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

    def test_premarket_schedule_is_weekday_8am(self) -> None:
        # r9 复查 M-3（席B）：排程零锁——premarket 五档 Minute 0→35 全回退曾
        # 0 红（08:00=+35 分钟对冲本地 30B 串行队列时延的拍板值，Q-20261230-02；
        # 回 35 分即回到时延敏感窗）。plistlib 纯解析不依赖 plutil（全平台可跑，
        # 无 skip）：StartCalendarInterval 必须恰为 Weekday 1-5 × Hour 8 × Minute 0
        plist = PLIST_DIR / "ai.workspace-hub.premarket-report.plist"
        with plist.open("rb") as fh:
            data = plistlib.load(fh)
        slots = data["StartCalendarInterval"]
        self.assertIsInstance(slots, list, "盘前档排程应为 StartCalendarInterval 数组")
        got = sorted((s["Weekday"], s["Hour"], s["Minute"]) for s in slots)
        self.assertEqual(
            got, [(d, 8, 0) for d in (1, 2, 3, 4, 5)],
            "盘前档排程漂移（拍板=Weekday 1-5 × 08:00，Q-20261230-02）")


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


class WrapperBehaviorAnchorTests(unittest.TestCase):
    """r9 M-7/M-10：run_zcode_prompt.sh 行为面文本锁——这两行是并发闭合与生产
    验证的承重改动，删除=行为静默回退且无红信号（契约网此前只锁静态引用锚）。"""

    def test_term_trap_reaps_child_with_wait(self) -> None:
        # r9 M-7（席B M-1）：r8 M-1 修根行——TERM/INT trap `kill` 后 `wait` 收割
        # 子进程再 exit，闭合并发重入窗（旧版无 wait 时锁随 EXIT trap 在子进程退出
        # 延迟内已消失，同 label 新触发可拿锁并发重入）。删 wait 曾 0 红（仅靠 r8
        # 手工替身探针验证过）；本锁钉住 trap 内 kill+wait 配对（:149 主流程的
        # 单独 wait 不匹配本子串，锁的是 trap 内那一处）。
        wrapper = (CRON_DIR / "run_zcode_prompt.sh").read_text(encoding="utf-8")
        self.assertIn('kill "$CHILD_PID" 2>/dev/null; wait "$CHILD_PID" 2>/dev/null',
                      wrapper)

    def test_model_face_logged_in_run_banner(self) -> None:
        # r9 M-10（席B M-6）：wrapper 启动 banner 的 model=${MODEL_FACE} 是 f2f1830
        # 生产首验的观测面（launchd-*.out 日志行 model=…(pin,level=…)）——删除=生产
        # 验证路径静默消失（无法从日志确认本档实际走的模型面）。删/回退曾 0 红。
        wrapper = (CRON_DIR / "run_zcode_prompt.sh").read_text(encoding="utf-8")
        self.assertIn("model=${MODEL_FACE}", wrapper)

    def test_pin_copy_path_carries_label_suffix(self) -> None:
        # r9 复查 M-2（席A≡席B，协调者复现）：M-6 修复本体零回归锁——副本路径
        # per-label 后缀（provider_config.cron.$LABEL.json）消除跨 label 并发
        # 后写者胜竞态；回退共享路径 provider_config.cron.json 曾 15 发 0 红。
        # >=2 钉住读写两处调用点（:94 写 / :96 export），容忍未来合法新增。
        wrapper = (CRON_DIR / "run_zcode_prompt.sh").read_text(encoding="utf-8")
        self.assertGreaterEqual(
            wrapper.count("provider_config.cron.$LABEL.json"), 2,
            "pin 副本路径 per-label 后缀丢失（M-6 竞态修复回退）")

    def test_model_pin_constants_present_and_pin_flag_bounded(self) -> None:
        # r9 复查 M-4（席A≡席B，结构锚裁决）：M-11 作废后模型面决策的唯一承载
        # =常量四行，整段删除曾 0 红（V12/v4 实证）。本锁只锁「结构在场」——
        # 三常量非空赋值 + CRON_MODEL_PIN∈{0,1}；不锁具体模型值（改档=常态拍板
        # 操作，值锚与拍板节奏冲突；Q-20261231-04 处置回执留痕）。
        wrapper = (CRON_DIR / "run_zcode_prompt.sh").read_text(encoding="utf-8")
        for key in ("CRON_MODEL_PROVIDER", "CRON_MODEL_ID", "CRON_MODEL_LEVEL"):
            self.assertRegex(
                wrapper, rf'(?m)^{key}="[^"]+"$',
                msg=f"{key} 常量缺失或空值（模型面结构锚）")
        self.assertRegex(
            wrapper, r'(?m)^CRON_MODEL_PIN=[01]([ \t]*(#.*)?)$',
            msg="CRON_MODEL_PIN 缺失或非 0/1（承重开关结构锚）")


class PinModelJsBehaviorTests(unittest.TestCase):
    """r9 M-5/M-8：pin_cron_model.js 行为面测试（node subprocess + 夹具信封）。
    node --check 只锁语法；providerId 校验（M-8）与 dst 守卫（M-5）是手用风险的
    显式拦截，删之 0 红。本 class 实跑钉档脚本断言退出码与副作用。"""

    def _envelope(self, tmp: str) -> Path:
        src = Path(tmp) / "provider_config.json"
        src.write_text(json.dumps({
            "schemaVersion": 1,
            "config": {"providerOrder": ["new-provider-2", "other-provider"]},
        }), encoding="utf-8")
        return src

    def _run(self, src: Path, dst: Path, provider: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [shutil.which("node"), str(CRON_DIR / "pin_cron_model.js"),
             str(src), str(dst), provider, "some-model", "high"],
            capture_output=True, text=True)

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_provider_not_in_order(self) -> None:
        # r9 M-8（席B M-3）：providerId 不在 providerOrder → exit 5、不写 dst
        # （钉空 provider=静默无效钉档，f2f1830 自述要显式拦；删校验 g3 曾 0 红）
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            dst = Path(tmp) / "provider_config.cron.json"
            proc = self._run(src, dst, "bogus-provider")
            self.assertEqual(proc.returncode, 5, proc.stderr)
            self.assertIn("providerOrder", proc.stderr)
            self.assertFalse(dst.exists(), "拒绝路径不应写 dst")

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_dst_same_as_src(self) -> None:
        # r9 M-5：dst===src → exit 7（拒绝原地覆写宿主 config；手用传两遍同路径
        # 曾令宿主 config 被原地注入覆写）
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            proc = self._run(src, src, "new-provider-2")
            self.assertEqual(proc.returncode, 7, proc.stderr)

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_dst_symlink_to_src(self) -> None:
        # r9 复查 M-1 形态②（席A，协调者复现）：dst 为指向 src 的 symlink——
        # 修复前字串比较放行（dstAbs≠srcAbs）、writeFileSync 跟随 symlink
        # 原地覆写 src=宿主 config 被注入。realpath 统一后 dstReal===srcReal
        # → exit 7 且 src 原文不动。/tmp→/private/tmp 前缀形态（形态①）由
        # dirname realpath 同堵，加 tmp 前缀腿一并断言。
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            dst = Path(tmp) / "dst_link.json"
            dst.symlink_to(src)
            before = src.read_text(encoding="utf-8")
            proc = self._run(src, dst, "new-provider-2")
            self.assertEqual(proc.returncode, 7, proc.stderr)
            self.assertEqual(
                src.read_text(encoding="utf-8"), before,
                "拒绝路径不得经由 symlink 改写 src")

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_dst_symlinked_dir_into_repo(self) -> None:
        # r9 复查 M-1 形态①（席A）：dst 经 symlink 化的祖先目录指进仓内——
        # 修复前 repoRoot 用 __dirname realpath 而 dst 只 lexical resolve，
        # 词法前缀不命中即放行（沙箱实案=/tmp→/private/tmp 前缀差异下 dst
        # 指仓内 rc=0 写入成功）；macOS 下 TemporaryDirectory 本身就在
        # /var→/private/var symlink 链上，本测通用复现同一形态。修根后 dst
        # 不存在腿对 dirname realpath，与 repoRoot 同口径 → exit 7 不落盘。
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            repo_link = Path(tmp) / "repo_link"
            repo_link.symlink_to(REPO_ROOT, target_is_directory=True)
            dst = repo_link / "should_not_be_written_by_test.json"
            proc = self._run(src, dst, "new-provider-2")
            self.assertEqual(proc.returncode, 7, proc.stderr)
            self.assertFalse(
                (REPO_ROOT / "should_not_be_written_by_test.json").exists(),
                "symlink 化 dst 不得穿透写入仓内")

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_dst_symlink_alt_case_spelling(self) -> None:
        # r9 复查 M-1 形态③（协调者本机实证，2027-01-02）：大小写不敏感卷上
        # symlink 目标串的大小写拼法可与 realpath 规范形不同（本机实证
        # /Users/berton/github vs /Users/berton/Github）——字串前缀比对漏判、
        # dev+ino 祖先链比对双免疫。改写拼法仅在大小写不敏感卷上仍指向同一
        # 目录：不指向同目录（大小写敏感卷）则形态不存在，skip。
        parts = REPO_ROOT.parts
        swapped = Path(
            parts[0], *[p[:-1] + p[-1].swapcase() for p in parts[1:] if p])
        if not swapped.exists():
            self.skipTest("大小写敏感卷：改写拼法不构成同目录，形态不适用")
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            link = Path(tmp) / "repo_altcase"
            link.symlink_to(swapped, target_is_directory=True)
            dst = link / "should_not_be_written_by_test.json"
            proc = self._run(src, dst, "new-provider-2")
            self.assertEqual(proc.returncode, 7, proc.stderr)
            self.assertFalse(
                (REPO_ROOT / "should_not_be_written_by_test.json").exists(),
                "改写拼法 symlink 不得穿透写入仓内")

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_rejects_dst_inside_repo(self) -> None:
        # r9 M-5：dst 位于仓内 → exit 7（副本含明文 apiKey 严禁入仓；硬约束头注 :14）
        candidate = REPO_ROOT / "should_not_be_written_by_test.json"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                src = self._envelope(tmp)
                proc = self._run(src, candidate, "new-provider-2")
                self.assertEqual(proc.returncode, 7, proc.stderr)
        finally:
            candidate.unlink(missing_ok=True)
        self.assertFalse(candidate.exists())

    @unittest.skipUnless(shutil.which("node"), "缺 node：跳过")
    def test_accepts_valid_provider_and_writes_dst(self) -> None:
        # 正路径：合法 providerId → exit 0、写 dst、注入 defaultModelSelection
        with tempfile.TemporaryDirectory() as tmp:
            src = self._envelope(tmp)
            dst = Path(tmp) / "provider_config.cron.json"
            proc = self._run(src, dst, "new-provider-2")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(dst.exists())
            doc = json.loads(dst.read_text(encoding="utf-8"))
            sel = doc["config"]["defaultModelSelection"]
            self.assertEqual(sel["providerId"], "new-provider-2")
            self.assertEqual(sel["modelId"], "some-model")
            self.assertEqual(sel["options"]["reasoningLevel"], "high")


if __name__ == "__main__":
    unittest.main()
