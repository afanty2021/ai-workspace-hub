#!/bin/bash
# 安装/刷新 ai-workspace-hub launchd 试点档（幂等：先 bootout 旧实例再 bootstrap 新的）
# 用法：bash tools/cron/install_launchd.sh
# 卸载：launchctl bootout gui/$(id -u)/<label> && rm ~/Library/LaunchAgents/<plist>
# 日志双落点（r6 M-6 注记）：launchd 自身把作业 stdout/stderr 落 launchd-<label>.out/.err，
#   各包装器另写月度日志（~/Library/Logs/ai-workspace-hub/）——排查以包装器月度日志为准，
#   .out/.err 只承接包装器重定向之前的早期输出（pre-log 阶段）。
# 补跑边界（r6 M-6/K10 注记）：StartCalendarInterval 错过槽位在唤醒后补跑一次；
#   关机/注销期间错过则不补（gui session 不存在）；跨日合并语义未实测（man 页口径）。
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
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

INSTALLED=(); SKIPPED=(); FAILED=()
for plist in "${PLISTS[@]}"; do
    label="$(basename "$plist" .plist)"
    # 防呆：作业运行中不得 bootout——会 SIGTERM 杀掉在跑实例（12-25 premarket kickstart 被
    # 本脚本循环 bootout 杀掉、推送步骤未执行，实案见 friction-log 12-25 条）。
    # 已知限制（r6 M-5）：此处检查与下方 bootout 之间仍有秒级竞态窗——恰在检查后启动的
    # 作业会被误杀；无进程级互斥，靠「装载窗口避开触发时刻」的作业纪律兜底。
    running="$(launchctl print "gui/$UID_N/$label" 2>/dev/null | /usr/bin/grep -c "state = running" || true)"
    if [ "${running}" != "0" ]; then
        echo "!!! $label 作业正在运行，跳过本轮（等作业结束后重跑本脚本）" >&2
        SKIPPED+=("$label")
        continue
    fi
    # r6 M-5：单档失败不中断整轮（旧版 set -e 下 plutil/bootstrap 失败=静默半装态无汇总）
    if ! /usr/bin/plutil -lint "$SRC_DIR/$plist" > /dev/null; then
        echo "!!! $label plutil -lint 失败：$SRC_DIR/$plist" >&2
        FAILED+=("$label")
        continue
    fi
    cp "$SRC_DIR/$plist" "$DEST_DIR/$plist"
    launchctl bootout "gui/$UID_N/$label" 2>/dev/null || true
    if ! launchctl bootstrap "gui/$UID_N" "$DEST_DIR/$plist"; then
        echo "!!! $label bootstrap 失败（该档当前无排程，须人工处理）" >&2
        FAILED+=("$label")
        continue
    fi
    INSTALLED+=("$label")
    echo "--- $label 已装载"
    launchctl print "gui/$UID_N/$label" 2>/dev/null | grep -E '"state"|"program"|"com.apple.xpc.launchd.domains"|scheduled' | head -6 || true
done

echo "=== 汇总：已装 ${#INSTALLED[@]} / 跳过 ${#SKIPPED[@]} / 失败 ${#FAILED[@]} ==="
[ "${#SKIPPED[@]}" -gt 0 ] && echo "  跳过（在跑，稍后重跑本脚本）: ${SKIPPED[*]}"
[ "${#FAILED[@]}" -gt 0 ] && echo "  失败: ${FAILED[*]}"
if [ "${#SKIPPED[@]}" -gt 0 ] || [ "${#FAILED[@]}" -gt 0 ]; then
    exit 1
fi
echo "全部安装完成。核对排程：launchctl print gui/$UID_N/<label> | grep -A3 StartCalendarInterval"
