#!/usr/bin/env python3
"""automation 档位健康扫描（2026-12-22 D8，r5 评审 X4 修根面）——盘前档新增自检 f 项数据源。

背景：automation_runs 表 outcome=failed 全部 error=None（12-20/21 五档 3~13 秒败无诊断）、
12-19 18:10 档 outcome=running 卡死至今无人察觉——档位级失败此前无任何告警出口
（TIP/ERP 的 friction 门槛只覆盖脚本级失败）。本脚本从 ~/.zcode 库的**只读副本**扫
近 48h 运行记录，点名 failed 与卡死 running 档；恒 exit 0（仪表级，不阻塞盘前档）。

用法::

    automation_runs_health.py            # 默认扫描窗口 48h
    automation_runs_health.py --hours 72

输出（人类可读，盘前会话逐行转引）::

    [automation-runs-health] 窗口 48h：failed=2 卡死running=1 asleep=3 正常=N
      FAILED automation-xxxx…（盘后数据批量）trigger=schedule 12-21 18:10 error=None（无诊断信息）
      RUNNING-STUCK automation-yyyy…（美元流动性档）12-19 18:10 卡死 41h（updated 未再推进）
    [automation-runs-health] 全部干净
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_DB = Path.home() / ".zcode" / "v2" / "tasks-index.sqlite"
SIDECARS = ("-wal", "-shm")
STUCK_RUNNING_MINUTES = 60  # running 超过 60 分钟未推进=卡死

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


def _read_runs_once(db_path: Path) -> list[dict[str, Any]]:
    """拷贝 db 与边车到临时目录，从只读副本取 automation_runs 近窗行（不碰在用库）。"""
    if not db_path.is_file():
        raise FileNotFoundError(f"automation 库不存在：{db_path}")
    with tempfile.TemporaryDirectory(prefix="automation_runs_health_") as tmp:
        copy = Path(tmp) / db_path.name
        shutil.copy2(db_path, copy)
        for suffix in SIDECARS:
            sidecar = db_path.with_name(db_path.name + suffix)
            if sidecar.is_file():
                shutil.copy2(sidecar, copy.with_name(copy.name + suffix))
        connection = sqlite3.connect(f"file:{copy}?mode=ro", uri=True)
        try:
            connection.row_factory = sqlite3.Row
            rows = connection.execute(
                "select * from automation_runs order by created_at desc"
            ).fetchall()
        finally:
            connection.close()
    return [dict(r) for r in rows]


def _fmt_ts(ms: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000).strftime("%m-%d %H:%M")
    except (TypeError, ValueError, OSError, OverflowError):
        return "-"


def scan(db_path: Path = DEFAULT_DB, hours: int = 48,
         now: datetime | None = None) -> list[str]:
    """近窗扫描，返回人类可读行列表（首行=汇总；无异常=仅汇总一行「全部干净」）。"""
    now = now or datetime.now()
    cutoff = now - timedelta(hours=hours)
    lines: list[str] = []
    failed = stuck = asleep = ok = 0
    for r in _read_runs_once(db_path):
        created = r.get("created_at")
        try:
            created_dt = datetime.fromtimestamp(int(created) / 1000)
        except (TypeError, ValueError, OSError, OverflowError):
            continue
        if created_dt < cutoff:
            continue
        aid = str(r.get("automation_id", "")).replace("automation-", "")[:8]
        outcome = r.get("outcome")
        error = r.get("error")
        trigger = r.get("trigger") or "-"
        if outcome == "failed":
            failed += 1
            err = str(error) if error else "error=None（无诊断信息）"
            lines.append(f"  FAILED …{aid} trigger={trigger} {_fmt_ts(created)} {err}")
        elif outcome == "running":
            updated = r.get("updated_at")
            try:
                age_min = (now - datetime.fromtimestamp(int(updated) / 1000)).total_seconds() / 60
            except (TypeError, ValueError, OSError, OverflowError):
                age_min = STUCK_RUNNING_MINUTES + 1
            if age_min >= STUCK_RUNNING_MINUTES:
                stuck += 1
                lines.append(
                    f"  RUNNING-STUCK …{aid} trigger={trigger} {_fmt_ts(created)}"
                    f" 卡死 {int(age_min // 60)}h（updated 未再推进）")
            else:
                ok += 1  # 真在跑
        elif outcome is None and error and "asleep" in str(error):
            asleep += 1
        else:
            ok += 1
    summary = (f"[automation-runs-health] 窗口 {hours}h：failed={failed} "
               f"卡死running={stuck} asleep={asleep} 正常/进行中={ok}")
    if failed or stuck:
        return [summary] + lines
    return [f"{summary}（asleep/failed 明细略——无 failed 无卡死）" if asleep else
            "[automation-runs-health] 全部干净"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="automation 档位健康扫描（只读库副本，恒 exit 0）")
    parser.add_argument("--hours", type=int, default=48, help="扫描窗口小时数（默认 48）")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="库路径（测试注入用）")
    args = parser.parse_args(argv)
    try:
        for line in scan(args.db, hours=args.hours):
            print(line)
    except FileNotFoundError as exc:
        print(f"[automation-runs-health] 库不存在（未接线环境跳过不算失败）: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
