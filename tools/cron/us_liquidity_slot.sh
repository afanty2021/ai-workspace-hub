#!/bin/bash
# 18:25 独立档（美元流动性+美股定价序列）launchd 直跑包装器
# 迁移试点 2026-12-24（用户拍板「试点」）：qlib + 本档两档先迁，LLM 档验证无头端到端后再迁。
# 与 app automation-2b56f6a0 并行双跑无害——三个 update 脚本幂等（同日重跑 imported=0/skipped），
# 账本 batch-* open/data-close 行由脚本自记，盘前自检 a 项的检出网不依赖派发者。
# 判定语义沿用 automation prompt：三命令互不阻塞（前一条失败不影响后一条）；
# 退出码=最后一个失败命令的退出码（全 0 则 0）。失败次日自愈，不做档内重试。
set -u

REPO=/Users/berton/Github/Invest/ai-workspace-hub
PY=/opt/homebrew/Caskroom/miniconda/base/envs/Quant-3.11/bin/python
LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/us-liquidity-slot-$(date +%Y-%m).log"

cd "$REPO" || exit 9
exec >> "$LOG" 2>&1

echo "=== run $(date '+%F %T') launcher=launchd pid=$$ ==="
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
exit "$rc_total"
