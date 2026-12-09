"""评审基建一键自检：护栏（带/不带两形态 + guarded.sh 包装）+ 沙箱脚本（语法 + 临时夹具仓实搭）。

用法（cwd=仓根；本进程不需要护栏，护栏只在子进程里加载）：
    conda run -n Quant-3.11 python tools/review-infra/selfcheck.py

五项，任一失败 exit 1：
  1. 护栏自检（子进程经 PYTHONPATH 加载 guard/sitecustomize.py）：拦截面（8 类，2026-12-07 起
     含 I-6 伪装主机名形态与 getnameinfo）全部抛 REVIEW_NONET、逐类各留 ≥1 条日志，回环与
     AF_UNIX 放行
  2. 护栏未加载形态：guard_selftest.py 须直接 exit 2（GUARD_NOT_LOADED），不发起任何联网尝试
  3. guarded.sh 包装：经它启动的 python 里 connect 已被替换、REVIEW_NONET_LOG 指向沙箱
  4. 沙箱脚本语法：bash -n
  5. 沙箱实搭：临时夹具仓（入库文件 + gitignored 本地侧 + config 密钥 + 未提交改动）逐项断言——
     叠加到位、密钥零外泄、已存在的目录合并不嵌套、必检文件、--overlay-dirty 开/关两形态、
     目标已存在拒建、缺必检文件报红、提交不存在报错
tests/test_review_infra.py 直接复用这里的函数。Windows 缺 bash 的沙箱项跳过（护栏项照跑）；
本机可跑时 SKIP 按 FAIL 计（I-7：原实现 SKIP 计 PASS，自检"全绿"可能零沙箱检查）。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUARD = HERE / "guard"
SANDBOX_SH = HERE / "build_sandbox.sh"
GUARDED_SH = HERE / "guarded.sh"
BLOCK_KINDS = {"connect", "connect_ex", "getaddrinfo", "gethostbyname", "gethostbyname_ex",
               "gethostbyaddr", "sendto", "getnameinfo"}  # getnameinfo：2026-12-07 A-I4② 入面
SANDBOX_AVAILABLE = sys.platform != "win32" and shutil.which("bash") is not None and shutil.which("git") is not None


def _env(**overrides: str | None) -> dict[str, str]:
    """子进程环境：UTF-8 强制（Windows runner 缺省 cp1252 会炸中文输出）；值为 None 的键删除。"""
    env = dict(os.environ)
    for key, value in overrides.items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run(cmd: list[str], env: dict[str, str] | None = None, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)


def check_guard(python: str, work: Path) -> tuple[bool, str]:
    """项 1：带护栏跑 guard_selftest.py，须 PASS、拦截面逐类留痕、输出无 [LEAK]/[WRONG-EXC]。

    A-I3 残 a/b（2026-12-07）：①显式扫 stdout 的 [LEAK]/[WRONG-EXC]，不单靠 rc 传导；
    ②kinds == BLOCK_KINDS——每个拦截面至少各留 1 条记录（原 len>=6 只数总数，八类里
    六类全靠同一面也过）。
    """
    log = work / "nonet.log"
    proc = _run([python, str(HERE / "guard_selftest.py")], _env(PYTHONPATH=str(GUARD), REVIEW_NONET_LOG=str(log)))
    lines = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
    kinds = {line.split("\t")[0] for line in lines if "\t" in line}
    ok = (
        proc.returncode == 0
        and "GUARD_SELFTEST PASS" in proc.stdout
        and "[LEAK]" not in proc.stdout
        and "[WRONG-EXC]" not in proc.stdout
        and kinds == BLOCK_KINDS  # 每类 ≥1 且无未知面（新面必须先登记再放行）
    )
    stderr = f"\nstderr: {proc.stderr.strip()}" if proc.stderr.strip() else ""
    detail = f"rc={proc.returncode} 日志 {len(lines)} 行 kinds={sorted(kinds)}\n{proc.stdout.strip()}{stderr}"
    return ok, detail


def check_guard_missing(python: str, work: Path) -> tuple[bool, str]:
    """项 2：不带护栏时 guard_selftest.py 须 exit 2 且不做联网尝试（输出里不得出现 LEAK/BLOCKED）。"""
    proc = _run([python, str(HERE / "guard_selftest.py")], _env(PYTHONPATH=None, REVIEW_NONET_LOG=str(work / "should_not_exist.log")))
    attempted = "[LEAK]" in proc.stdout or "[BLOCKED]" in proc.stdout
    ok = proc.returncode == 2 and "GUARD_NOT_LOADED" in proc.stdout and not attempted and not (work / "should_not_exist.log").exists()
    return ok, f"rc={proc.returncode} attempted={attempted}\n{proc.stdout.strip()}"


def check_guarded_sh(python: str, work: Path) -> tuple[bool, str]:
    """项 3：guarded.sh 包装启动的 python 里护栏已生效、日志落在沙箱目录。"""
    sandbox = work / "sb"
    probe = (
        "import os, socket, _socket; "
        "print('CONNECT_PATCHED', socket.socket.connect is not _socket.socket.connect); "
        "print('LOG', os.environ.get('REVIEW_NONET_LOG', ''))"
    )
    proc = _run(["bash", str(GUARDED_SH), str(sandbox), "--", python, "-c", probe], _env(PYTHONPATH=None, REVIEW_NONET_LOG=None))
    ok = proc.returncode == 0 and "CONNECT_PATCHED True" in proc.stdout and f"LOG {sandbox / 'nonet.log'}" in proc.stdout
    return ok, f"rc={proc.returncode}\n{proc.stdout.strip()}\n{proc.stderr.strip()}"


def check_syntax() -> tuple[bool, str]:
    """项 4：两个 shell 脚本 bash -n。"""
    problems = []
    for script in (SANDBOX_SH, GUARDED_SH):
        proc = _run(["bash", "-n", str(script)])
        if proc.returncode != 0:
            problems.append(f"{script.name}: rc={proc.returncode} {proc.stderr.strip()}")
    return not problems, "; ".join(problems) or "bash -n OK"


def _git(cwd: Path, *args: str) -> str:
    proc = _run(["git", "-C", str(cwd), "-c", "user.name=selfcheck", "-c", "user.email=selfcheck@example.invalid",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args])
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} 失败：{proc.stderr.strip()}")
    return proc.stdout.strip()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_fixture(root: Path) -> tuple[Path, str]:
    """夹具仓：入库文件（含 evidence/README.md——克隆里该目录已存在，考合并不嵌套）、
    gitignored 本地侧、config 密钥两件、未提交改动两处（已跟踪修改 + 未跟踪新文件）。"""
    main = root / "main"
    _write(main / ".gitignore", "data/\noutput/\nconfig/*.env\n")
    _write(main / "AGENTS.md", "# fixture\n")
    _write(main / "evidence/README.md", "# evidence\n")
    _write(main / "config/pool.md", "pool\n")
    _write(main / "system/skills/x.md", "original\n")
    _git(main, "init", "-q")
    _git(main, "add", "-A")
    _git(main, "commit", "-q", "-m", "init")
    sha = _git(main, "rev-parse", "HEAD")
    _write(main / "output/research/a.md", "local report\n")
    _write(main / "data/x/y.csv", "a,b\nurl=https://demo.invalid?api_token=FAKEDEMO0000\n")  # I-12：凭据样式扫描须命中 1
    _write(
        main / "data/redacted-only.csv",
        "url=https://demo.invalid?api_token=[REDACTED]&fmt=json\n",
    )  # 12-09 D6：写入端脱敏占位符-only 文件不得计入（两端对照的另一端）
    _write(main / "data/.DS_Store", "")  # A-M8：叠加剔除须报 1
    _write(main / "config/secret.env", "TOKEN=never-copy\n")
    _write(main / "config/secret.yaml", "key: never-copy\n")
    _write(main / "system/skills/x.md", "modified\n")      # 已跟踪文件未提交修改
    _write(main / "notes.md", "untracked\n")                # 未跟踪、未忽略
    return main, sha


def _build(main: Path, dest: Path, sha: str, *extra: str) -> subprocess.CompletedProcess[str]:
    return _run(["bash", str(SANDBOX_SH), "T", "--dest", str(dest), "--main", str(main), "--head", sha, *extra])


def check_sandbox(work: Path) -> tuple[bool, str]:
    """项 5：夹具仓实搭，七组断言。返回 (是否全过, 逐条记录)。"""
    if not SANDBOX_AVAILABLE:
        return True, "SKIP：Windows 或缺 bash/git"
    main, sha = make_fixture(work)
    notes: list[str] = []
    ok = True
    newlines = "\n"

    def expect(label: str, cond: bool, proc: subprocess.CompletedProcess[str] | None = None) -> None:
        nonlocal ok
        ok = ok and cond
        tail = "" if cond or proc is None else f"{newlines}  rc={proc.returncode}{newlines}  {proc.stdout.strip()}{newlines}  {proc.stderr.strip()}"
        notes.append(f"[{'OK' if cond else 'FAIL'}] {label}{tail}")

    # ① 基本形态：叠加到位、密钥零外泄、合并不嵌套
    clean = work / "sb_clean"
    expect_list = work / "expect.txt"
    _write(expect_list, "# 必检清单\noutput/research/a.md\n\nevidence/README.md\n")
    p1 = _build(main, clean, sha, "--expect-file", "config/pool.md", "--expect-list", str(expect_list))
    hub = clean / "hub"
    expect("① rc=0 且 SANDBOX_BUILT", p1.returncode == 0 and "SANDBOX_BUILT" in p1.stdout, p1)
    expect("① HEAD=夹具提交", (hub / "AGENTS.md").is_file() and _git(hub, "rev-parse", "HEAD") == sha)
    expect("① gitignored 叠加到位", (hub / "output/research/a.md").read_text() == "local report\n" and (hub / "data/x/y.csv").is_file())
    expect("① 凭据样式扫描如实报数（I-12 D6）", "credential_hits_in_overlay=1" in p1.stdout, p1)
    expect("① .DS_Store 剔除（A-M8）", "dsstore_removed=1" in p1.stdout, p1)
    expect("① config md 叠加、密钥两件不在", (hub / "config/pool.md").is_file() and not (hub / "config/secret.env").exists()
           and not (hub / "config/secret.yaml").exists() and "secrets_in_sandbox=0" in p1.stdout)
    expect("① 克隆里已存在的目录合并不嵌套", (hub / "evidence/README.md").is_file() and not (hub / "evidence/evidence").exists())
    expect("① 必检清单两条 ok", p1.stdout.count("  ok  output/research/a.md") == 1 and p1.stdout.count("  ok  evidence/README.md") == 1, p1)
    # ② 未开 --overlay-dirty：未提交改动不进沙箱
    expect("② 未开 --overlay-dirty：未提交改动不进", (hub / "system/skills/x.md").read_text() == "original\n"
           and not (hub / "notes.md").exists() and "tracked_dirty_overlay=0" in p1.stdout)
    # ③ 开 --overlay-dirty：两处未提交改动叠进去并如实报数；夹具的 .gitignore 故意只忽略 config/*.env，
    #    config/secret.yaml 是「未忽略的密钥」——脚本须靠自己跳过它，密钥闸门不得被触发
    dirty = work / "sb_dirty"
    p3 = _build(main, dirty, sha, "--overlay-dirty")
    expect("③ --overlay-dirty：已跟踪修改+未跟踪新文件均叠入", p3.returncode == 0 and (dirty / "hub/system/skills/x.md").read_text() == "modified\n"
           and (dirty / "hub/notes.md").is_file() and "tracked_dirty_overlay=2" in p3.stdout, p3)
    expect("③ --overlay-dirty 不叠未忽略的密钥（yaml）", not (dirty / "hub/config/secret.yaml").exists()
           and "secrets_in_sandbox=0" in p3.stdout, p3)
    # ④ 目标已存在拒建、不覆盖
    p4 = _build(main, clean, sha)
    expect("④ 目标已存在：拒建 rc=1", p4.returncode == 1 and "已存在" in p4.stderr and (hub / "output/research/a.md").is_file(), p4)
    # ⑤ 缺必检文件报红（SELF CHECK FAILED 写在 stderr）
    p5 = _build(main, work / "sb_missing", sha, "--expect-file", "nope.md")
    expect("⑤ 缺必检文件：rc=1 且点名", p5.returncode == 1 and "MISSING nope.md" in p5.stdout and "SELF CHECK FAILED" in p5.stderr, p5)
    # ⑥ 提交不存在
    p6 = _build(main, work / "sb_badhead", "0000000000000000000000000000000000000000")
    expect("⑥ 提交不存在：rc=2", p6.returncode == 2 and "找不到提交" in p6.stderr, p6)
    # ⑦ 未知参数报用法
    p7 = _run(["bash", str(SANDBOX_SH), "T", "--bogus"])
    expect("⑦ 未知参数：rc=2 且打印用法", p7.returncode == 2 and "用法" in p7.stdout, p7)
    return ok, "\n".join(notes)


def _verdict(results: list[tuple[str, bool, str]]) -> bool:
    """I-7：SKIP 项在本机明明可跑（SANDBOX_AVAILABLE）时按 FAIL 计——闸门被静默跳过=闸门失效。

    SKIP 只在环境真跑不了（Windows 缺 bash/git）时是合法降级；沙箱项在 macOS/Linux 必须
    实跑，凡出现 SKIP 即红。原实现 SKIP 计 PASS，护栏自检"全绿"可能零沙箱检查。
    """
    # 复查 r2 M-6：startswith 精确匹配（生产点=check_sandbox 行首 "SKIP：…"）——
    # detail 文案中途含 "SKIP" 字样不再误判成跳过。
    skipped = [label for label, _passed, detail in results if detail.startswith("SKIP")]
    if skipped and SANDBOX_AVAILABLE:
        print(f"SKIP 计 FAIL（I-7）：本机可跑却跳过 {len(skipped)} 项 → {skipped}")
        return False
    return all(passed for _label, passed, _detail in results)


def main(argv: list[str] | None = None) -> int:
    import tempfile

    with tempfile.TemporaryDirectory(prefix="review-infra-selfcheck-") as tmp:
        work = Path(tmp)
        results = [
            ("护栏自检（带护栏）", *check_guard(sys.executable, work)),
            ("护栏未加载即退出", *check_guard_missing(sys.executable, work)),
            ("guarded.sh 包装", *check_guarded_sh(sys.executable, work)),
            ("沙箱脚本语法", *check_syntax()),
            ("沙箱实搭", *check_sandbox(work)),
        ]
    ok = _verdict(results)
    for index, (label, passed, detail) in enumerate(results, 1):
        print(f"{index}. [{('PASS' if passed else 'FAIL') if 'SKIP' not in detail else 'SKIP'}] {label}")
        for line in detail.splitlines():
            print(f"     {line}")
    print(f"REVIEW_INFRA_SELFCHECK {'PASS' if ok else 'FAIL'}（解释器 {sys.executable}）")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
