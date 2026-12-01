"""冻结墙钟日期扫描：老化时间炸弹的全仓巡检（2026-11-28 max 评审 5.4 修根面）。

背景案：tests/test_us_liquidity.py 夹具写死 2026-11-19 ×脚本侧 [today−30, today]
窗口——入库当天全绿，2026-12-20 起全量必红（冻结复现：12-19 是 12 passed、
12-20 起 1 failed）。跑当日测试只能证明「今天绿」，证明不了「下月绿」；本脚本
把测试套件在冻结的未来墙钟下各跑一遍（缺省 +30/+90/+180/+365 天），暴露所有
「夹具/断言写死日期」型老化炸弹。挂周检 cron；任一冻结日红 → 非零退出。

用法：
    python3 system/scripts/freeze_date_sweep.py                    # 全量 × 4 冻结日
    python3 system/scripts/freeze_date_sweep.py --targets tests/test_money_etf_premium.py
    python3 system/scripts/freeze_date_sweep.py --offsets 30 90    # 自选前瞻天数

对照纪律（插件不伤测试的自证）：--control 用「今天」冻结跑一遍，应与不冻结同绿；
基线漂了先查插件再查测试。失败=候选炸弹，须逐个回源分诊（冻结伪影 vs 真老化），
不要见红就改断言。金丝雀（2026-11-30 评审 A-I4 入仓）：tests/test_freeze_canary.py
逐 API 口诀随每档一起在插件下跑——红项含它=插件自身故障，输出行会点名。

挂起即失败（2026-11-30 max 评审 A-I4 修根）：原 subprocess.run 无超时——插件在某
文件集上首次 import pandas 永久挂起且零输出（E1 实验：受评 8 文件在 00:00/09:00
两档均 >300s），周检会静默挂死。现每档有子进程超时（环境变量 FREEZE_SWEEP_TIMEOUT，
默认 900s），超时按 rc=124 记红并点名「挂起」。

不改仓内 git 跟踪文件（pytest 缓存用 -p no:cacheprovider 关掉；gitignored 的
数据/状态文件按各测试自身行为可能被写——原措辞「只读」把这一点说过头了，
2026-11-30 评审 D-M5 勘正）。
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_DIR = Path(__file__).resolve().parent
TIMEOUT_SECONDS = float(os.environ.get("FREEZE_SWEEP_TIMEOUT", "900"))
HANG_RC = 124  # 超时约定退出码（同 coreutils timeout）


def run_frozen(offset_days: int, targets: list[str],
               timeout: float | None = None) -> tuple[int, str]:
    today = date.today()
    frozen = today + timedelta(days=offset_days)
    env = dict(os.environ)
    env["FREEZE_ISO"] = frozen.isoformat() + "T09:00:00"
    env["PYTHONPATH"] = str(SCRIPT_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", *targets, "-q",
           "-p", "no:cacheprovider", "-p", "_freeze_date_plugin", "--tb=line"]
    limit = TIMEOUT_SECONDS if timeout is None else timeout
    try:
        run = subprocess.run(cmd, cwd=REPO_ROOT, env=env, capture_output=True,
                             text=True, encoding="utf-8", errors="replace",
                             timeout=limit)
    except subprocess.TimeoutExpired as exc:
        out = exc.stdout or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        tail = [ln for ln in str(out).strip().splitlines() if ln.strip()]
        summary = tail[-1] if tail else "(零输出)"
        return HANG_RC, (f"+{offset_days:>3}d ({frozen}) -> rc={HANG_RC} "
                         f"TIMEOUT(>{limit:g}s) 挂起：候选=插件下首次 import C 扩展"
                         f"（A-I4，见 _freeze_date_plugin 预导入）或测试死循环；末行 {summary}")
    tail = [ln for ln in (run.stdout + run.stderr).strip().splitlines() if ln.strip()]
    summary = tail[-1] if tail else "(无输出)"
    note = ""
    if run.returncode != 0 and "test_freeze_canary" in run.stdout + run.stderr:
        # 金丝雀自身红=插件故障（替身走样），分诊方向与测试炸弹相反
        note = "〔含冻结插件金丝雀红：先修 _freeze_date_plugin 再谈炸弹〕"
    return run.returncode, f"+{offset_days:>3}d ({frozen}) -> rc={run.returncode} {summary}{note}"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="冻结未来墙钟跑测试，暴露日期老化炸弹（评审 5.4 修根面）")
    ap.add_argument("--offsets", nargs="*", type=int, default=[30, 90, 180, 365],
                    help="前瞻天数档（默认 30/90/180/365；须非空且 ≥1）")
    ap.add_argument("--targets", nargs="*", default=["tests"],
                    help="pytest 目标（默认全量 tests/）")
    ap.add_argument("--control", action="store_true",
                    help="加跑今天冻结的对照档（应与不冻结同绿，验证插件自证）")
    args = ap.parse_args(argv)
    # 2026-11-30 评审 B 席 Z 族：`--offsets`（空）原得零档循环→「全部冻结档绿」假绿；
    # 负数档=回看过去，不是本工具的巡检面，照跑会以「历史日绿」冒充前瞻绿。两者 fail-loud。
    if not args.offsets:
        ap.error("--offsets 不得为空（零档循环会报「全部冻结档绿」假绿）")
    bad = [o for o in args.offsets if o < 1]
    if bad:
        ap.error(f"--offsets 须为 ≥1 的前瞻天数（得到 {bad}；今天对照档请用 --control）")
    offsets = list(args.offsets)
    if args.control:
        offsets = [0] + offsets
    red: list[str] = []
    print(f"冻结日期扫描：targets={' '.join(args.targets)} 档位={offsets} "
          f"超时={TIMEOUT_SECONDS:g}s/档")
    for offset in offsets:
        rc, line = run_frozen(offset, args.targets)
        print(f"  {line}")
        if rc != 0:
            red.append(line)
    if red:
        print(f"\n红 {len(red)} 档（候选老化炸弹，逐个回源分诊后处置）：")
        for line in red:
            print(f"  {line}")
        return 1
    print("\n全部冻结档绿：未发现到期炸弹。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
