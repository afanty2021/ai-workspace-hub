#!/bin/bash
# 评审沙箱搭建：主检出的本地克隆（HEAD=指定提交）+ APFS clone 叠加 gitignored 本地侧面（密钥文件不叠加）。
#
# 用法：
#   bash tools/review-infra/build_sandbox.sh <席名> [--dest <目录>] [--main <主检出>] [--head <提交>]
#        [--date YYYYMMDD] [--overlay-dirty] [--expect-file <相对路径>]... [--expect-list <清单文件>]
# 缺省：--dest=/tmp/maxreview-<date>-<席名>；--main=本仓仓根（按脚本位置推导）；--head=主检出当前 HEAD；
#       --date=今天。--expect-file 可重复；--expect-list 每行一个相对路径（# 开头为注释、空行忽略）。
#
# 叠加规则：
#   · 整目录叠加（克隆里只带得到入库文件）：data/ hypothesis/ evidence/ output/ wiki/ workspace/
#   · config/ 只叠 *.md（股票池等）；*.env / *.yaml 密钥不叠——自检要求沙箱 config 下这两类文件数为 0
#   · --overlay-dirty：把主检出未提交的改动（已跟踪文件的修改 + 未跟踪且未忽略的新文件）也叠进去，
#     用于评审尚未提交的修复波；沙箱 git status 会显示这些文件为已修改，自检行如实报数。
#     config/*.env、config/*.yaml 在这条通路也显式跳过——密钥不叠不依赖主检出 .gitignore 是否写全
#
# 主检出只读：本脚本对主检出只做读操作（git clone 读对象库、cp 读文件、git ls-files 读索引）。
# 沙箱内 origin 指向主检出路径——沙箱里的 origin/main 不能用来判断是否已推送，推送态须在主检出核。
# 沙箱里跑测试一律用 conda Quant-3.11 的 python，并带禁网护栏（见 README.md「解释器约束」）。
set -euo pipefail

usage() {
  # 用法说明；$1=退出码
  sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

need_arg() {
  # $1=选项名 $2=剩余参数个数（含选项自身，故须 ≥2）
  [ "$2" -ge 2 ] || { echo "选项 $1 缺值" >&2; exit 2; }
}

if [ $# -eq 0 ]; then usage 2; fi
if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then usage 0; fi
SEAT="$1"
case "$SEAT" in -*) echo "第一个参数须是席名（A|B|C…），收到：$SEAT" >&2; exit 2 ;; esac
shift

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MAIN="$(cd "$HERE/../.." && pwd)"
DEST="" HEAD="" DATE="$(date +%Y%m%d)" OVERLAY_DIRTY=0
EXPECT_FILES=()
EXPECT_LISTS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dest) need_arg "$1" $#; DEST="$2"; shift 2 ;;
    --main) need_arg "$1" $#; MAIN="$2"; shift 2 ;;
    --head) need_arg "$1" $#; HEAD="$2"; shift 2 ;;
    --date) need_arg "$1" $#; DATE="$2"; shift 2 ;;
    --overlay-dirty) OVERLAY_DIRTY=1; shift ;;
    --expect-file) need_arg "$1" $#; EXPECT_FILES+=("$2"); shift 2 ;;
    --expect-list) need_arg "$1" $#; EXPECT_LISTS+=("$2"); shift 2 ;;
    -h|--help) usage 0 ;;
    *) echo "未知参数：$1" >&2; usage 2 ;;
  esac
done

git -C "$MAIN" rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "主检出不存在或不是 git 仓：$MAIN" >&2; exit 2; }
[ -n "$HEAD" ] || HEAD="$(git -C "$MAIN" rev-parse HEAD)"
WANT="$(git -C "$MAIN" rev-parse --verify --quiet "$HEAD^{commit}")" || { echo "主检出里找不到提交：$HEAD" >&2; exit 2; }
[ -n "$DEST" ] || DEST="/tmp/maxreview-$DATE-$SEAT"
SB="$DEST"

if [ -e "$SB" ]; then echo "已存在：${SB}（不覆盖，先人工确认再删）" >&2; exit 1; fi   # 变量一律加花括号：bash 3.2 会把紧邻的全角字符并进变量名
mkdir -p "$SB/out"
git clone -q "$MAIN" "$SB/hub"
git -C "$SB/hub" -c advice.detachedHead=false checkout -q "$WANT"
ACTUAL="$(git -C "$SB/hub" rev-parse HEAD)"
[ "$ACTUAL" = "$WANT" ] || { echo "HEAD=$ACTUAL ≠ 期望 $WANT" >&2; exit 1; }

# 拷贝能力探测：APFS clonefile（cp -c，同卷零拷贝）可用则用，否则回退普通拷贝；探测失败原因照实打印不吞
CP_OPTS=()
PROBE_SRC="$(git -C "$MAIN" ls-files | head -n 1)"
if [ -n "$PROBE_SRC" ] && PROBE_ERR="$(cp -c "$MAIN/$PROBE_SRC" "$SB/.cp_probe" 2>&1)"; then
  rm -f "$SB/.cp_probe"; CP_OPTS=(-c); CP_MODE="APFS clonefile（cp -c）"
else
  CP_MODE="普通拷贝（cp -c 不可用：${PROBE_ERR:-主检出无入库文件可探测}）"
fi

# 本地侧面叠加（一律「源/. → 目标/」合并形态：目标目录在克隆里已存在也合并、不嵌套）
overlay_dir() {
  # $1=主检出下的目录名；主检出没有该目录就跳过
  [ -d "$MAIN/$1" ] || return 0
  mkdir -p "$SB/hub/$1"
  cp -R ${CP_OPTS[@]+"${CP_OPTS[@]}"} "$MAIN/$1/." "$SB/hub/$1/"
}
for d in data hypothesis evidence output wiki workspace; do overlay_dir "$d"; done
# A-M8（2026-12-07 评审）：macOS 桌面残留 .DS_Store 不进沙箱
DSSTORE=$(find "$SB/hub" -name .DS_Store -type f 2>/dev/null | wc -l | tr -d ' ')
if [ "$DSSTORE" -gt 0 ]; then find "$SB/hub" -name .DS_Store -type f -delete; fi
mkdir -p "$SB/hub/config"
CONFIG_MD=0
if [ -d "$MAIN/config" ]; then
  # 只叠 md；*.env / *.yaml 密钥不叠
  for f in "$MAIN"/config/*.md; do
    [ -f "$f" ] || continue
    cp ${CP_OPTS[@]+"${CP_OPTS[@]}"} "$f" "$SB/hub/config/"
    CONFIG_MD=$((CONFIG_MD + 1))
  done
fi

DIRTY_N=0
if [ "$OVERLAY_DIRTY" -eq 1 ]; then
  while IFS= read -r rel; do
    [ -n "$rel" ] || continue
    [ -f "$MAIN/$rel" ] || continue                      # 已删除的文件不叠（沙箱里保留 HEAD 版本）
    case "$rel" in
      config/*.env|config/*.yaml) continue ;;            # 密钥不叠：不依赖主检出 .gitignore 是否写全
    esac
    mkdir -p "$SB/hub/$(dirname "$rel")"
    cp ${CP_OPTS[@]+"${CP_OPTS[@]}"} "$MAIN/$rel" "$SB/hub/$rel"
    DIRTY_N=$((DIRTY_N + 1))
  done < <(git -C "$MAIN" -c core.quotePath=false ls-files -m -o --exclude-standard)
fi

# 自检
echo "HEAD=$(git -C "$SB/hub" rev-parse --short HEAD)  branch=$(git -C "$SB/hub" rev-parse --abbrev-ref HEAD)"
echo "cp=$CP_MODE"
echo "origin.url=$(git -C "$SB/hub" remote get-url origin)   （= 主检出路径；沙箱内 origin/main 不可用于判断是否已推送）"
echo "tracked_dirty_overlay=$DIRTY_N$([ "$OVERLAY_DIRTY" -eq 1 ] || echo '（未开 --overlay-dirty；评审对象=已提交的 HEAD）')"
echo "tracked_dirty=$(git -C "$SB/hub" status --short | grep -v '^??' | wc -l | tr -d ' ')  untracked=$(git -C "$SB/hub" status --short | grep '^??' | wc -l | tr -d ' ')"
SECRETS=$(find "$SB/hub/config" -maxdepth 1 \( -name '*.env' -o -name '*.yaml' \) 2>&1 | wc -l | tr -d ' ')
echo "config_md_overlay=$CONFIG_MD  secrets_in_sandbox=$SECRETS  （后者须为 0）"
[ "$SECRETS" -eq 0 ] || { echo "SELF CHECK FAILED：密钥文件进了沙箱" >&2; exit 1; }

# I-12/D6（2026-12-07 评审）：叠加面凭据样式扫描——secrets_in_sandbox 只查 config/ 文件名，
# 盖不住「本地侧产物里嵌着含密钥 URL」的形态（首案=运行账本/日快照 missing 原因串里的
# EODHD api_token）。只报文件数、绝不回显命中内容；只扫叠加面（克隆侧 tests 夹具里有假钥匙
# 串，会污染信号）。用户拍板「存量先不动」期间 >0 不拦建——写入端已脱敏，存量清理后应归零。
# 12-09 评审 D6/friction：12-07 落地的写入端脱敏把值掩成 `[REDACTED]`（保参数名便于排障），
# 上面的粗扫把占位符也计命中→基线每交易日 +1、「归零即完成」信号到不了零。改两段式：
# 文件命中粗样后，逐文件复核「存在一条值不是占位符的命中」才计 1（占位符-only 文件不计）。
# 限制：同一行内「真值+占位符」混合的行按占位符行剔除（实践中不出现）；selfcheck 夹具
# 两端对照=真值文件计 1、占位符-only 文件不计。
CRED_SCAN=""
for d in data hypothesis evidence output wiki workspace config; do
  [ -d "$SB/hub/$d" ] && CRED_SCAN="$CRED_SCAN $SB/hub/$d"
done
CRED_FILES=0
if [ -n "$CRED_SCAN" ]; then
  # shellcheck disable=SC2086 — 沙箱路径自建无空格，按词展开即各目录一个参数
  # 2026-12-07 复查 r2 M-2：去掉 2>/dev/null——grep 异常不得静默吞（零命中须自证纪律内化）；
  # 扫描只报数不拦建，夹具端到端 credential_hits_in_overlay=1 为阳性对照。
  CRED_PAT='[?&][A-Za-z0-9_.-]*(api_?token|api_?key|token|secret|password|key|auth|credential)[A-Za-z0-9_.-]*='
  for _f in $(grep -rIlE "$CRED_PAT" $CRED_SCAN); do
    # 第二段用 -c 计数不用 -q：-q 命中即提前退出，pipefail 下会把上游 grep 的
    # SIGPIPE(141) 当成「无未脱敏命中」，大文件（28MB run-log）必现误判为占位符-only
    # （12-09 真实仓验证抓出）；-c 消费全部输入，无早退竞态。
    # 另有 grep -c 计数为 0 时 exit 1：本脚本 set -euo pipefail 下命令替换非零退出
    # 会中止整个沙箱构建（selfcheck 夹具 redacted-only.csv 首个 kept=0 文件必现，
    # 12-09 夹具验证抓出）；故尾部 || true——-c 已把计数写到 stdout，|| true 不改值。
    _kept=$(grep -hE "$CRED_PAT" "$_f" | grep -cvE '=\[REDACTED\]($|[^A-Za-z0-9_.-])' || true)
    if [ "${_kept:-0}" -gt 0 ]; then
      CRED_FILES=$((CRED_FILES + 1))
    fi
  done
fi
echo "dsstore_removed=$DSSTORE  credential_hits_in_overlay=$CRED_FILES  （后者只报数不拦建：存量先不动拍板，占位符 [REDACTED] 不计；命中文件清单可用同款 grep 自查，不得整行摘录）"

check_file() {
  # $1=相对路径
  if [ -f "$SB/hub/$1" ]; then echo "  ok  $1"; else echo "  MISSING $1"; MISSING=1; fi
}
MISSING=0
for f in ${EXPECT_FILES[@]+"${EXPECT_FILES[@]}"}; do check_file "$f"; done
for lst in ${EXPECT_LISTS[@]+"${EXPECT_LISTS[@]}"}; do
  [ -f "$lst" ] || { echo "  MISSING 清单文件 $lst"; MISSING=1; continue; }
  while IFS= read -r line; do
    line="${line%%#*}"
    line="$(printf '%s' "$line" | tr -d '[:space:]')"
    [ -n "$line" ] || continue
    check_file "$line"
  done < "$lst"
done
[ $MISSING -eq 0 ] || { echo "SELF CHECK FAILED" >&2; exit 1; }
echo "SANDBOX_BUILT $SB"
# r9 修根（2026-12-31 用户拍板①）：构建完成即提示推送态禁判——环境层兜底，覆盖「席位没读任务书」形态
echo "⚠️ 推送态/远端状态禁判：沙箱 origin=主检出路径，沙箱内 origin/main 非真实 remote——是否已推送一律由协调者主检出 SSH 直连核（git ls-remote origin main），勿在沙箱内判（README「任务书硬提示」；r9 两席踩坑首案）"
