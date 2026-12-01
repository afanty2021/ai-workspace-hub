"""冻结日期扫描 + 冻结插件的锁（2026-11-30 max 评审 A-I4/A-M14 修根）。

背景：freeze_date_sweep.py（周检 cron）的子进程原无超时——_freeze_date_plugin
在某文件集上首次 import pandas 永久挂起且零输出（E1 实验：受评 8 文件在 00:00/
09:00 两档均 >300s），周检会静默挂死；文档列出的定向用法（--targets 受评文件）
必挂。修根=插件在假类替换前预导入 C 扩展重包（_PREIMPORT）+ sweep 每档子进程
超时（FREEZE_SWEEP_TIMEOUT，默认 900s，超时按 rc=124 记红点名「挂起」）+
FakeDate.fromtimestamp 修 3.11 单参签名（原调用即 TypeError）+ 金丝雀入仓。

锁五件事：
① 插件预导入回归：最小「测试函数内首次 import pandas」夹具在插件下必须秒过。
   对照已验（2026-11-30）：同一夹具在 HEAD 旧插件下 20s 超时仍挂——本例不是摆设。
② 插件自证：FREEZE_ISO 时刻即 datetime.now()/date.today()，函数内局部 import
   与 datetime 模块属性两条路同样冻结（全局一致版语义）；入仓金丝雀
   tests/test_freeze_canary.py（B 席 E4/E5 口诀 a~k）在「冻结」「冻结+跨午夜
   步进」两模式下全绿。
③ sweep 超时→rc=124 且 main 记红点名「挂起」；空/负 --offsets fail-loud
   （2026-11-30 评审 B 席 Z 族：`--offsets` 空原得零档循环→「全部冻结档绿」假绿）。
④ main 编排：任一档非零→exit 1、全绿→exit 0、--control 前置今天对照档；
   run_frozen 透传契约（FREEZE_ISO/PYTHONPATH/插件旗标，插件没装上=真钟空转）；
   红项含金丝雀时输出行点名「先修插件」（分诊方向与炸弹相反）。
⑤ 文档↔代码同步：超时秒数、调参入口、「不改仓内 git 跟踪文件」口径在使用说明里。
"""
from __future__ import annotations

import io
import os
import subprocess
import sys
import textwrap
import time
from contextlib import redirect_stderr
from datetime import date, timedelta
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "system" / "scripts"))
import freeze_date_sweep as sweep  # noqa: E402

PLUGIN_DIR = REPO_ROOT / "system" / "scripts"
FREEZE = "2026-12-31T09:00:00"
CANARY = REPO_ROOT / "tests" / "test_freeze_canary.py"

LAZY_PANDAS_TEST = textwrap.dedent('''
    from datetime import datetime


    def test_lazy_pandas_import_under_freeze():
        import pandas  # noqa: F401 — 替换后首次 import C 扩展重包（A-I4 挂起点）
        assert datetime.now().year == 2026
        assert pandas.Timestamp("2026-12-31").year == 2026
''')

FROZEN_CLOCK_TEST = textwrap.dedent('''
    from datetime import date, datetime


    def test_frozen_clock():
        assert datetime.now() == datetime(2026, 12, 31, 9, 0, 0)
        assert date.today() == date(2026, 12, 31)
        from datetime import datetime as local_dt  # 函数内局部 import 同样冻结
        assert local_dt.now().hour == 9
        import datetime as mod                   # datetime 模块属性同样冻结
        assert mod.date.today().month == 12
''')

HANG_TEST = "import time\n\n\ndef test_hang():\n    time.sleep(30)\n"


def _run_plugin_pytest(test_file: Path, timeout: float = 120.0, **extra_env
                       ) -> subprocess.CompletedProcess:
    env = dict(os.environ, FREEZE_ISO=FREEZE, PYTHONPATH=str(PLUGIN_DIR),
               PYTHONDONTWRITEBYTECODE="1", **extra_env)
    cmd = [sys.executable, "-m", "pytest", str(test_file), "-q",
           "-p", "no:cacheprovider", "-p", "_freeze_date_plugin", "--tb=line"]
    return subprocess.run(cmd, cwd=REPO_ROOT, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


class TestFreezePlugin:
    def test_lazy_pandas_import_under_freeze_completes(self, tmp_path):
        # ① A-I4 回归：假类替换（abc.register 最内帧 C 层 _abc_register 不返回）
        # 后首次 import pandas 永久挂起且零输出。预导入在 pytest_collection_finish
        # 替换前把 C 扩展重包拉进 sys.modules，替换后的 import 全是 no-op。
        f = tmp_path / "test_lazy_pandas.py"
        f.write_text(LAZY_PANDAS_TEST, encoding="utf-8")
        res = _run_plugin_pytest(f, timeout=120)
        assert res.returncode == 0, res.stdout + res.stderr
        assert "1 passed" in res.stdout

    def test_plugin_freezes_wall_clock(self, tmp_path):
        # ② 插件自证：三条取钟路径（模块属性绑定 / 函数内局部 import /
        #    datetime 模块属性）读到的都是 FREEZE_ISO——漏任何一条=「测试侧冻结、
        #    脚本侧真钟」的不一致扫描
        f = tmp_path / "test_frozen_clock.py"
        f.write_text(FROZEN_CLOCK_TEST, encoding="utf-8")
        res = _run_plugin_pytest(f, timeout=120)
        assert res.returncode == 0, res.stdout + res.stderr
        assert "patched_bindings=" in res.stdout

    @pytest.mark.parametrize("flip", [{}, {"FREEZE_FLIP_AFTER": "2",
                                          "FREEZE_FLIP_TO": "2027-01-01T00:00:00"}],
                             ids=["freeze", "freeze+flip"])
    def test_canary_all_green(self, flip):
        # ② 入仓金丝雀（B 席 E4/E5 口诀 a~k）：冻结与跨午夜步进两模式全绿。
        #    修根前红两处——g（FakeDate.fromtimestamp 3.11 单参签名，A-M14）；
        #    f 在 FLIP 下红是口诀自身读两次钟的假红，入仓版改读一次
        res = _run_plugin_pytest(CANARY, timeout=120, **flip)
        assert res.returncode == 0, res.stdout + res.stderr
        assert "11 passed" in res.stdout

    def test_canary_skipped_without_freeze_env(self, monkeypatch):
        # 普通套件里金丝雀整体 skip（不靠 FREEZE_ISO 之外的旗标）；skip 数=11
        monkeypatch.delenv("FREEZE_ISO", raising=False)
        res = subprocess.run(
            [sys.executable, "-m", "pytest", str(CANARY), "-q",
             "-p", "no:cacheprovider"], cwd=REPO_ROOT, env=dict(os.environ),
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=120)
        assert res.returncode == 0, res.stdout + res.stderr
        assert "11 skipped" in res.stdout


class TestFreezeSweep:
    def test_hanging_target_times_out_as_rc_124_and_main_goes_red(
            self, tmp_path, monkeypatch, capsys):
        # ③ 挂起即失败：真子进程挂 30s，3s 超时→rc=124 且点名「挂起」；main 把
        #    这一档记红 exit 1（原 subprocess.run 无超时=周检静默挂死）
        f = tmp_path / "test_hang.py"
        f.write_text(HANG_TEST, encoding="utf-8")
        t0 = time.monotonic()
        rc, line = sweep.run_frozen(1, [str(f)], timeout=3)
        assert time.monotonic() - t0 < 20, "超时未生效（子进程未被杀）"
        assert rc == sweep.HANG_RC == 124
        assert "TIMEOUT" in line and "挂起" in line
        monkeypatch.setattr(sweep, "run_frozen",
                            lambda offset, targets, timeout=None: (rc, line))
        assert sweep.main(["--offsets", "1", "--targets", str(f)]) == 1
        out = capsys.readouterr().out
        assert "红 1 档" in out and "挂起" in out

    def test_run_frozen_wires_freeze_env_and_plugin(self, monkeypatch):
        # ④ 透传契约：FREEZE_ISO=今天+offset T09:00:00、PYTHONPATH 含插件目录、
        #    命令行带 -p _freeze_date_plugin 与 -p no:cacheprovider（缓存写回
        #    会改仓内跟踪文件，D-M5 措辞勘正的依据）；cwd=仓库根
        captured: dict = {}

        def fake_run(cmd, **kwargs):
            captured.update(cmd=cmd, env=kwargs["env"], cwd=kwargs["cwd"])
            return subprocess.CompletedProcess(cmd, 0, stdout="3 passed in 0.01s\n",
                                               stderr="")

        monkeypatch.setattr(sweep.subprocess, "run", fake_run)
        rc, line = sweep.run_frozen(30, ["tests/x.py"])
        assert rc == 0 and "3 passed" in line
        expected = (date.today() + timedelta(days=30)).isoformat() + "T09:00:00"
        assert captured["env"]["FREEZE_ISO"] == expected
        assert str(PLUGIN_DIR) in captured["env"]["PYTHONPATH"].split(os.pathsep)
        assert "_freeze_date_plugin" in captured["cmd"]
        assert "no:cacheprovider" in captured["cmd"]
        assert captured["cwd"] == REPO_ROOT

    def test_run_frozen_names_canary_when_plugin_itself_is_red(self, monkeypatch):
        # ④ 分诊方向：红项含金丝雀=插件自身故障，输出行点名「先修插件」；
        #    普通炸弹红不点名
        monkeypatch.setattr(sweep.subprocess, "run", lambda cmd, **kw:
                            subprocess.CompletedProcess(
                                cmd, 1, stdout="FAILED tests/test_freeze_canary.py::"
                                               "test_a_date_today_frozen\n1 failed\n",
                                stderr=""))
        _, line = sweep.run_frozen(1, ["tests"])
        assert "金丝雀" in line and "先修 _freeze_date_plugin" in line
        monkeypatch.setattr(sweep.subprocess, "run", lambda cmd, **kw:
                            subprocess.CompletedProcess(
                                cmd, 1, stdout="FAILED tests/test_x.py::test_bomb\n",
                                stderr=""))
        _, line = sweep.run_frozen(1, ["tests"])
        assert "金丝雀" not in line

    def test_main_green_and_control_offset_first(self, monkeypatch, capsys):
        seen: list = []

        def fake(offset, targets, timeout=None):
            seen.append((offset, list(targets)))
            return 0, f"+{offset:>3}d ok"

        monkeypatch.setattr(sweep, "run_frozen", fake)
        assert sweep.main(["--offsets", "30", "90", "--targets", "tests/a.py"]) == 0
        assert seen == [(30, ["tests/a.py"]), (90, ["tests/a.py"])]
        assert "全部冻结档绿" in capsys.readouterr().out
        seen.clear()
        assert sweep.main(["--offsets", "30", "--control"]) == 0
        assert [o for o, _ in seen] == [0, 30]   # 今天对照档在前（插件自证）

    def test_main_red_lists_failing_offsets(self, monkeypatch, capsys):
        monkeypatch.setattr(sweep, "run_frozen",
                            lambda offset, targets, timeout=None:
                            (1 if offset == 90 else 0, f"+{offset}d ({offset})"))
        assert sweep.main(["--offsets", "30", "90"]) == 1
        out = capsys.readouterr().out
        assert "红 1 档" in out
        red_section = out.split("红 1 档")[1]
        assert "+90d" in red_section and "+30d" not in red_section

    @pytest.mark.parametrize("argv", [["--offsets"], ["--offsets", "0"],
                                      ["--offsets", "-5"]])
    def test_empty_or_non_positive_offsets_fail_loud(self, argv):
        # ③ B 席 Z 族：`--offsets` 空→零档循环报「全部冻结档绿」假绿；0/负数
        #    =今天或回看过去，不是前瞻巡检面。三者 argparse error（exit 2）
        with redirect_stderr(io.StringIO()), pytest.raises(SystemExit) as cm:
            sweep.main(argv)
        assert cm.value.code == 2

    def test_docstring_documents_timeout_and_env_knob(self):
        # ⑤ 文档↔代码同步：超时秒数、调参入口、金丝雀分诊句在使用说明里（cron
        #    维护者按文档排障）；D-M5 勘正后的口径「不改仓内 git 跟踪文件」在位
        #    （gitignored 数据/状态文件按各测试自身行为可能被写——「只读」说过头）
        doc = sweep.__doc__ or ""
        assert "FREEZE_SWEEP_TIMEOUT" in doc and "rc=124" in doc
        assert "不改仓内 git 跟踪文件" in doc
        assert "test_freeze_canary" in doc
