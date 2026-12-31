# review-infra：评审基建（禁网护栏 + 沙箱 + 自检）

max 评审席位用的三件套。2026-12-05 之前每次评审都落 `/tmp/coordinator-<日期>/`、靠记忆续接，
解释器约束没有固化位——本目录是固化位（首案：2026-12-05 max 评审，Q-20261205-05 D4）。

| 文件 | 作用 |
|---|---|
| `guard/sitecustomize.py` | 禁网护栏：经 `PYTHONPATH` 让解释器启动时自动加载，拦截非回环的 socket 连接、DNS 解析与 UDP sendto |
| `guarded.sh` | 护栏包装：给一条命令带上护栏（省掉每条命令手写三个环境变量） |
| `build_sandbox.sh` | 沙箱搭建：主检出的本地克隆 + APFS clone 叠加 gitignored 本地侧面，密钥不叠，带自检 |
| `guard_selftest.py` | 护栏自检：拦截面必须抛 `REVIEW_NONET`、回环与 AF_UNIX 必须放行；**必须带护栏跑** |
| `selfcheck.py` | 一键自检五项（护栏带/不带、`guarded.sh`、脚本语法、夹具仓实搭） |
| `../../tests/test_review_infra.py` | 10 例测试，复用 `selfcheck.py` 的检查函数；另含自检探针地址的保留段源码锁（`guard_selftest.py` 代码串里的 IP 须在 RFC 5737 段、`HOST_*` 须 `.invalid`） |

## 标准流程

```bash
# 0. 自检（主检出，cwd=仓根）
conda run -n Quant-3.11 python tools/review-infra/selfcheck.py

# 1. 搭沙箱（席 A）。--head 缺省=主检出当前 HEAD；必检文件按本次评审范围列，可重复或给清单
bash tools/review-infra/build_sandbox.sh A \
  --head <被评审的提交> \
  --expect-file <相对路径> \
  --expect-list <清单文件>          # 每行一个相对路径，# 开头为注释
#    评审尚未提交的修复波：加 --overlay-dirty

# 2. 席位每条 Python 命令都经 guarded.sh（= PYTHONPATH=<本目录>/guard + REVIEW_NONET_LOG + PYTHONDONTWRITEBYTECODE=1）
PY=<conda Quant-3.11 环境的 python 绝对路径>     # conda run -n Quant-3.11 which python
SB=/tmp/maxreview-<date>-A
bash tools/review-infra/guarded.sh "$SB" --cwd "$SB/hub" -- "$PY" -m pytest tests -q
bash tools/review-infra/guarded.sh "$SB" -- "$PY" "$SB/scripts/x.py"

# 3. 收席
wc -l "$SB/nonet.log"               # 须为 0 行；非 0 = 有命令尝试过外联，逐条对账
```

沙箱缺省落 `/tmp/maxreview-<date>-<席名>`；`/tmp` 可能被系统清理，重要结论以评审报告为准。

## 解释器约束（硬规则）

- **护栏下全程用 conda Quant-3.11 的 python。** 护栏靠 `PYTHONPATH` 注入 `sitecustomize`，会遮蔽解释器自带的
  `sitecustomize`——Homebrew python3 被遮蔽后 pytest 报 `No module named` 假红（2026-12-05 评审首见）。
- 看到 `GUARD_NOT_LOADED` 先查 `PYTHONPATH` 与解释器，不要换成 Homebrew python3 去试。
  `guard_selftest.py` 在护栏未加载时直接 exit 2，不做任何联网尝试。
- 直接用解释器绝对路径而不是 `conda run`：`conda run` 不透传 stdin（仓规：脚本落文件再跑，本就如此）。
- 子代理跑脚本带 `PYTHONDONTWRITEBYTECODE=1`（`guarded.sh` 已内置）。

## 任务书硬提示（硬规则，2026-12-31 r9 修根）

席位任务书由协调者逐次评审现写（仓内无模板文件），**必含以下硬提示、原文照抄**：

> **推送态与远端状态一律由协调者主检出 SSH 直连核**（`git ls-remote origin main`、
> `git log origin/main..HEAD`）。沙箱内 `origin` 指向主检出路径，沙箱里的 `origin/main`
> 不是真实 github remote——**席位勿在沙箱内判推送态**：`git rev-parse HEAD origin/main`、
> `git log origin/main..HEAD` 等一切远端状态查询同此禁判；需要推送态结论时写
> 「待协调者主检出核」，不得自行下结论。

- 背景：沙箱 origin 推送态陷阱已两案复发——README 与 build_sandbox.sh 头注均已明文记载，
  r9 两席仍在沙箱内判并双双误判「已推送」（friction-log 2026-12-31 条）。文档护栏在场、
  实操未内化=纯文档修根已失败一次，故本修根双层：①本段任务书硬提示，覆盖席位判推送态的
  三形态（rev-parse 直判 / `log origin/main..HEAD` 空判 / 报告措辞「已在 origin/main」）；
  ②build_sandbox.sh 构建完成时 echo 机械提示（环境层兜底，覆盖「席位没读任务书」形态——
  r9 失败模式正是文档在场未内化）。
- 协调者回收时照例主检出 SSH 复核（r9 报告 §〇 先例）；席位报告出现沙箱内推送态结论=违例，
  协调者勘正并回写报告。

## 护栏覆盖面

- **拦**：`connect` / `connect_ex` / `getaddrinfo` / `gethostbyname` / `gethostbyname_ex` / `gethostbyaddr` /
  `sendto` / `getnameinfo`（反向解析也走 DNS，2026-12-07 A-I4② 入面），
  非回环且非 AF_UNIX 的一律抛 `OSError(REVIEW_NONET: ...)` 并往 `REVIEW_NONET_LOG` 记一行。
  先判后连：拦截发生在真正发包之前。
- **放行**：回环/未指定地址（`127.0.0.0/8`、`::1`、`::`、`0.0.0.0`、`None`、空串）、字面
  `localhost` 与 AF_UNIX——`tests/test_feishu_notify.py` 的本机 mock server 走 127.0.0.1。
  例外面不覆盖 `getnameinfo`：它按整体入参判，sockaddr 元组字符串化后不是 IP 字面量——
  即便解析回环地址也拦（2026-12-07 复查 r2 M-3 补注；方向安全=过度拦截，现测试面未触反向解析）。
  判定顺序是**先按 `ipaddress.ip_address` 解析再判回环**：解析不出 IP 的主机名一律拦——
  `127.evil.com` 这类伪装主机名借 `startswith("127.")` 过闸的形态已被堵死（2026-12-07 I-6，
  guard_selftest 有专门一发，探针名为保留域名 `127.evil.invalid`）。
- **自检探针用保留段地址（2026-12-10 修根）**：`guard_selftest.py` 的探针 IP 一律取 RFC 5737 TEST-NET
  （`192.0.2.1` / `198.51.100.1` / `203.0.113.1`）、域名取 RFC 2606 `.invalid`，直连探针带 2 秒超时。
  理由：「未加载即退出」只挡得住护栏缺席，挡不住**护栏在却坏了**——而那正是自检要抓的形态；探针若写真实
  公网地址，护栏一失守自检自己就成了外联源（首案：12-10 协调者跑「恒豁免」变异，旧探针对
  93.184.216.34:80 / 223.5.5.5:53 发起了真实连接尝试，本机有东财域 IP 封禁在身）。
  **变异验证不要跑「让护栏整体失效」的变异**（恒豁免、删包装）——那等于无护栏跑自检；「护栏失效能否被
  检出」留给 CI 或隔离网络环境。
- **AF_UNIX 容缺与豁免的写法（Q-20261209-11）**：Windows 的 `socket` 没有 `AF_UNIX`——护栏用模块级
  `_AF_UNIX = getattr(socket, "AF_UNIX", None)` 容缺（硬引会在包装函数里抛 `AttributeError`）。豁免只作
  豁免不作闸门（`_exempt_unix`：平台有 AF_UNIX **且**本 socket 是 UNIX 域才豁免，其余一律过闸）——
  Windows 上豁免恒假，connect/connect_ex/sendto 三面照常检查。首版把豁免写成了闸门条件
  （`_AF_UNIX is not None and family != _AF_UNIX`），Windows 上恒假=三面整体短路成永不检查，CI 实测
  真外联 `TimeoutError(10060)` + 双 `[LEAK]`（`6fae09a` 引入、`c2ab113` 修根）。**这个取反在 POSIX 上
  行为等价，本机其余用例全过、证不出来**；`guard_selftest.py` 末段的「模拟 Windows AF_UNIX 缺席」三面
  （重绑 `sitecustomize._AF_UNIX=None` 后 connect/connect_ex/sendto 须 `REVIEW_NONET`，finally 还原）
  是它在任何平台能红的唯一本地锁（2026-12-10 评审席 B 复合变异实证：删模拟 + 回灌取反 → rc=0 零 LEAK）。
- **不拦**（任务书须另行禁止）：curl/wget 等子进程的外联、`sendmsg`、原始套接字、
  **`import _socket` 直用 C 层类型**（`_socket.socket.connect` 仍是原始实现；包装只换
  `socket.socket` 层——guard_selftest 首行恰好借这一点探测护栏是否加载，2026-12-07 A-I4①
  定性为文档化限制而非继续包装）。
- 入仓版相对 12-05 现场实战版（三席 `nonet.log` 均零行）的差异：新增 `sendto` 拦截与「未加载即退出」闸门，
  其余逻辑一致。

## 沙箱语义

- **内容**：主检出的本地克隆（HEAD=`--head`）+ gitignored 本地侧面——`data/ hypothesis/ evidence/ output/ wiki/ workspace/`
  整目录叠加，`config/` 只叠 `*.md`。目标目录在克隆里已存在时合并、不嵌套。
- **密钥**：`config/*.env`、`config/*.yaml` 两条通路都不叠（`--overlay-dirty` 显式跳过，不依赖主检出
  `.gitignore` 写全）；自检要求数量为 0，否则 `SELF CHECK FAILED`。「密钥零外泄」的说法据此收窄：
  它只覆盖**密钥文件**——本地侧产物内嵌凭据串（如账本/日快照 missing 原因串里的含密钥 URL）是另一种形态。
- **凭据样式扫描（2026-12-07 I-12/D6）**：叠加面六目录+`config/*.md` grep 凭据查询串样式，自检行
  `credential_hits_in_overlay=<文件数>` 如实报数、只报数不回显内容；「存量先不动」拍板下 >0 不拦建
  （写入端已脱敏，存量清理后应归零）。12-07 首测真实仓=19 个文件命中（运行账本+日快照存量）。
  **两段式口径（2026-12-09 包④，12-09 评审 r2 m29 补记）**：文件粗样命中后逐文件复核「存在一条值
  不是 `[REDACTED]` 占位符的命中」才计 1——占位符-only 文件不计（写入端脱敏后的形态）；第二段
  计数用 `grep -c`+尾部 `|| true`（`-q` 早退撞 pipefail SIGPIPE 假阴性、`-c` 零计数 exit 1 撞
  `set -e`，见包④ 条目）。新口径真实工作区命中 20=存量基线；引用命中数先确认所用版本口径，
  「+1/交易日」误读即源于拿旧口径数对新口径产物。
- 叠加剔除 `.DS_Store`（自检行 `dsstore_removed`，A-M8）。
- **推送态**：沙箱内 `origin` 指向主检出路径，沙箱里的 `origin/main` 不能用来判断是否已推送——
  推送态须在主检出用 SSH 直连核。
- **`--overlay-dirty`**：把主检出未提交的改动（已跟踪文件的修改 + 未跟踪且未忽略的新文件）叠进去，
  评审修复波用；自检行 `tracked_dirty_overlay` 如实报数。不开时评审对象=已提交的 HEAD。
- 目标目录已存在直接拒建、不覆盖；删沙箱须人工确认。
- 对主检出只读：`git clone` 读对象库、`cp` 读文件、`git ls-files` 读索引。

## 已知坑（都踩过）

- bash 3.2（macOS 自带）会把紧邻变量的全角字符并进变量名：`$SB（` 报 unbound variable。脚本内变量一律 `${VAR}`。
- `cp -c`（APFS clonefile）只在 macOS 同卷可用；脚本自动探测，不可用回退普通拷贝并打印原因。
- `--expect-list` 会去掉每行全部空白，不要写带空格的路径。
- 账号级限额下三席串行、不并发（评审协调者纪律，脚本不管）。
- 改护栏的 `_AF_UNIX` / `_exempt_unix` 逻辑后必跑 `guard_selftest.py`（含末段缺席模拟）——Windows 腿的错
  在 macOS 上没有任何其余测试会红（`6fae09a` / `c2ab113`，Q-20261209-11）。

## 自检

- 一键：`conda run -n Quant-3.11 python tools/review-infra/selfcheck.py`——五项，任一失败 exit 1。
- 测试：`tests/test_review_infra.py`；CI 的 Windows 腿与缺 bash/git 的环境跳过沙箱项，护栏项照跑；
  本机可跑时沙箱项出现 SKIP 按 FAIL 计（2026-12-07 I-7，原实现 SKIP 计 PASS）。
- 变异验证（2026-12-05，五发全红）：检测器 LEAK 路径、护栏抛错类型、护栏缺 `sendto` 包装、
  沙箱密钥跳过被删、变量未加花括号——任一弄坏，自检都必须报 FAIL。
