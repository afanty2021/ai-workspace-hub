#!/bin/bash
# qlib A 股行情下载 launchd 直跑包装器（21:00 主下载 / 23:00 失败重试两档共用本脚本）
# 迁移试点 2026-12-24（用户拍板「试点」）。派发面现状（2026-12-25 r6/D6 拍板）：
# app automation-59bdf7a0 由用户在 Automations 页暂停（试点转正动作），本档转唯一派发；
# 暂停落地前与 app 档同刻双发由下载脚本实例锁+幂等兜底（已知限制 r6 I-6：该锁 kill -0
# 检查与写锁之间存在毫秒级 TOCTOU 窗口——下载脚本自注「锁龄不参与判定」，
# 单发串行下无实害，暂停后前提恢复）。
# 既有判定口径不变：结果看 ~/Library/Logs/qlib_data/download.log 与
# ~/.qlib/qlib_data/cn_data/calendars/day.txt 末行；本包装器只加一层本地留痕（exit 码+时间戳）
# 与失败状态文件（rc≠0 → <repo>/data/.state/launchd-failures.jsonl，r6 I-5/D5）。
set -u

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd -P)"
FAIL_FILE="$REPO/data/.state/launchd-failures.jsonl"
LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/qlib-download-$(date +%Y-%m).log"

# launchd 缺省 PATH 无 /opt/homebrew/bin——下载脚本依赖 aria2c（Homebrew），12-24 晚首run实案
export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"

exec >> "$LOG" 2>&1

echo "=== run $(date '+%F %T') launcher=launchd pid=$$ ==="
QDLIB_FORCE_CHECK=1 /bin/bash /Users/berton/github/Invest/qlib/scripts/auto_download_qlib_bin.sh
rc=$?
echo "=== done rc=${rc} ==="
if [ "$rc" -ne 0 ]; then
    mkdir -p "${FAIL_FILE%/*}" 2>/dev/null || true
    printf '{"ts":"%s","slot":"qlib-download","rc":%d,"log":"%s"}\n' \
        "$(date '+%F %T')" "$rc" "$LOG" >> "$FAIL_FILE" 2>/dev/null
fi
exit "$rc"
