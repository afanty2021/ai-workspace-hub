# tests/test_check_commit_health.py
"""逐提交健康检查脚本的锁（2026-11-26 max 评审 r5 I-6）。

背景：按关注点事后拆分的提交没有逐笔验证过，2026-11-25 五笔里四笔 freshness 红、只有 HEAD 绿。
锁三件事：
① 结果解析：pytest / ruff 摘要;
② 编排：区间内任一笔红则 exit 1，全绿 exit 0，空区间不报错;
③ 真实链路：临时 git 仓库里「绿提交 + 红提交」，detached worktree 检出后确实能区分。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "system" / "scripts"))
import check_commit_health as cch  # noqa: E402


def test_pytest_and_ruff_summaries():
    assert cch.pytest_summary("noise\n1 failed, 7 passed in 0.08s\n") == "1 failed, 7 passed in 0.08s"
    assert cch.pytest_summary("") == "(无输出)"
    assert cch.ruff_summary(0, "All checks passed!") == "0 错"
    assert cch.ruff_summary(1, "Found 2 errors.\n") == "2 错"
    assert cch.ruff_summary(1, "[*] 6 fixable with the `--fix` option") == "rc=1"  # 无 Found 行时兜底为 rc


def _make_default_test_files(root: Path) -> None:
    # B-I6：main 现校验 --tests/缺省档路径在当前树存在（fake repo 也要造出这几份）
    for t in cch.DEFAULT_TESTS:
        p = root / t
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("# placeholder\n", encoding="utf-8")


def test_main_exit_code_follows_worst_commit(tmp_path, monkeypatch, capsys):
    _make_default_test_files(tmp_path)
    monkeypatch.setattr(cch, "resolve_pytest_python", lambda explicit=None: (sys.executable, "测试桩"))
    monkeypatch.setattr(cch, "list_commits",
                        lambda repo, base, head: [("aaa0001", "feat: a"), ("bbb0002", "fix: b"), ("ccc0003", "docs: c")])
    fake = {"aaa0001": {"pytest": "8 passed in 0.05s", "ruff": "—", "ok": True},
            "bbb0002": {"pytest": "1 failed, 7 passed in 0.08s", "ruff": "—", "ok": False},
            "ccc0003": {"pytest": "8 passed in 0.05s", "ruff": "—", "ok": True}}
    monkeypatch.setattr(cch, "check_commit", lambda sha, repo, tests, ruff=False, python=None: fake[sha])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~3"]) == 1
    out = capsys.readouterr().out
    assert "红 1 笔：bbb0002" in out and "红    fix: b" in out

    fake["bbb0002"] = {"pytest": "8 passed in 0.05s", "ruff": "—", "ok": True}
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~3"]) == 0
    assert "红 0 笔" in capsys.readouterr().out


def test_main_empty_range_is_not_an_error(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(cch, "list_commits", lambda repo, base, head: [])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~3"]) == 0
    assert "没有提交" in capsys.readouterr().out


def test_main_empty_default_range_warns_and_exits_nonzero(tmp_path, monkeypatch, capsys):
    # I-5（2026-11-26 max 评审）：全部推送后缺省区间为空，静默 exit 0 = 假合规路径。
    # 未给 --base 且区间空 → 非零退出 + 提示；--allow-empty 或显式 --base 放行。
    monkeypatch.setattr(cch, "list_commits", lambda repo, base, head: [])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    monkeypatch.setattr(cch, "default_base", lambda repo: "origin/main")

    assert cch.main(["--repo", str(tmp_path)]) == 2
    cap = capsys.readouterr()
    assert "缺省区间" in cap.out and "--base" in cap.out

    assert cch.main(["--repo", str(tmp_path), "--allow-empty"]) == 0
    assert "没有提交" in capsys.readouterr().out

    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~3"]) == 0
    assert "没有提交" in capsys.readouterr().out

    # 复查 r2（席 A M-2）：`--base ""` 空串归一为未设，不得绕过缺省空区间守卫。
    assert cch.main(["--repo", str(tmp_path), "--base", ""]) == 2
    assert "缺省区间" in capsys.readouterr().out


def test_default_tests_locked_by_literals_and_exist():
    # B-I6：缺省档自身零锁（M187-M189/M27 同点）——删 registration 或 freshness
    # 条目、路径打错字，原全量绿。清单=字面量元组且逐个真实存在。
    # A-I1（2026-12-02 晚场 max 评审）：repository_contract 并入缺省档——bdcb90c
    # 模板单侧更新致契约红笔，缺省档与 --ruff 档均 9/9 假绿，只有 --full 抓得住。
    assert cch.DEFAULT_TESTS == ["tests/test_changelog_freshness.py",
                                 "tests/test_knowledge_index_consistency.py",
                                 "tests/test_registration_contract.py",
                                 "tests/test_repository_contract.py"]
    for t in cch.DEFAULT_TESTS:
        assert (REPO_ROOT / t).exists(), f"缺省档路径不存在: {t}"


def test_repository_contract_is_in_default_tests():
    # A-I1 独立锁：字面清单被整体改写时，上面那条断言会一起被改掉；这里按「契约类
    # 测试必须在缺省档」单独钉住 test_repository_contract.py（删掉它本条红）。
    assert "tests/test_repository_contract.py" in cch.DEFAULT_TESTS
    assert "tests/test_registration_contract.py" in cch.DEFAULT_TESTS


def test_missing_test_path_fails_fast(tmp_path, monkeypatch, capsys):
    # B-I6：--tests 打错字原被 check_commit 的「按存在性过滤」静默吞掉
    # （假合规路径）——main 对当前树缺失的路径非零退出。
    monkeypatch.setattr(cch, "list_commits",
                        lambda repo, base, head: [("aaa0001", "feat: a")])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    code = cch.main(["--repo", str(tmp_path), "--base", "HEAD~1",
                     "--tests", "tests/bogus_missing_test.py"])
    assert code == 2
    assert "不存在" in capsys.readouterr().err


def test_full_flag_runs_whole_tests_dir(tmp_path, monkeypatch, capsys):
    # 2026-11-30 评审 B-I6 余项：--full 档此前零锁——把 `["tests"] if args.full`
    # 改成忽略 --full（恒跑缺省档）原全量绿。锁：--full 时 check_commit 收到
    # ["tests"]；--full 与 --tests 并给时 --full 优先；tests/ 目录缺失照 fail-fast。
    seen: list = []
    monkeypatch.setattr(cch, "resolve_pytest_python", lambda explicit=None: (sys.executable, "测试桩"))
    monkeypatch.setattr(cch, "list_commits",
                        lambda repo, base, head: [("aaa0001", "feat: a")])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    monkeypatch.setattr(cch, "check_commit",
                        lambda sha, repo, tests, ruff=False, python=None: seen.append(tests) or
                        {"pytest": "9 passed in 0.05s", "ruff": "—", "ok": True})
    (tmp_path / "tests").mkdir()
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1", "--full"]) == 0
    assert seen == [["tests"]]
    assert "每笔跑：tests" in capsys.readouterr().out
    seen.clear()
    (tmp_path / "tests" / "test_x.py").write_text("# x\n", encoding="utf-8")
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1", "--full",
                     "--tests", "tests/test_x.py"]) == 0
    assert seen == [["tests"]]   # --full 优先于 --tests
    (tmp_path / "tests" / "test_x.py").unlink()
    (tmp_path / "tests").rmdir()
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1", "--full"]) == 2
    assert "不存在" in capsys.readouterr().err


def test_check_commit_distinguishes_green_and_red_commits_in_a_real_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    git("add", "README.md")
    git("commit", "-q", "-m", "chore: seed")
    (repo / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    git("add", "test_ok.py")
    git("commit", "-q", "-m", "feat: green")
    green = cch._git(repo, "rev-parse", "--short", "HEAD")
    (repo / "test_bad.py").write_text("def test_bad():\n    assert 1 + 1 == 3\n", encoding="utf-8")
    git("add", "test_bad.py")
    git("commit", "-q", "-m", "fix: red")
    red = cch._git(repo, "rev-parse", "--short", "HEAD")

    assert [sha for sha, _ in cch.list_commits(repo, "HEAD~2", "HEAD")] == [green, red]
    ok = cch.check_commit(green, repo, ["test_ok.py"])
    bad = cch.check_commit(red, repo, ["test_bad.py"])
    assert ok["ok"] is True and "1 passed" in ok["pytest"]
    assert bad["ok"] is False and "1 failed" in bad["pytest"]
    # worktree 已清理：仓库里只剩主工作树
    assert subprocess.run(["git", "worktree", "list"], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.count("\n") == 1


# —— 解释器自认 + 跳过数守卫（2026-12-10：裸 python3=Homebrew 缺依赖，--full 档
# ~70 发被跳过仍报绿；用户拍板「让脚本自己认准解释器」）——

def test_pytest_cmd_takes_interpreter_as_first_element():
    # 解释器必须是 cmd[0]：逐提交检查跑在哪个解释器下由它唯一决定
    cmd = cch.pytest_cmd("/x/envs/Quant-3.11/bin/python", ["tests/test_a.py"])
    assert cmd[0] == "/x/envs/Quant-3.11/bin/python" and cmd[1:3] == ["-m", "pytest"]


def test_skipped_count_parses_pytest_summaries():
    assert cch.skipped_count("1602 passed, 47 skipped, 1 warning, 48 subtests passed in 71.06s") == 47
    assert cch.skipped_count("1674 passed, 12 skipped in 318.42s") == 12
    assert cch.skipped_count("8 passed in 0.05s") == 0
    assert cch.skipped_count("1 failed, 7 passed in 0.08s") == 0
    assert cch.skipped_count("") == 0


def test_resolve_pytest_python_explicit_validated_not_silently_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(cch, "_conda_env_candidates", lambda: [])
    good = tmp_path / "py-good"
    good.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: True)
    py, origin = cch.resolve_pytest_python(str(good))
    assert py == str(good) and "显式" in origin

    # 显式指定非法必须报错，不得静默回退 sys.executable（假合规路径）
    with pytest.raises(ValueError, match="不存在"):
        cch.resolve_pytest_python(str(tmp_path / "nope"))
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: False)
    with pytest.raises(ValueError, match="import pytest"):
        cch.resolve_pytest_python(str(good))

    # 显式 > 自动发现（席 A 变异 M3 缺口补：候选存在时显式指定仍须赢）
    cand = tmp_path / "envs" / cch.QUANT_ENV / "bin" / "python"
    cand.parent.mkdir(parents=True)
    cand.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(cch, "_conda_env_candidates", lambda: [cand])
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: True)
    py, origin = cch.resolve_pytest_python(str(good))
    assert py == str(good) and "显式" in origin


def test_resolve_pytest_python_auto_discovery_and_fallback(tmp_path, monkeypatch):
    cand = tmp_path / "envs" / cch.QUANT_ENV / "bin" / "python"
    cand.parent.mkdir(parents=True)
    cand.write_text("#!/bin/sh\n", encoding="utf-8")

    # 候选通过校验 → 采用并注明来源
    monkeypatch.setattr(cch, "_conda_env_candidates", lambda: [cand])
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: True)
    monkeypatch.setattr(sys, "executable", "/fake/caller-python")
    py, origin = cch.resolve_pytest_python(None)
    assert py == str(cand) and "自动发现" in origin

    # 候选即调用方解释器本身 → 不谎报「已切换」
    monkeypatch.setattr(sys, "executable", str(cand))
    _, origin = cch.resolve_pytest_python(None)
    assert "调用方解释器即" in origin

    # 首个候选 import pytest 失败 → 落到下一个可用候选（逐个校验，不是取第一个存在的文件）
    other = tmp_path / "envs2" / cch.QUANT_ENV / "bin" / "python"
    other.parent.mkdir(parents=True)
    other.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(sys, "executable", "/fake/caller-python")
    monkeypatch.setattr(cch, "_conda_env_candidates", lambda: [tmp_path / "nope" / "python", other])
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: Path(p) == other)
    py, origin = cch.resolve_pytest_python(None)
    assert py == str(other) and "自动发现" in origin

    # 全部候选不可用 → 回退调用方解释器（CI 等无本机 conda 环境行为与旧版一致）
    monkeypatch.setattr(cch, "_python_has_pytest", lambda p: False)
    py, origin = cch.resolve_pytest_python(None)
    assert py == "/fake/caller-python" and "回退" in origin


def test_check_commit_records_skipped_count(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (repo / "README.md").write_text("seed\n", encoding="utf-8")
    git("add", "README.md")
    git("commit", "-q", "-m", "chore: seed")

    # 真链路：check_commit 从 pytest 摘要里数出 skipped
    (repo / "test_one.py").write_text(
        "import pytest\n\n@pytest.mark.skip\ndef test_skipped():\n    assert True\n",
        encoding="utf-8")
    git("add", "test_one.py")
    git("commit", "-q", "-m", "feat: one skip")
    sha = cch._git(repo, "rev-parse", "--short", "HEAD")
    res = cch.check_commit(sha, repo, ["test_one.py"])
    assert res["skipped"] == 1 and res["ok"] is True


def test_main_flags_suspicious_skips_exit_3_with_release_valve(tmp_path, monkeypatch, capsys):
    # 跳过数守卫：绿但 skipped ≥ 20 = 解释器缺依赖的假绿，必须非零退出；
    # --allow-skips 显式放行（与 --allow-empty 同款）；红笔仍按 exit 1 优先。
    _make_default_test_files(tmp_path)
    monkeypatch.setattr(cch, "resolve_pytest_python", lambda explicit=None: (sys.executable, "测试桩"))
    monkeypatch.setattr(cch, "list_commits", lambda repo, base, head: [("aaa0001", "feat: a")])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    cases = {
        "suspect": {"pytest": "1602 passed, 47 skipped, 1 warning in 71.06s", "ruff": "—", "skipped": 47, "ok": True},
        "normal": {"pytest": "1674 passed, 12 skipped in 318.42s", "ruff": "—", "skipped": 12, "ok": True},
        "boundary20": {"pytest": "1600 passed, 20 skipped in 300s", "ruff": "—", "skipped": 20, "ok": True},
        "boundary19": {"pytest": "1600 passed, 19 skipped in 300s", "ruff": "—", "skipped": 19, "ok": True},
        "red": {"pytest": "1 failed, 1600 passed, 47 skipped in 71.06s", "ruff": "—", "skipped": 47, "ok": False},
    }
    holder = {"cur": "suspect"}
    monkeypatch.setattr(cch, "check_commit",
                        lambda sha, repo, tests, ruff=False, python=None: dict(cases[holder["cur"]]))

    holder["cur"] = "suspect"
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 3
    out = capsys.readouterr().out
    assert "[跳过异常]" in out and "--python" in out and "--allow-skips" in out and "⚠跳47" in out

    holder["cur"] = "suspect"
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1", "--allow-skips"]) == 0

    holder["cur"] = "normal"
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 0

    holder["cur"] = "boundary20"   # 恰等于阈值判可疑（锁 >=，> 会漏等值形态）
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 3
    assert "⚠跳20" in capsys.readouterr().out   # render 侧标记与守卫同阈值（席 A 变异 M4 缺口补）

    holder["cur"] = "boundary19"
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 0

    holder["cur"] = "red"          # 红笔优先：红 + 跳过异常仍是 exit 1
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~1"]) == 1
    assert "红 1 笔" in capsys.readouterr().out


def test_mixed_range_red_precedence_over_suspicious_skips(tmp_path, monkeypatch, capsys):
    # 12-10 max 评审席 A I-1：混跑形态（区间内绿可疑笔 + 红笔并存）首版 suspects 先行
    # 返回 3，把红信号降级成警告退出码——锁「红笔 exit 1 优先」在混跑下成立。
    _make_default_test_files(tmp_path)
    monkeypatch.setattr(cch, "resolve_pytest_python", lambda explicit=None: (sys.executable, "测试桩"))
    monkeypatch.setattr(cch, "list_commits",
                        lambda repo, base, head: [("aaa0001", "feat: a"), ("bbb0002", "fix: b")])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    cases = {
        "aaa0001": {"pytest": "1600 passed, 47 skipped, 1 warning in 71.06s", "ruff": "—", "skipped": 47, "ok": True},
        "bbb0002": {"pytest": "1 failed, 1599 passed in 80.02s", "ruff": "—", "skipped": 0, "ok": False},
    }
    monkeypatch.setattr(cch, "check_commit",
                        lambda sha, repo, tests, ruff=False, python=None: dict(cases[sha]))
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~2"]) == 1
    out = capsys.readouterr().out
    assert "红 1 笔：bbb0002" in out and "⚠跳47" in out
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~2", "--allow-skips"]) == 1


# —— 2026-12-10 max 评审 r3（席 B）：解释器转发链 / 报告头 / 候选顺序 / 解释器真实性 / 摘要来源 ——

def _real_repo_with_green_commit(tmp_path: Path) -> tuple[Path, str]:
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "t")
    (repo / "test_ok.py").write_text("def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8")
    git("add", "test_ok.py")
    git("commit", "-q", "-m", "feat: green")
    return repo, cch._git(repo, "rev-parse", "--short", "HEAD")


def test_main_forwards_resolved_interpreter_and_prints_it_in_header(tmp_path, monkeypatch, capsys):
    # I4：解释器转发链此前零锁——删掉 main 里 check_commit(..., python=pytest_python) 后，
    # 逐笔 pytest 静默落回调用方解释器，而报告头仍宣称解析结果。锁两头：每笔实际收到的
    # 解释器 == 解析结果（桩记录）；报告头如实打出解析结果与来源。
    _make_default_test_files(tmp_path)
    resolved = "/x/envs/Quant-3.11/bin/python"
    monkeypatch.setattr(cch, "resolve_pytest_python", lambda explicit=None: (resolved, "自动发现（测试桩）"))
    monkeypatch.setattr(cch, "list_commits",
                        lambda repo, base, head: [("aaa0001", "feat: a"), ("bbb0002", "fix: b")])
    monkeypatch.setattr(cch, "_git", lambda repo, *a: str(tmp_path))
    seen: list = []

    def fake_check(sha, repo, tests, ruff=False, python=None):
        seen.append(python)
        return {"pytest": "8 passed in 0.05s", "ruff": "—", "ok": True}

    monkeypatch.setattr(cch, "check_commit", fake_check)
    assert cch.main(["--repo", str(tmp_path), "--base", "HEAD~2", "--ruff"]) == 0
    assert seen == [resolved, resolved]
    assert f"pytest 解释器：{resolved}（自动发现（测试桩））" in capsys.readouterr().out


@pytest.mark.skipif(os.name == "nt" or shutil.which("sh") is None, reason="需要 posix shell 包装脚本")
def test_check_commit_runs_pytest_with_the_forwarded_interpreter(tmp_path):
    # I4 真链路：check_commit 落到 pytest_cmd 的第 0 个元素就是传入的解释器（桩测不出的那一跳）。
    # 传入一个会留痕的包装脚本，pytest 真跑且痕迹文件必须出现。
    repo, sha = _real_repo_with_green_commit(tmp_path)
    marker = tmp_path / "wrapper-used"
    wrapper = tmp_path / "fake-conda-python"
    wrapper.write_text(f"#!/bin/sh\ntouch '{marker}'\nexec '{sys.executable}' \"$@\"\n", encoding="utf-8")
    wrapper.chmod(0o755)
    res = cch.check_commit(sha, repo, ["test_ok.py"], python=str(wrapper))
    assert res["ok"] is True and "1 passed" in res["pytest"]
    assert marker.exists()


def test_python_has_pytest_rejects_programs_that_only_exit_zero():
    # M-B1：校验只看返回码时 `/usr/bin/true` 也算合格解释器（对任何参数 exit 0、什么都没执行），
    # 逐笔 pytest 从未运行却全绿 exit 0。须认 stdout 标记。
    true_bin = shutil.which("true")
    if not true_bin:
        pytest.skip("本机没有 true")
    assert cch._python_has_pytest(Path(true_bin)) is False
    assert cch._python_has_pytest(Path(sys.executable)) is True


def test_check_commit_reads_summary_and_skip_count_from_stdout(tmp_path, monkeypatch):
    # M-B3：摘要若取 stdout+stderr 拼接后的尾行，stderr 在摘要行后多一行（warnings 汇总等）
    # 就会把跳过数读成 0、守卫静默失效。计数行在 stdout，摘要只认 stdout。
    repo, sha = _real_repo_with_green_commit(tmp_path)
    real_run = subprocess.run

    def fake_run(cmd, *args, **kwargs):
        if isinstance(cmd, list) and "pytest" in cmd[:3]:
            return subprocess.CompletedProcess(
                cmd, 0, stdout="1600 passed, 47 skipped, 1 warning in 71.06s\n",
                stderr="warnings summary:\n  test_x.py:12 UserWarning: y\n")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(cch.subprocess, "run", fake_run)
    res = cch.check_commit(sha, repo, ["test_ok.py"])
    assert res["ok"] is True
    assert res["pytest"] == "1600 passed, 47 skipped, 1 warning in 71.06s"
    assert res["skipped"] == 47

    # stdout 全空（收集阶段就崩）才退回 stderr，摘要不至于变成「(无输出)」
    def crash_run(cmd, *args, **kwargs):
        if isinstance(cmd, list) and "pytest" in cmd[:3]:
            return subprocess.CompletedProcess(cmd, 2, stdout="", stderr="ImportError while loading conftest\n")
        return real_run(cmd, *args, **kwargs)

    monkeypatch.setattr(cch.subprocess, "run", crash_run)
    res = cch.check_commit(sha, repo, ["test_ok.py"])
    assert res["ok"] is False and res["pytest"] == "ImportError while loading conftest"


def test_conda_env_candidates_order_conda_exe_first(tmp_path, monkeypatch):
    # M-B7：候选顺序与「CONDA_EXE 推导优先」语义此前无锁。顺序=CONDA_EXE 推导位 → 常见安装位
    # （posix 布局 bin/python 在前、Windows 布局 python.exe 在后）。
    base = tmp_path / "conda-base"
    monkeypatch.setenv("CONDA_EXE", str(base / "bin" / "conda"))
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    cands = cch._conda_env_candidates()
    resolved_base = (base / "bin" / "conda").resolve().parents[1]
    assert cands[0] == resolved_base / "envs" / "Quant-3.11" / "bin" / "python"
    assert cands[1] == resolved_base / "envs" / "Quant-3.11" / "python.exe"
    assert cands[2] == tmp_path / "home" / "miniconda3" / "envs" / "Quant-3.11" / "bin" / "python"
    assert cands[-1] == Path("/usr/local/Caskroom/miniconda/base") / "envs" / "Quant-3.11" / "python.exe"
    assert len(cands) == 12 and len(set(cands)) == 12
