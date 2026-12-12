"""评审基建测试（tools/review-infra）：禁网护栏两形态、guarded.sh 包装、沙箱脚本语法与夹具实搭。

首案背景：评审护栏与沙箱脚本 2026-12-05 前每次评审落 /tmp、靠记忆续接，解释器约束没有固化位
（2026-12-05 max 评审 D4 入仓）。这里复用 selfcheck.py 的检查函数逐项断言；
护栏只在子进程里加载，本测试进程不受影响。变异验证见 2026-12-05 评审处置回填
（检测器 LEAK 路径 / 护栏抛错类型 / 密钥跳过被删 / 变量未加花括号，四类均须变红）。
"""

from __future__ import annotations

import ast
import contextlib
import importlib.util
import io
import ipaddress
import os
import re
import subprocess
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

    def test_selftest_probes_stay_in_reserved_ranges(self) -> None:
        """自检探针地址必须是不可路由的保留段（2026-12-10 协调者实案：跑「恒豁免」变异把护栏放倒后，
        旧探针里的真实公网 IP 被真连）。护栏一失守自检就是外联源——guard_selftest.py 代码串里出现
        保留段以外的 IP、HOST_* 不是 .invalid、或带生产域名，这发即红（docstring 里的事故叙述不计）。"""
        tree = ast.parse((INFRA / "guard_selftest.py").read_text(encoding="utf-8"))
        docstrings = {id(node.value) for node in ast.walk(tree)
                      if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)}
        strings = [node.value for node in ast.walk(tree)
                   if isinstance(node, ast.Constant) and isinstance(node.value, str)
                   and id(node) not in docstrings]
        reserved = [ipaddress.ip_network(n) for n in ("192.0.2.0/24", "198.51.100.0/24", "203.0.113.0/24")]

        def public_ips(text: str) -> list[str]:
            found = []
            for lit in re.findall(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", text):
                ip = ipaddress.ip_address(lit)
                if not (ip.is_loopback or ip.is_unspecified) and not any(ip in net for net in reserved):
                    found.append(lit)
            return found

        hosts = {target.id: node.value.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                 for target in node.targets if isinstance(target, ast.Name) and target.id.startswith("HOST_")}
        self.assertEqual(len(hosts), 3, hosts)  # 阳性对照=确有探针常量可查，防空集通过
        for name, host in hosts.items():
            self.assertTrue(host.endswith(".invalid"), (name, host))
        self.assertEqual([(s, public_ips(s)) for s in strings if public_ips(s)], [])
        self.assertEqual([s for s in strings if "eastmoney" in s or "feishu" in s], [])
        # r4 A-M5：逃逸形态补锁——真实域名放进非 HOST_ 前缀常量、IPv6 字面量，同样不得出现。
        # 域名按 TLD 形态全串扫（.invalid 不在表里=探针常量不误伤）；IPv6 只认可解析且非保留/环回/链路本地/私有的
        # 全球单播字面量（时间串「18:25:00」之类解析失败不误伤）。
        domain_like = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]*[a-zA-Z0-9])?\.(?:com|cn|net|org|io|dev|co|me|sh|jp|hk)\b")
        self.assertEqual([s for s in strings if domain_like.search(s)], [])
        self.assertTrue(domain_like.search("push2.eastmoney.com"))       # 阳性对照：形态确实会中
        self.assertFalse(domain_like.search("probe.guard.invalid"))      # .invalid 探针不误伤

        def public_ips6(text: str) -> list[str]:
            found = []
            for lit in re.findall(r"(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}", text):
                try:
                    ip = ipaddress.ip_address(lit)
                except ValueError:
                    continue
                if not (ip.is_loopback or ip.is_unspecified or ip.is_reserved or ip.is_link_local
                        or ip.is_multicast or ip.is_private):
                    found.append(lit)
            return found

        self.assertEqual([(s, public_ips6(s)) for s in strings if public_ips6(s)], [])
        self.assertEqual(public_ips6("2606:4700:4700::1111"), ["2606:4700:4700::1111"])   # 阳性对照
        self.assertEqual(public_ips6("::1 :: 2001:db8::1 fe80::1"), [])
        # 判定逻辑自身的阳性对照：已知公网地址与生产域名确实会被抓
        self.assertEqual(public_ips("8.8.8.8 223.5.5.5"), ["8.8.8.8", "223.5.5.5"])
        self.assertEqual(public_ips("192.0.2.1 127.0.0.1 0.0.0.0"), [])
        self.assertIn("eastmoney", "push2.eastmoney.com")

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


class GuardDisguiseTests(unittest.TestCase):
    def test_guard_blocks_hostname_prefix_disguise(self) -> None:
        """I-6：127.evil.invalid（代表 127.evil.com 这类前缀伪装主机）不得借 startswith('127.') 过闸
        （子进程实跑，主进程不受护栏影响）。探针用 RFC 2606 保留域名：护栏若失守也查不到真实主机。"""
        probe = (
            "import socket\n"
            "try:\n"
            "    socket.getaddrinfo('127.evil.invalid', 443)\n"
            "except OSError as exc:\n"
            "    print('DISGUISE_BLOCKED' if 'REVIEW_NONET' in str(exc) else 'WRONG_EXC')\n"
            "else:\n"
            "    print('DISGUISE_LEAKED')\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "probe_disguise.py"
            script.write_text(probe, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(script)],
                env={**os.environ, "PYTHONPATH": str(INFRA / "guard"),
                     "REVIEW_NONET_LOG": str(Path(tmp) / "nonet.log"),
                     "PYTHONDONTWRITEBYTECODE": "1"},
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("DISGUISE_BLOCKED", proc.stdout, proc.stdout + proc.stderr)
        self.assertNotIn("DISGUISE_LEAKED", proc.stdout)


class VerdictTests(unittest.TestCase):
    def test_skip_verdict_fails_when_sandbox_available(self) -> None:
        """I-7：本机可跑（SANDBOX_AVAILABLE）时 SKIP 按 FAIL；环境真跑不了才是合法降级。"""
        with_skip = [("沙箱实搭", True, "SKIP：Windows 或缺 bash/git"),
                     ("护栏自检", True, "GUARD_SELFTEST PASS\nrc=0 …")]
        all_pass = [("护栏自检", True, "GUARD_SELFTEST PASS"), ("沙箱实搭", True, "[OK] ①")]
        self.assertTrue(SC._verdict(all_pass))
        if SC.SANDBOX_AVAILABLE:
            self.assertFalse(SC._verdict(with_skip))
        else:
            self.assertTrue(SC._verdict(with_skip))

    def test_skip_marker_requires_leading_match(self) -> None:
        """复查 r2 M-6：SKIP 判据=startswith——文案中途含 SKIP 字样不算跳过（旧子串行为误判 FAIL）。"""
        mentions_skip = [("护栏自检", True, "GUARD_SELFTEST PASS（未触发 SKIP 降级）")]
        self.assertTrue(SC._verdict(mentions_skip))


if __name__ == "__main__":
    unittest.main()
