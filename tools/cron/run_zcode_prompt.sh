#!/bin/bash
# zcode 无头 prompt 运行器（LLM 档 launchd 迁移机械件，2026-12-24 试点第二层）
# 2026-12-25 r6 修复波：互斥锁两形态修根（I-1）+ 失败状态文件（I-5/D5）+ 模型面登记（I-2/D2）
# 2026-12-30：模型面钉档本机 oMLX（Q-20261230-01），机制见下方「模型面」段
# 2026-12-31：钉档模型改 Qwen4-35B-A3B-UD-Q4_K_M、effort=high（盘前/收盘两档统一）
# 用法: run_zcode_prompt.sh <prompt-file> [label]
#   <prompt-file>  完整 prompt 文本文件（UTF-8）
#   [label]        日志名（缺省 prompt 文件名去扩展名）
# 行为: 动态解析 ~/.zcode/server/releases 最新 release，无头 -p 单 prompt 运行
#       （权限模式缺省 yolo，与 app automation 一致），输出+退出码落
#       ~/Library/Logs/ai-workspace-hub/headless-<label>-YYYY-MM.log。
# 互斥: 同 label 已有运行实例在跑时直接退出 9（mkdir 原子锁，macOS 无 flock）。
#       陈锁判定=pid 存活+命令行核对（本脚本路径与 label 同现），锁龄不参与——
#       LLM 档正常时长 25~40 分钟，旧版 find -mtime +10m 会把健康锁强拆（r6 I-1b，
#       实案=eod 38 分钟/盘前 25 分钟；仓外 qlib 脚本自注「锁龄不参与判定」同判）。
#       SIGTERM/INT 先 kill 子进程再 wait 收割、然后清锁——旧版 EXIT trap 只删锁
#       且 r6 版 kill 后不 wait，子进程退出延迟内锁已消失、同 label 新触发可并发
#       重入（r6 I-1a 探针复现+r8 席 A E7 量化残余窗；12-25 13:00 install 循环
#       bootout 杀在跑盘前作业=该形态生产前科）。
# 模型面: 无头 -p 无 --model flag（CLI 0.18.4 实测，也无 ZCODE_MODEL env）。宿主
#       缺省模型的落点=personal provider config 信封内 config.defaultModelSelection
#       （bundle 证据: server-core.js「parsed.config.defaultModelSelection」/
#       「(await this.#personal.read()).defaultModelSelection」；12-25~12-28 实跑
#       缺省=GLM-5.4）。2026-12-30 起（Q-20261230-01）本 wrapper 派发的会话钉档到
#       本机 oMLX 模型（下方 CRON_MODEL_* 常量）：pin_cron_model.js 生成 cron 专用
#       副本 ~/.zcode/v2/provider_config.cron.<label>.json（0600，含明文 apiKey
#       严禁入仓；r9 M-6 加 label 后缀消跨档并发共享副本竞态）
#       并把 ZCODE_PERSONAL_PROVIDER_CONFIG_FILE 指过去——钉档只作用于本 wrapper 的
#       无头会话，交互会话仍读原文件不受影响；副本生成失败退回宿主缺省继续跑
#       （可用性优先，模型面不计入失败检出网）。app 档登记 GLM-5.3-Flash/max 与
#       实跑的历史偏离=r6 I-2/D2 双登记（queue Q-20261225-03）。
# 失败检出: rc≠0（含各拦截段 exit 8 与 TERM 143）追加一行 JSON 到
#       <repo>/data/.state/launchd-failures.jsonl（r6 I-5/D5，盘前 f 项
#       automation_runs_health.py 同扫此文件；旧版「wrapper 日志兜底」不是检出，本件才是）。
set -u

PROMPT_FILE="${1:?用法: run_zcode_prompt.sh <prompt-file> [label]}"
LABEL="${2:-$(basename "$PROMPT_FILE" .txt)}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd -P)"
REPO="$(cd "$SCRIPT_DIR/../.." && pwd -P)"
SERVER_ROOT="$HOME/.zcode/server/releases"
LOG_DIR="$HOME/Library/Logs/ai-workspace-hub"
LOG="$LOG_DIR/headless-$LABEL-$(date +%Y-%m).log"
FAIL_FILE="$REPO/data/.state/launchd-failures.jsonl"
CHILD_PID=""

record_failure() {  # $1=rc $2=stage；任何阶段失败都留一行，供 f 项扫描
    mkdir -p "${FAIL_FILE%/*}" 2>/dev/null || true
    printf '{"ts":"%s","slot":"%s","rc":%d,"stage":"%s","log":"%s"}\n' \
        "$(date '+%F %T')" "$LABEL" "$1" "$2" "$LOG" >> "$FAIL_FILE" 2>/dev/null || true
}

mkdir -p "$LOG_DIR"

[ -f "$PROMPT_FILE" ] || { echo "prompt 文件不存在: $PROMPT_FILE" >&2; record_failure 8 prompt-missing; exit 8; }

REL="$(ls -t "$SERVER_ROOT" | head -1)"
NODE_BIN="$SERVER_ROOT/$REL/runtime/node"
CLI="$SERVER_ROOT/$REL/runtime/server-cli.js"
[ -x "$NODE_BIN" ] || { echo "node 不存在: $NODE_BIN" >&2; record_failure 8 node-missing; exit 8; }
[ -f "$CLI" ] || { echo "server-cli.js 不存在: $CLI" >&2; record_failure 8 cli-missing; exit 8; }

# launchd 环境缺 app 注入的 ZCODE_* 变量——CLI 找不到 built-in provider config 即 1 秒即死
# （12-25 08:35 首 run 实案 rc=1：探针在会话内跑带全套 env 所以没暴露）。动态解析防更新换 hash 目录。
# r6 M-2：两路兜底都缺失时显式拦截落失败记录，不再静默放行给 CLI 死于不可读报错；
# ZCODE_ALLOW_NO_BUILTIN=1 可显式豁免（为未来 CLI 不再依赖该文件留逃生门）。
V2R="$HOME/.zcode/v2/runtime/provider"
BUILTIN_CFG="$(ls -t "$V2R"/darwin-aarch64/*/endpoint-*/zcode-builtin.json 2>/dev/null | head -1)"
[ -z "$BUILTIN_CFG" ] && BUILTIN_CFG="$V2R/bundled/zcode-builtin.json"
if [ -f "$BUILTIN_CFG" ]; then
    export ZCODE_BUILTIN_PROVIDER_CONFIG_FILE="$BUILTIN_CFG"
elif [ "${ZCODE_ALLOW_NO_BUILTIN:-0}" != "1" ]; then
    echo "provider config 缺失: $V2R 下既无 endpoint-*/zcode-builtin.json 也无 bundled/（显式拦截，旧版此处静默放行=12-25「1 秒即死」形态）" >&2
    record_failure 8 provider-config-missing
    exit 8
fi
# 模型面钉档（机制见头注「模型面」段）：副本生成失败退回宿主缺省继续跑，
# 不落失败记录——模型面不是作业成败面，f 项检出网只盯作业本身。
# 2026-12-31 用户点名：盘前/收盘两 LLM 档统一改 Qwen4-35B-A3B-UD-Q4_K_M，provider 不变
# 仍本机 oMLX（new-provider-2），effort=high——本模型档位选项只有 low/high/xhigh、无 medium
# （host provider_config modelConfigRules 实证）；回滚=改本三行或 CRON_MODEL_PIN=0。
# 历史：12-30 钉档 Muse-Glimmer-1.5-30B-QAD-INT4-MLX-4bit/low（Q-20261230-01），同日盘前档
# 两度分档（GLM-5.3-Flash/low 回滚→Muse-Glimmer/medium，Q-20261230-01 拍板回执+Q-20261230-02）；
# 12-31 起 case 分档段退役，两档同走下方缺省常量。
CRON_MODEL_PROVIDER="new-provider-2"
CRON_MODEL_ID="Qwen4-35B-A3B-UD-Q4_K_M"
CRON_MODEL_LEVEL="high"
CRON_MODEL_PIN=1         # 0=退回宿主缺省（GLM-5.4），不改代码可回滚
PERSONAL_CFG="$HOME/.zcode/v2/provider_config.json"
MODEL_FACE="host-default"
if [ -f "$PERSONAL_CFG" ]; then
    if [ "$CRON_MODEL_PIN" = "1" ] && \
        "$NODE_BIN" "$SCRIPT_DIR/pin_cron_model.js" \
            "$PERSONAL_CFG" "$HOME/.zcode/v2/provider_config.cron.$LABEL.json" \
            "$CRON_MODEL_PROVIDER" "$CRON_MODEL_ID" "$CRON_MODEL_LEVEL"; then
        export ZCODE_PERSONAL_PROVIDER_CONFIG_FILE="$HOME/.zcode/v2/provider_config.cron.$LABEL.json"
        MODEL_FACE="${CRON_MODEL_ID}(pin,level=${CRON_MODEL_LEVEL})"
    else
        if [ "$CRON_MODEL_PIN" = "1" ]; then
            echo "钉档副本生成失败，本次退回宿主缺省模型: $PERSONAL_CFG" >&2
        fi
        export ZCODE_PERSONAL_PROVIDER_CONFIG_FILE="$PERSONAL_CFG"
    fi
fi
export ZCODE_ENV=production ZCODE_RUNTIME_ENV=production

# 同 label 互斥锁（mkdir 原子锁，macOS 无 flock）
LOCK_DIR="/tmp/zcode-headless-$LABEL.lock.d"
acquire_lock() {
    if mkdir "$LOCK_DIR" 2>/dev/null; then
        echo $$ > "$LOCK_DIR/pid"
        return 0
    fi
    # 陈锁判定：pid 存活 + 命令行含本脚本路径与本 label；锁龄不参与（r6 I-1b）。
    # pid 文件缺失/不可读/进程不在/命令行不符（pid 复用）→ 一律陈锁自破重入。
    OLD_PID="$(cat "$LOCK_DIR/pid" 2>/dev/null || true)"
    OLD_CMD="$(ps -p "$OLD_PID" -o command= 2>/dev/null || true)"
    case "$OLD_PID $OLD_CMD" in
        *run_zcode_prompt.sh*$LABEL*)
            echo "$(date '+%F %T') 同 label 实例在跑（pid=${OLD_PID}），退出 9" >&2
            return 9 ;;
        *)
            echo "$(date '+%F %T') 陈锁自破重入（pid=${OLD_PID:-空} 不存活或非本脚本本 label 实例）" >&2
            rm -rf "$LOCK_DIR"
            if mkdir "$LOCK_DIR" 2>/dev/null; then
                echo $$ > "$LOCK_DIR/pid"
                return 0
            fi
            echo "$(date '+%F %T') 陈锁清除后重取锁失败（并发竞争），退出 9" >&2
            return 9 ;;
    esac
}
if acquire_lock; then
    trap 'rm -rf "$LOCK_DIR"' EXIT
    # r8 M-1：kill 后 wait 收割子进程再 exit——旧版无 wait 时锁随 EXIT trap 在
    # 子进程退出延迟内已消失，同 label 新触发可拿锁并发重入（r8 席 A E7 实证窗口
    # ≈子进程 TERM 退出延迟，亚秒级非零）；wait 挂到子进程真正退出，窗口闭合。
    # 已知限制：子进程若无视 TERM 则 wait 悬挂（launchd bootout 对进程组发
    # TERM，node 响应 TERM 退出，实战无悬挂先例；需要硬超时另议）。
    trap '[ -n "$CHILD_PID" ] && { kill "$CHILD_PID" 2>/dev/null; wait "$CHILD_PID" 2>/dev/null; }; record_failure 143 terminated; exit 143' TERM INT
else
    exit 9
fi

exec >> "$LOG" 2>&1
echo "=== run $(date '+%F %T') launcher=headless label=$LABEL release=$REL pid=$$ model=${MODEL_FACE}（模型面机制见头注） ==="
cd "$REPO"
"$NODE_BIN" "$CLI" -p "$(cat "$PROMPT_FILE")" --cwd "$REPO" --no-color &
CHILD_PID=$!
wait "$CHILD_PID"
rc=$?
echo "=== done rc=${rc} at $(date '+%F %T') ==="
[ "$rc" -ne 0 ] && record_failure "$rc" run
exit "$rc"
