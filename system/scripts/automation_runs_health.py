#!/usr/bin/env python3
"""automation 档位健康扫描（2026-12-22 D8，r5 评审 X4 修根面）——盘前档新增自检 f 项数据源。

背景：automation_runs 表 outcome=failed 全部 error=None（12-20/21 五档 3~13 秒败无诊断）、
12-19 18:10 档 outcome=running 卡死至今无人察觉——档位级失败此前无任何告警出口
（TIP/ERP 的 friction 门槛只覆盖脚本级失败）。本脚本从 ~/.zcode 库的**只读副本**扫
近 48h 运行记录，点名 failed 与卡死 running 档；恒 exit 0（仪表级，不阻塞盘前档）。

2026-12-25 r6 扩展（I-5/D5，launchd 迁移后四档不在 app 库）：同扫 launchd 包装器
失败状态文件 `data/.state/launchd-failures.jsonl`（rc≠0 时包装器追加一行 JSON，
见 tools/cron/run_zcode_prompt.sh 等三个包装器头注）——「wrapper 本地日志兜底」不是
检出，本文件才是。文件不存在=尚无失败记录（不算失败）。另落 M-3：DB 副本两读
一致性（撕裂读点名）+ sqlite3.Error 不再炸非零退出（恒 exit 0 契约）。

2026-12-27 r8 扩展（I-1/I-2/M-2）：默认窗 48h→96h（``DEFAULT_HOURS``——48h×盘前
Mon-Fri 排程=周五白天到周六早间的档失败永不进入任何工作日扫描窗，首案=jsonl
12-25 两行）；库缺失/损坏不再短路 launchd 段（汇总行注明「库不可用」，两数据源
解耦）；launchd 段 JSON 非对象行/文件不可读同样点名不炸（恒 exit 0 契约补齐）。

用法::

    automation_runs_health.py            # 默认扫描窗口 96h（r8 I-1 前为 48h）
    automation_runs_health.py --hours 72

输出（人类可读，盘前会话逐行转引）::

    [automation-runs-health] 窗口 48h：failed=2 卡死running=1 asleep=3 正常=N launchd失败=1
      FAILED automation-xxxx…（盘后数据批量）trigger=schedule 12-21 18:10 error=None（无诊断信息）
      RUNNING-STUCK automation-yyyy…（美元流动性档）12-19 18:10 卡死 41h（updated 未再推进）
      LAUNCHD-FAIL us-liquidity-slot rc=1 2026-12-25 18:26:01 log=~/Library/Logs/…
    [automation-runs-health] 全部干净
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_DB = Path.home() / ".zcode" / "v2" / "tasks-index.sqlite"
DEFAULT_LAUNCHD_FAILURES = Path(__file__).resolve().parents[2] / "data" / ".state" / "launchd-failures.jsonl"
# r8 I-1：默认窗 48h→96h。病灶=48h×盘前 Mon-Fri 排程：周一 08:35−48h=周六 08:35，
# 周五 18:10/18:25/21:00/23:00 四档的失败（含首案 jsonl 12-25 两行）永不进入任何
# 工作日扫描窗；96h 使周一窗起=周四 08:35，完整覆盖周五四档并留假日周一余量。
# 机制偏离 r8 报告 D1 草图（f 项 prompt 加 --hours 96）的依据：病灶在扫描窗口参数
# 而非 prompt 判据——改脚本默认窗 prompt 零改动（免 cron 行为变更双登记），修根
# 覆盖面含未来任何消费者（留痕=r8 报告处置回执+CHANGELOG「r8 修复波③」条）。
DEFAULT_HOURS = 96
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


def _read_launchd_failures(path: Path, hours: int, now: datetime) -> list[str]:
    """扫 launchd 包装器失败状态文件（r6 I-5/D5）：近窗 rc≠0 行逐条点名。

    文件不存在=尚无失败记录，静默返回空（口径同 feishu-sent.jsonl「未接线跳过」）。
    不可解析行也点名（状态文件本身坏了必须可见，不静默吞）。r8 M-2：JSON 非对象行
    （``[1,2]``/``null`` 等，``rec.get`` 曾 AttributeError 带栈炸出）与文件不可读
    （如 chmod 000 的 PermissionError）同样点名不炸——「恒 exit 0」契约对新增段生效。
    """
    if not path.is_file():
        return []
    cutoff = now - timedelta(hours=hours)
    lines: list[str] = []
    try:
        raw_text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        lines.append(f"  LAUNCHD-FAIL 状态文件不可读（{exc}）")
        return lines
    for raw in raw_text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            rec = json.loads(raw)
            if not isinstance(rec, dict):
                raise ValueError("非对象行")
            ts_str = str(rec.get("ts", ""))
            ts_dt = datetime.strptime(ts_str, "%Y-%m-%d %H:%M:%S")
        except (json.JSONDecodeError, ValueError):
            lines.append(f"  LAUNCHD-FAIL 不可解析行（状态文件损坏嫌疑）: {raw[:100]}")
            continue
        if ts_dt < cutoff:
            continue
        slot = rec.get("slot") or "?"
        rc = rec.get("rc", "?")
        stage = f" stage={rec['stage']}" if rec.get("stage") else ""
        lines.append(f"  LAUNCHD-FAIL {slot} rc={rc}{stage} {ts_str} log={rec.get('log', '-')}")
    return lines


def _fmt_ts(ms: Any) -> str:
    try:
        return datetime.fromtimestamp(int(ms) / 1000).strftime("%m-%d %H:%M")
    except (TypeError, ValueError, OSError, OverflowError):
        return "-"


def scan(db_path: Path = DEFAULT_DB, hours: int = DEFAULT_HOURS,
         now: datetime | None = None,
         launchd_path: Path = DEFAULT_LAUNCHD_FAILURES) -> list[str]:
    """近窗扫描，返回人类可读行列表（首行=汇总；无异常=仅汇总一行「全部干净」）。

    r6 M-3：库副本连读两遍比对（撕裂读嫌疑点名，以第二读为准）；
    r6 I-5/D5：同扫 launchd 包装器失败状态文件；
    r8 I-2：库读与 launchd 段解耦——库缺失/损坏不再短路整段（旧版库异常上抛使
    launchd 失败行被整体吞且 exit 0 静默，检出网两个独立数据源被串成一个失败点），
    改为库侧跳过并在汇总行注明「库不可用」，launchd 段无条件执行。
    """
    now = now or datetime.now()
    cutoff = now - timedelta(hours=hours)
    lines: list[str] = []
    failed = stuck = asleep = ok = 0
    db_error = ""
    try:
        rows_first = _read_runs_once(db_path)
        rows = _read_runs_once(db_path)
    except (FileNotFoundError, sqlite3.Error, OSError) as exc:
        rows = []
        db_error = str(exc)
    else:
        if rows_first != rows:
            lines.append("  两读不一致（撕裂读嫌疑）——以第二读为准，建议下轮复查")
    for r in rows:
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
    launchd_lines = _read_launchd_failures(launchd_path, hours, now)
    if db_error:
        lines.append(f"  库不可用（{db_error}）——app 库侧本轮跳过，launchd 失败段独立扫描")
    summary = (f"[automation-runs-health] 窗口 {hours}h：failed={failed} "
               f"卡死running={stuck} asleep={asleep} 正常/进行中={ok} launchd失败={len(launchd_lines)}"
               + ("（库不可用）" if db_error else ""))
    if failed or stuck or launchd_lines or db_error:
        return [summary] + lines + launchd_lines
    return [f"{summary}（asleep/failed 明细略——无 failed 无卡死）" if asleep else
            "[automation-runs-health] 全部干净"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="automation 档位健康扫描（只读库副本，恒 exit 0）")
    parser.add_argument("--hours", type=int, default=DEFAULT_HOURS,
                        help=f"扫描窗口小时数（默认 {DEFAULT_HOURS}，r8 I-1 前为 48）")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB, help="库路径（测试注入用）")
    parser.add_argument("--launchd-failures", type=Path, default=DEFAULT_LAUNCHD_FAILURES,
                        help="launchd 包装器失败状态文件路径（测试注入用）")
    args = parser.parse_args(argv)
    try:
        for line in scan(args.db, hours=args.hours, launchd_path=args.launchd_failures):
            print(line)
    except FileNotFoundError as exc:
        print(f"[automation-runs-health] 库不存在（未接线环境跳过不算失败）: {exc}")
    except sqlite3.Error as exc:
        # r6 M-3：撕裂读/库损坏只点名不炸非零（恒 exit 0 契约；旧版只捕 FileNotFoundError）
        print(f"[automation-runs-health] 库不可读（撕裂或损坏，跳过不算失败）: {exc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
