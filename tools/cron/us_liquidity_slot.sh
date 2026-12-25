#!/bin/bash
# 18:25 独立档（美元流动性+美股定价序列）launchd 直跑包装器
# 迁移试点 2026-12-24（用户拍板「试点」）：qlib + 本档两档先迁，LLM 档验证无头端到端后再迁。
# 派发面现状（2026-12-25 r6/D4 勘正，原「与 app automation-2b56f6a0 并行双跑无害」句退役）：
# app automation-2b56f6a0 已于 12-24 18:31 随三档同批暂停（留痕=friction-log 12-25 补记条），
# 本档为唯一派发者。三 update 脚本幂等（同日重跑 imported=0/skipped），
# 账本 batch-* open/data-close 行由脚本自记，盘前自检 a 项的检出网不依赖派发者。
# 判定语义沿用 automation prompt：三命令互不阻塞（前一条失败不影响后一条）；
# 退出码=最后一个失败命令的退出码（全 0 则 0）。失败次日自愈，不做档内重试。
# 失败检出: rc_total≠0 追加一行 JSON 到 <repo>/data/.state/launchd-failures.jsonl
# （r6 I-5/D5，盘前 f 项 automation_runs_health.py 同扫此文件）。
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd -P)"
PY=/opt/homebrew/Caskroom/miniconda/base/envs/Quant-3.11/bin/python
LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"
FAIL_FILE="$REPO/data/.state/launchd-failures.jsonl"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/us-liquidity-slot-$(date +%Y-%m).log"
exec >> "$LOG" 2>&1

echo "=== run $(date '+%F %T') launcher=launchd pid=$$ repo=$REPO ==="
# r6 M-4：cd 失败先落月度日志与失败状态文件再退出（旧版 exec 重定向前 exit 9 只进 launchd .err）
cd "$REPO" || {
    echo "cd 失败: $REPO" >&2
    mkdir -p "${FAIL_FILE%/*}" 2>/dev/null || true
    printf '{"ts":"%s","slot":"us-liquidity-slot","rc":9,"stage":"cd","log":"%s"}\n' \
        "$(date '+%F %T')" "$LOG" >> "$FAIL_FILE" 2>/dev/null
    exit 9
}
rc_total=0
for script_name in update_us_liquidity update_damodaran_erp update_us_tip_canary; do
    "$PY" "tools/daily-watch/scripts/${script_name}.py"
    rc=$?
    echo "--- ${script_name} exit=${rc} at $(date '+%F %T')"
    if [ "$rc" -ne 0 ]; then
        rc_total=$rc
    fi
done
echo "=== done rc_total=${rc_total} ==="
if [ "$rc_total" -ne 0 ]; then
    mkdir -p "${FAIL_FILE%/*}" 2>/dev/null || true
    printf '{"ts":"%s","slot":"us-liquidity-slot","rc":%d,"log":"%s"}\n' \
        "$(date '+%F %T')" "$rc_total" "$LOG" >> "$FAIL_FILE" 2>/dev/null
fi
exit "$rc_total"
