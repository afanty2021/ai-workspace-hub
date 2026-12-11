"""逐提交健康检查：对一段提交区间里的每一笔，在 detached worktree 里跑指定检查，出健康度表。

为什么需要它：按关注点事后拆分出来的提交是「最终树的一个切面」，中间任何一笔的树都没有被
单独跑过。2026-11-25 的五笔里四笔的 CHANGELOG freshness 测试是红的，只有 HEAD 绿（max 评审
r5 I-6）；同族前科见 friction-log 2026-11-11 / 11-12 / 11-14。CI 只跑 HEAD，拦不住这种红。

用法：
    python system/scripts/check_commit_health.py                  # <上游>..HEAD（未推送区间）
    python system/scripts/check_commit_health.py --base HEAD~5    # 任意基点
    python system/scripts/check_commit_health.py --ruff           # 每笔再跑 ruff（需已安装）
    python system/scripts/check_commit_health.py --full           # 每笔再跑全量测试（慢）

解释器自认（2026-12-10 用户拍板「以后用 conda 解释器调它，让脚本自己认准解释器」）：
脚本原本用 sys.executable 起 pytest——调用方 python3 是谁，pytest 就是谁。实测裸
python3=Homebrew 3.15 缺 duckdb/tushare/openpyxl/torch/mootdx，--full 档依赖型测试
整批跳过仍报绿（同一提交 8e3ff72：Homebrew 1602 passed/47 skipped vs conda 干净检出
1674 passed/12 skipped——少过 72 发，其中 35 发表现为 skipped 增量）。修根=解析顺序 显式 --python > 自动发现 conda env
Quant-3.11（CONDA_EXE 推导 + 常见安装位）> 回退 sys.executable；命中候选须
`import pytest` 通过才采用。另设跳过数守卫：绿笔 skipped ≥ 20（本仓全量正常 ≈11-12）
判「绿但可疑」非零退出（--allow-skips 显式放行，与 --allow-empty 同款——静默绿=假合规路径）。

每笔默认跑 tests/test_changelog_freshness.py（CHANGELOG 契约）、
tests/test_knowledge_index_consistency.py（知识索引一致性，Q-20261126-15④）、
tests/test_registration_contract.py（kind 枚举+序列三文档登记，2026-11-28 评审
I-12 修根——b7c15e5 的 registration 红笔缺省档与 --ruff 档都抓不住，只有
--full 抓得住；拆笔场景仍建议一律 --full）与 tests/test_repository_contract.py
（模板/实例等仓库契约，2026-12-02 晚场 max 评审 A-I1 修根——bdcb90c 模板单侧
更新致 research-profile 契约红笔同样缺省档抓不住，模板/实例单侧更新同日第 2 次
复发；耗时 ~0.2s）。红笔只在 --full 才看得见 = 缺省档的假合规路径：契约类测试
一律并入缺省档，不靠「记得加 --full」。
任一笔红则 exit 1。缺省区间为空（通常=已全部推送）时非零退出并提示用 --base，
确属无需检查用 --allow-empty 放行（I-5：静默 exit 0 是假合规路径）。
只读：worktree 建在系统临时目录，退出时删除；不改任何分支、索引或工作树。
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_TESTS = ["tests/test_changelog_freshness.py", "tests/test_knowledge_index_consistency.py",
                 "tests/test_registration_contract.py", "tests/test_repository_contract.py"]

# —— 解释器自认（2026-12-10）——
QUANT_ENV = "Quant-3.11"
# 本仓全量正常跳过 ≈11-12（conda 主检出 / CI）；解释器缺可选依赖时 ≈47（2026-12-10 实测）。
# 缺省档只跑 4 个契约测试文件、几乎无跳过，守卫只在 --full 档真实起作用。
SKIP_SUSPECT_MIN = 20

# Windows 本地裸跑、非 UTF-8 模式下读中文提交信息会 cp1252 解码炸（与 CI 首跑 Windows
# 腿编码族同根，ce88e74 修根同款；2026-11-26 max 评审 M-14）——所有 text 子进程显式 utf-8。
_TEXT_KWARGS = dict(capture_output=True, text=True, encoding="utf-8", errors="replace")


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True, **_TEXT_KWARGS).stdout.strip()


def _conda_env_candidates(env_name: str = QUANT_ENV) -> list[Path]:
    """conda env 的 python 候选位：CONDA_EXE 推导优先，再补常见安装位（posix/Windows 两种布局）。"""
    bases: list[Path] = []
    conda_exe = os.environ.get("CONDA_EXE")
    if conda_exe:
        # <base>/bin/conda → <base>
        bases.append(Path(conda_exe).resolve().parents[1])
    bases += [Path.home() / "miniconda3", Path.home() / "anaconda3",
              Path("/opt/homebrew/Caskroom/miniconda/base"),
              Path("/opt/miniconda3"), Path("/usr/local/Caskroom/miniconda/base")]
    rels = (("envs", env_name, "bin", "python"), ("envs", env_name, "python.exe"))
    return [base.joinpath(*rel) for base in bases for rel in rels]


_PROBE = "import pytest, sys; print('PYTEST_OK', sys.version_info[:2])"


def _python_has_pytest(path: Path) -> bool:
    """候选须「真的执行了 Python 且 import pytest 通过」：看 stdout 里的标记，不只看返回码。

    只看返回码时 `/usr/bin/true` 也能过（它对任何参数都 exit 0、什么都没执行）——逐笔 pytest
    从未运行却全绿（2026-12-10 max 评审 r3 席 B M-B1）。
    """
    try:
        run = subprocess.run([str(path), "-c", _PROBE], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError):
        return False
    return run.returncode == 0 and "PYTEST_OK" in run.stdout


def resolve_pytest_python(explicit: str | None = None) -> tuple[str, str]:
    """返回 (pytest 解释器路径, 来源说明)。显式 --python > conda env 自动发现 > sys.executable。

    自动发现只认「文件存在、能执行 Python 且 import pytest 通过」的候选；都不满足时回退调用方解释器
    （CI 等没有本机 conda 的环境行为与旧版一致）。显式指定非法时抛 ValueError，由 main
    转 ap.error。显式 --python 只校验这两点，不验版本与可选依赖面——给了缺依赖的解释器仍会
    整批跳过，那一面由跳过数守卫兜底。
    """
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise ValueError(f"--python 指定的解释器不存在: {p}")
        if not _python_has_pytest(p):
            raise ValueError(f"--python 指定的解释器 import pytest 失败: {p}")
        return str(p), "显式指定"
    for cand in _conda_env_candidates():
        if cand.is_file() and _python_has_pytest(cand):
            if cand.resolve() == Path(sys.executable).resolve():
                return str(cand), f"调用方解释器即 conda env {QUANT_ENV}"
            return str(cand), f"自动发现 conda env {QUANT_ENV}（调用方解释器缺依赖会整批跳过，已切换）"
    return sys.executable, f"未发现 conda env {QUANT_ENV}，回退调用方解释器"


def skipped_count(summary: str) -> int:
    m = re.search(r"(\d+) skipped", summary)
    return int(m.group(1)) if m else 0


def pytest_cmd(python: str, tests: list[str]) -> list[str]:
    """pytest 命令行；解释器必须是第 0 个元素——逐提交检查跑在哪个解释器下由它唯一决定。"""
    return [python, "-m", "pytest", *tests, "-q", "-p", "no:cacheprovider", "--tb=line"]


def default_base(repo: Path) -> str:
    """HEAD 的上游分支；没有上游（从未推送）时退回 origin/main，再不行退回 HEAD~1。"""
    try:
        return _git(repo, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    except subprocess.CalledProcessError:
        return "origin/main" if _git(repo, "rev-parse", "--verify", "--quiet", "origin/main") else "HEAD~1"


def list_commits(repo: Path, base: str, head: str) -> list[tuple[str, str]]:
    """区间 base..head 里的提交（旧→新），返回 [(短 sha, 标题首行)]。"""
    out = _git(repo, "log", "--reverse", "--format=%h%x09%s", f"{base}..{head}")
    rows = []
    for line in out.splitlines():
        sha, _, subject = line.partition("\t")
        if sha:
            rows.append((sha, subject))
    return rows


def pytest_summary(text: str) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return lines[-1] if lines else "(无输出)"


def ruff_summary(rc: int, text: str) -> str:
    if rc == 0:
        return "0 错"
    m = re.search(r"Found (\d+) errors?", text)
    return f"{m.group(1)} 错" if m else f"rc={rc}"


def check_commit(sha: str, repo: Path, tests: list[str], *, ruff: bool = False,
                 python: str | None = None) -> dict:
    """在 detached worktree 里检出 sha，跑 tests（与可选 ruff），返回 {"pytest": 摘要, "ruff": 摘要, "skipped": 数, "ok": bool}。"""
    tmp = Path(tempfile.mkdtemp(prefix="commit-health-"))
    wt = tmp / "wt"
    try:
        subprocess.run(["git", "worktree", "add", "--detach", str(wt), sha], cwd=repo,
                       check=True, **_TEXT_KWARGS)
        # 缺省档里较新的测试文件在历史提交的树上还不存在——按存在性过滤（全缺则跳过），
        # 否则逐提交检查会被「文件不存在」的收集错误整体打红（Q-20261126-15④）。
        existing = [t for t in tests if (wt / t).exists()]
        if not existing:
            return {"pytest": f"（指定测试在该提交尚不存在，跳过：{' '.join(tests)}）", "ruff": "—",
                    "skipped": 0, "ok": True}
        run = subprocess.run(pytest_cmd(python or sys.executable, existing), cwd=wt, **_TEXT_KWARGS)
        # 摘要取 stdout 的最后一个非空行（pytest -q 的计数行在 stdout）。不能拿 stdout+stderr
        # 拼接再取尾行：stderr 里摘要行之后只要多一行（warnings 汇总等），跳过数守卫就静默读 0
        # （2026-12-10 max 评审 r3 席 B M-B3）。stdout 全空（收集阶段就崩）时才退回 stderr。
        summary = pytest_summary(run.stdout if run.stdout.strip() else run.stderr)
        out = {"pytest": summary, "ruff": "—", "skipped": skipped_count(summary),
               "ok": run.returncode == 0}
        if ruff:
            if shutil.which("ruff") is None:
                out["ruff"] = "未安装"
            else:
                rr = subprocess.run(["ruff", "check", "system", "tools", "tests"], cwd=wt, **_TEXT_KWARGS)
                out["ruff"] = ruff_summary(rr.returncode, rr.stdout + rr.stderr)
                out["ok"] = out["ok"] and rr.returncode == 0
        return out
    finally:
        subprocess.run(["git", "worktree", "remove", "--force", str(wt)], cwd=repo, **_TEXT_KWARGS)
        shutil.rmtree(tmp, ignore_errors=True)


def render(rows: list[tuple[str, str, dict]]) -> str:
    lines = [f"{'提交':<10}{'pytest':<44}{'ruff':<10}判定  标题"]
    for sha, subject, res in rows:
        verdict = "绿" if res["ok"] else "红"
        if res.get("skipped", 0) >= SKIP_SUSPECT_MIN:
            verdict += f"⚠跳{res['skipped']}"
        lines.append(f"{sha:<10}{res['pytest'][:42]:<44}{res['ruff']:<10}{verdict}    {subject[:60]}")
    red = [sha for sha, _, res in rows if not res["ok"]]
    lines.append(f"\n共 {len(rows)} 笔；红 {len(red)} 笔{'：' + ' '.join(red) if red else ''}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="逐提交健康检查（detached worktree，只读）")
    ap.add_argument("--base", default=None, help="区间基点；缺省=HEAD 的上游，没有上游则 origin/main")
    ap.add_argument("--head", default="HEAD", help="区间终点，默认 HEAD")
    ap.add_argument("--tests", nargs="*", default=DEFAULT_TESTS, help="每笔跑的测试路径")
    ap.add_argument("--full", action="store_true", help="每笔跑全量测试（tests/）")
    ap.add_argument("--ruff", action="store_true", help="每笔再跑 ruff check system tools tests")
    ap.add_argument("--allow-empty", action="store_true",
                    help="显式放行空区间（缺省区间为空通常=已全部推送，确属无需检查时用）")
    ap.add_argument("--python", default=None,
                    help=f"pytest 用的解释器；缺省自动发现 conda env {QUANT_ENV}，找不到再回退调用方解释器")
    ap.add_argument("--allow-skips", action="store_true",
                    help=f"显式放行「绿但跳过 ≥{SKIP_SUSPECT_MIN}」的可疑笔（解释器缺依赖时跳过会暴增，静默绿=假合规）")
    ap.add_argument("--repo", default=None, type=Path, help="仓库路径，缺省=当前目录所在仓库")
    args = ap.parse_args(argv)
    # 复查 r2（2026-11-26 席 A M-2）：`--base ""` 空串此前走 default_base 解析出缺省基点、
    # 但下方 args.base is None 判不住空串，空区间绕过 exit-2 守卫——空串归一为未设。
    args.base = args.base or None
    try:
        repo = (args.repo or Path(_git(Path.cwd(), "rev-parse", "--show-toplevel"))).resolve()
    except subprocess.CalledProcessError:
        ap.error("当前目录不在 git 仓库里")
    base = args.base or default_base(repo)
    commits = list_commits(repo, base, args.head)
    if not commits:
        if args.base is None and not args.allow_empty:
            # I-5（2026-11-26 max 评审）：全部推送后缺省区间为空，一笔都没查却 exit 0
            # 是假合规路径——非零退出并提示显式指定区间。
            print(f"缺省区间 {base}..{args.head} 为空（通常=已全部推送）：本命令一笔都没有检查。\n"
                  f"请用 --base 显式指定要查的区间（如 --base HEAD~3 或评审头 sha）；\n"
                  f"确属无需检查时用 --allow-empty 放行。")
            return 2
        print(f"区间 {base}..{args.head} 内没有提交")
        return 0
    tests = ["tests"] if args.full else list(args.tests)
    # B-I6 修根（2026-11-28 评审）：--tests/缺省档里的路径在本仓 HEAD 树上不存在
    # =打错字或文件被删——原被 check_commit 的「按存在性过滤」静默吞掉成假合规。
    # 只校验当前树；历史提交里缺新测试文件仍按存在性跳过（Q-20261126-15④ 口径）。
    missing_now = [t for t in tests if not (repo / t).exists()]
    if missing_now:
        print(f"指定测试路径在当前树不存在（打错字或已删？）: {missing_now}", file=sys.stderr)
        return 2
    # 解释器自认只解析一次，来源打进报告头——「跑在哪个解释器下」必须可见，
    # 否则 Homebrew 缺依赖整批跳过的假绿没有第一现场（2026-12-10 实案）。
    try:
        pytest_python, py_origin = resolve_pytest_python(args.python)
    except ValueError as exc:
        ap.error(str(exc))
    print(f"pytest 解释器：{pytest_python}（{py_origin}）")
    rows = []
    for sha, subject in commits:
        res = check_commit(sha, repo, tests, ruff=args.ruff, python=pytest_python)
        rows.append((sha, subject, res))
        print(f"  {sha} {'绿' if res['ok'] else '红'}  {res['pytest'][:60]}", file=sys.stderr)
    print(f"逐提交健康检查 {base}..{args.head}（每笔跑：{' '.join(tests)}{' + ruff' if args.ruff else ''}）")
    print(render(rows))
    red = any(not res["ok"] for _, _, res in rows)
    if red:
        # 红笔优先于跳过守卫：混跑形态（区间内红笔+绿可疑笔并存）首版因 suspects 先行
        # 返回 3、把更严重的红信号降级成警告退出码（12-10 max 评审席 A 探针抓出）。
        return 1
    suspects = [sha for sha, _, res in rows if res["ok"] and res.get("skipped", 0) >= SKIP_SUSPECT_MIN]
    if suspects and not args.allow_skips:
        print(f"\n[跳过异常] {' '.join(suspects)} 绿但跳过 ≥{SKIP_SUSPECT_MIN}"
              f"（本仓全量正常跳过 ≈11-12）：解释器多半缺可选依赖（如裸 python3=Homebrew），"
              f"依赖型测试被整批跳过仍报绿。\n"
              f"装好 conda env {QUANT_ENV} 后脚本会自动发现并切换；或用 --python 指定全量解释器；"
              f"确属环境受限用 --allow-skips 放行。")
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
