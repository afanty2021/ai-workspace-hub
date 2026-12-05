"""评审基建测试（tools/review-infra）：禁网护栏两形态、guarded.sh 包装、沙箱脚本语法与夹具实搭。

首案背景：评审护栏与沙箱脚本 2026-12-05 前每次评审落 /tmp、靠记忆续接，解释器约束没有固化位
（2026-12-05 max 评审 D4 入仓）。这里复用 selfcheck.py 的检查函数逐项断言；
护栏只在子进程里加载，本测试进程不受影响。变异验证见 2026-12-05 评审处置回填
（检测器 LEAK 路径 / 护栏抛错类型 / 密钥跳过被删 / 变量未加花括号，四类均须变红）。
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import sys
import tempfile
import unittest
from pathlib import Path

from _test_paths import REPO_ROOT

INFRA = REPO_ROOT / "tools" / "review-infra"

_SPEC = importlib.util.spec_from_file_location("review_infra_selfcheck", INFRA / "selfcheck.py")
assert _SPEC and _SPEC.loader
SC = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(SC)


class GuardTests(unittest.TestCase):
    def test_guard_blocks_external_and_allows_loopback(self) -> None:
        """带护栏：六个拦截面全抛 REVIEW_NONET、回环与 AF_UNIX 放行、nonet.log 留痕。"""
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = SC.check_guard(sys.executable, Path(tmp))
        self.assertTrue(ok, detail)

    def test_guard_missing_aborts_before_any_network_attempt(self) -> None:
        """不带护栏：guard_selftest 须直接 exit 2，不得出现任何拦截/泄漏尝试，也不得落日志。"""
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = SC.check_guard_missing(sys.executable, Path(tmp))
        self.assertTrue(ok, detail)


@unittest.skipUnless(SC.SANDBOX_AVAILABLE, "Windows 或缺 bash/git：沙箱项跳过")
class SandboxTests(unittest.TestCase):
    def test_guarded_sh_wraps_command_with_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = SC.check_guarded_sh(sys.executable, Path(tmp))
        self.assertTrue(ok, detail)

    def test_shell_scripts_pass_bash_n(self) -> None:
        ok, detail = SC.check_syntax()
        self.assertTrue(ok, detail)

    def test_sandbox_build_from_fixture(self) -> None:
        """夹具仓实搭：叠加到位、密钥零外泄（含未忽略的 yaml）、合并不嵌套、必检清单、
        --overlay-dirty 开/关、目标已存在拒建、缺必检文件报红、提交不存在、未知参数。"""
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = SC.check_sandbox(Path(tmp))
        self.assertTrue(ok, detail)

    def test_selfcheck_main_passes(self) -> None:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            rc = SC.main([])
        self.assertEqual(rc, 0, buffer.getvalue())


if __name__ == "__main__":
    unittest.main()
