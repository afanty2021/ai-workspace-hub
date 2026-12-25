#!/bin/bash
# zcode 无头 prompt 运行器（LLM 档 launchd 迁移机械件，2026-12-24 试点第二层）
# 用法: run_zcode_prompt.sh <prompt-file> [label]
#   <prompt-file>  完整 prompt 文本文件（UTF-8）
#   [label]        日志名（缺省 prompt 文件名去扩展名）
# 行为: 动态解析 ~/.zcode/server/releases 最新 release，无头 -p 单 prompt 运行
#       （权限模式缺省 yolo，与 app automation 一致），输出+退出码落
#       ~/Library/Logs/ai-workspace-hub/headless-<label>-YYYY-MM.log。
# 互斥: 同 label 已有运行实例在跑时直接退出 9（flock）。
set -u

PROMPT_FILE="${1:?用法: run_zcode_prompt.sh <prompt-file> [label]}"
LABEL="${2:-$(basename "$PROMPT_FILE" .txt)}"
REPO=/Users/berton/Github/Invest/ai-workspace-hub
SERVER_ROOT="$HOME/.zcode/server/releases"
LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"

[ -f "$PROMPT_FILE" ] || { echo "prompt 文件不存在: $PROMPT_FILE" >&2; exit 8; }

REL="$(ls -t "$SERVER_ROOT" | head -1)"
NODE_BIN="$SERVER_ROOT/$REL/runtime/node"
CLI="$SERVER_ROOT/$REL/runtime/server-cli.js"
[ -x "$NODE_BIN" ] || { echo "node 不存在: $NODE_BIN" >&2; exit 8; }

mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/headless-$LABEL-$(date +%Y-%m).log"

# launchd 环境缺 app 注入的 ZCODE_* 变量——CLI 找不到 built-in provider config 即 1 秒即死
# （12-25 08:35 首 run 实案 rc=1：探针在会话内跑带全套 env 所以没暴露）。动态解析防更新换 hash 目录。
V2R="$HOME/.zcode/v2/runtime/provider"
BUILTIN_CFG="$(ls -t "$V2R"/darwin-aarch64/*/endpoint-*/zcode-builtin.json 2>/dev/null | head -1)"
[ -z "$BUILTIN_CFG" ] && BUILTIN_CFG="$V2R/bundled/zcode-builtin.json"
if [ -f "$BUILTIN_CFG" ]; then
    export ZCODE_BUILTIN_PROVIDER_CONFIG_FILE="$BUILTIN_CFG"
fi
[ -f "$HOME/.zcode/v2/provider_config.json" ] && export ZCODE_PERSONAL_PROVIDER_CONFIG_FILE="$HOME/.zcode/v2/provider_config.json"
export ZCODE_ENV=production ZCODE_RUNTIME_ENV=production

# 同 label 互斥锁（mkdir 原子锁，macOS 无 flock；10 分钟陈锁自破，防 launchd 补跑+手工双开）
LOCK_DIR="/tmp/zcode-headless-$LABEL.lock.d"
acquire_lock() {
    if mkdir "$LOCK_DIR" 2>/dev/null; then
        echo $$ > "$LOCK_DIR/pid"
        trap 'rm -rf "$LOCK_DIR"' EXIT
        return 0
    fi
    if [ -d "$LOCK_DIR" ] && [ -n "$(find "$LOCK_DIR" -mtime +10m 2>/dev/null)" ]; then
        echo "$(date '+%F %T') 陈锁自破（>10min）重入" >&2
        rm -rf "$LOCK_DIR"
        mkdir "$LOCK_DIR" 2>/dev/null && { echo $$ > "$LOCK_DIR/pid"; trap 'rm -rf "$LOCK_DIR"' EXIT; return 0; }
    fi
    echo "$(date '+%F %T') 同 label 实例在跑，退出 9" >&2
    return 9
}
acquire_lock || exit 9

exec >> "$LOG" 2>&1
echo "=== run $(date '+%F %T') launcher=headless label=$LABEL release=$REL pid=$$ ==="
cd "$REPO"
"$NODE_BIN" "$CLI" -p "$(cat "$PROMPT_FILE")" --cwd "$REPO" --no-color
rc=$?
echo "=== done rc=${rc} at $(date '+%F %T') ==="
exit "$rc"
