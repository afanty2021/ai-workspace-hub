#!/bin/bash
# 安装/刷新 ai-workspace-hub launchd 试点档（幂等：先 bootout 旧实例再 bootstrap 新的）
# 用法：bash tools/cron/install_launchd.sh
# 卸载：launchctl bootout gui/$(id -u)/<label> && rm ~/Library/LaunchAgents/<plist>
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
SRC_DIR="$SCRIPT_DIR/launchd"
DEST_DIR="$HOME/Library/LaunchAgents"
UID_N="$(id -u)"

PLISTS=(
    ai.workspace-hub.us-liquidity-slot.plist
    ai.workspace-hub.qlib-download.plist
    ai.workspace-hub.premarket-report.plist
    ai.workspace-hub.eod-batch.plist
)

mkdir -p "$DEST_DIR"
mkdir -p "$HOME/Library/Logs/ai-workspace-hub"

for plist in "${PLISTS[@]}"; do
    label="$(basename "$plist" .plist)"
    # 防呆：作业运行中不得 bootout——会 SIGTERM 杀掉在跑实例（12-25 premarket kickstart 被
    # 本脚本循环 bootout 杀掉、推送步骤未执行，实案见 friction-log 12-25 条）
    running="$(launchctl print "gui/$UID_N/$label" 2>/dev/null | /usr/bin/grep -c "state = running" || true)"
    if [ "${running}" != "0" ]; then
        echo "!!! $label 作业正在运行，跳过本轮（等作业结束后重跑本脚本）" >&2
        continue
    fi
    /usr/bin/plutil -lint "$SRC_DIR/$plist"
    cp "$SRC_DIR/$plist" "$DEST_DIR/$plist"
    launchctl bootout "gui/$UID_N/$label" 2>/dev/null || true
    launchctl bootstrap "gui/$UID_N" "$DEST_DIR/$plist"
    echo "--- $label 已装载"
    launchctl print "gui/$UID_N/$label" 2>/dev/null | grep -E '"state"|"program"|"com.apple.xpc.launchd.domains"|scheduled' | head -6 || true
done

echo "全部安装完成。核对排程：launchctl print gui/$UID_N/<label> | grep -A3 StartCalendarInterval"
