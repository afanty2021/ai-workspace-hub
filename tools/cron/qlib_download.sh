#!/bin/bash
# qlib A 股行情下载 launchd 直跑包装器（21:00 主下载 / 23:00 失败重试两档共用本脚本）
# 迁移试点 2026-12-24（用户拍板「试点」）：与 app automation-59bdf7a0 并行双跑无害——
# 下载脚本内置实例锁（另一实例运行中=退出 benign）+ 幂等（数据已存在=跳过重复下载）。
# 既有判定口径不变：结果看 ~/Library/Logs/qlib_data/download.log 与
# ~/.qlib/qlib_data/cn_data/calendars/day.txt 末行；本包装器只加一层本地留痕（exit 码+时间戳）。
set -u

LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/qlib-download-$(date +%Y-%m).log"

# launchd 缺省 PATH 无 /opt/homebrew/bin——下载脚本依赖 aria2c（Homebrew），12-24 晚首run实案
export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:$PATH"

exec >> "$LOG" 2>&1

echo "=== run $(date '+%F %T') launcher=launchd pid=$$ ==="
QDLIB_FORCE_CHECK=1 /bin/bash /Users/berton/Github/Invest/qlib/scripts/auto_download_qlib_bin.sh
rc=$?
echo "=== done rc=${rc} ==="
exit "$rc"
