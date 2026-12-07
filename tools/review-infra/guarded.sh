#!/bin/bash
# 护栏包装：给一条命令带上禁网护栏，省掉每条命令手写三个环境变量。
#
# 用法：
#   bash tools/review-infra/guarded.sh <沙箱目录> [--cwd <目录>] -- <命令...>
# 等价于：
#   PYTHONPATH=<仓根>/tools/review-infra/guard REVIEW_NONET_LOG=<沙箱>/nonet.log \
#   PYTHONDONTWRITEBYTECODE=1 <命令...>
# REVIEW_NONET_LOG 已设置时沿用（多次调用追加写同一日志）；PYTHONPATH 里已有的路径排在护栏之后。
# 解释器：护栏下用 conda Quant-3.11 的 python（Homebrew python3 会被护栏遮蔽自带的 sitecustomize，
# pytest 报 No module named 假红——见 README.md「解释器约束」）。
set -euo pipefail

usage() {
  sed -n '2,/^set -euo/p' "${BASH_SOURCE[0]}" | sed '$d' | sed 's/^# \{0,1\}//'
  exit "${1:-0}"
}

# A-M9：无参属误用不是求助——rc=2；只有 -h/--help 才 rc=0（原实现无参也 exit 0，
# 脚本链里 guarded.sh 空参被当成功，护栏没包上还照常往下走）
if [ $# -lt 1 ]; then
  usage 2
elif [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
  usage 0
fi
SB="$1"
shift
CWD=""
if [ "${1:-}" = "--cwd" ]; then
  [ $# -ge 2 ] || { echo "--cwd 缺目录参数" >&2; exit 2; }
  CWD="$2"
  shift 2
fi
if [ "${1:-}" != "--" ]; then echo "缺 -- 分隔符：guarded.sh <沙箱目录> [--cwd <目录>] -- <命令...>" >&2; exit 2; fi
shift
[ $# -ge 1 ] || { echo "-- 后缺命令" >&2; exit 2; }

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$SB"
export PYTHONPATH="$HERE/guard${PYTHONPATH:+:$PYTHONPATH}"
export REVIEW_NONET_LOG="${REVIEW_NONET_LOG:-$SB/nonet.log}"
export PYTHONDONTWRITEBYTECODE=1
if [ -n "$CWD" ]; then
  cd "$CWD"
fi
exec "$@"
