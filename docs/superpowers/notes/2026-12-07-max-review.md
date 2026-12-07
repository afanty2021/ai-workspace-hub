# 2026-12-07 max 评审：七笔（d48cff1..9594c97）+ 本地侧产物（截至 10:05 快照）

> 评审日期：2026-12-07（用户点名「max 评审近期变更」）｜协调者会话 09:50 起（11:07 席 C 撞账号级限额中断，18:36 续跑）｜queue：Q-20261207-02
> 状态：**评审完成、待拍板**（定稿 0 Critical / 13 Important / 21 Minor——With fixes；修复未动手；报告未提交、未推送——提交须用户点名）

## 一、范围判定

- 尚未经 max 评审的提交区间 = `d48cff1..9594c97` 七笔（12-05 max 评审修复波拆包①~⑥ + 上轮报告入库）：`81dc66d` 包① 数据工具腿（`price_windows.py` 52 周窗 + `valuation_percentile.py`）／`c6c30ba` 包② 研究通路窗口读数接线／`c39d315` 包③ 评审基建入仓 `tools/review-infra`／`30658cc` 包④ 知识卡勘正／`a5df8bc` 包⑤ 研究通路两条硬规则纪律／`5724843` 包⑥ 协议四处同源补一句／`9594c97` 12-05 评审报告入库。
- 推送态在主检出直查（`ls-remote`，绕开全局 `insteadOf` 改写）：评审开始时远端 main = `9594c97` = 本地 HEAD，范围内七笔已全部在远端。报告定稿时本地领先远端 1 笔 `9767a7c`（12-07 16:05，范围外，见十一节）。
- 本地侧产物（12-05 15:12 之后，以 12-07 约 10:05 的冻结快照为准）：12-06 周末批次账本（18:10 盘后批量、18:25 美元流动性档）、12-07 盘前日报、queue / active-context / friction-log 更新、gpcw 财务快照与跨资产序列的重写。快照之后产生的收盘批次产物不在本轮范围（十一节单列）。

## 二、方法

三席串行（账号级 5 小时总量限额下不并发）+ 协调者逐条回源独立复现。协调者开席前另备独立线索（`coordinator-clues.md`，不透露给席位），回报后交叉比对。

| 席 | 范围 | 用量 | 交稿 | 协调者回源后定稿 |
|---|---|---|---|---|
| A | 代码席：包①③（两个数据工具 + 评审基建）+ 七笔提交卫生（声明↔树、逐提交测试数、变异） | 15.23M tokens / 127 tool uses / 31.8 分钟 | 0C / 6I / 9M，With fixes | A-I3 撤销、A-I4 拆分后 5I；A-M7 并入 I-3；Minor 12 条 + 协调者补充 1 条 |
| B | 文档 / 知识卡席：包②④⑤⑥⑦（上轮 12I+19M 处置逐条核、数字重导、残留扫描、协议同源） | 18.70M tokens / 124 tool uses / 27.5 分钟 | 0C / 1I / 7M，With fixes | B-I1 = I-4；B-M4 并入 I-2、B-M2 / B-M3 并入 I-3、B-M7 不计；余 3M |
| C | 本地侧 / 生产席：12-07 盘前日报、周末批次与账本、状态面、prompt↔文档↔产物一致性 | 9.75M tokens / 51 tool uses / 15.3 分钟（续跑段；首段 11:01–11:07 撞限额） | 0C / 4I / 5M，Yes (with fixes) | C-I1~I-4 = I-8~I-11（C-I3 勘正加重）；C-M1~M5 成立 |

基建：沙箱用入仓的 `tools/review-infra/build_sandbox.sh` 搭建（HEAD=`9594c97` 本地克隆 + APFS clonefile 叠加 gitignored 本地侧面；`config/*.env`、`*.yaml` 不复制，自检 `secrets_in_sandbox=0`），三席同一快照；一切 Python 经 `guarded.sh` 护栏（Quant-3.11 解释器）。逐提交健康检查由协调者在独立克隆经护栏跑 `check_commit_health.py --full --ruff`：**七笔全绿**（`81dc66d`/`c6c30ba` 各 1517 passed / 12 skipped，`c39d315`→`9594c97` 各 1523 / 12；ruff 0 错；`nonet.log` 不存在=零拦截）。

协调者联网一手源抽查（主会话、不走护栏）：12-07 盘前日报隔夜头条事实——标普 7297.07 / −1.47%、道指 50760.79 / −396.08 / −0.77%、纳指 24186.78 / −2.37%、NVDA 138.81 / −7.81%、11 月非农 −6K（道琼斯共识 +86K）、BLS 修订 9 月 +3K / 10 月 +144K、三个月均值 +4.7 万——**全部逐字对上**（CNBC / BLS / ETF.net / Motley Fool）。

## 三、结论

**0 Critical / 13 Important / 21 Minor —— With fixes（不阻断）。**

- 修复波七笔本身质量高：声明↔树逐条可对、逐提交全绿；两个数据工具的读数口径经独立 oracle 全量对拍零不一致；上轮 31 条处置 + 7 处残留全部如声明落地。
- Important 分三层：
  - **读数口径与数据生产**（I-1~I-7，席 A / B）：都落在「下一位使用者会不会误用」——最新值不带日期锚、缓存无写端、回源工具与在案读数不同口径（不复权 vs qfq）、代理口径被写成公司口径、week52 测试零锁、护栏与自检的两处逻辑洞。
  - **盘前日报的即兴面**（I-8、I-9，席 C）：读数行与派生涨跌幅从上一份日报转抄、而不是取序列现值复算——货币ETF 行陈旧一个交易日且标签为假（2/2 系统性），伦敦金把两日累计 +3.7% 标成周五单日（真值 +1.6%，外部源一致）。
  - **账本与安全网**（I-10~I-13）：已 close 的日报与证据卡被评审修复改写却没走 amend——同族第 4 簇，仓内自带的 `run_archive.py verify` 一跑即红却没接进任何例行闸门（席 C）；运行账本与日快照明文落盘一把 API 钥匙、每周冻结巡检 12-02 起停用无留痕（协调者补充）；项目级拍板项只留在 friction-log（席 C）。
- 生产面整体正常：账本 527 行配对零缺、哈希链零断；窗口内 data-close 目标哈希 8/8 与现值一致；12-07 盘前日报隔夜头条事实全部一手源核实，席位点名的 5 条联网复核项 4 条对上、1 条记观察。
- 最该先处理：I-12（换钥匙，一个动作让已落盘的值作废）与 I-4 / I-8 / I-9（三处错读数已在推送出去的报告或研究底稿里）。

## 四、Important（逐条经协调者回源复现；标「合并」者为协调者跨席合成）

**I-1（A-I1）｜`valuation_percentile.py:97-101`｜末行字段为空时「最新值」静默回退旧值，不带日期锚**
- 现象（席 A 实测 `out/p2-boundaries.txt` 形态 1；协调者读码复核）：`valued` 剔掉空值后 `current = valued[-1][1]`、`item["last"]` 同源，`as_of` 却取缓存末行日期。构造三行缓存、末行 `pe_ttm` 为空 → `as_of=2026-12-04`，markdown 表头「截至 2026-12-04」下渲染 `PE (TTM) | 41.00 | 100.0%`，41.00 实为 12-03 的值；JSON 的 `last` 没有日期字段。
- 为什么重要：亏损期 PE-TTM 为空是常态输入。使用者照 `research.md:104` 回源取数，会把前一日 PE 当当日读数落纸——与上轮 I-12（读数不带日期锚）同族。窗起点也锚在缓存末行（:104），与「最新值」的真实日期错位。
- 建议修法：`item` 增 `last_date`（`valued[-1][0]`），markdown「最新值」格带日期（如 `41.00@2026-12-03`）；`as_of` 与 `last_date` 不同日时加一行陈旧提示；补一例「末行字段空」测试。
- 证据：`/tmp/maxreview-20261207-A/out/p2-boundaries.txt`、`scripts/p2_valuation_boundaries.py`。

**I-2（A-I2 + B-M4）｜估值缓存写端无固化位——读端口径钉住了，数据生产还在会话里**
- 现象：`data/market/valuation/` 现存只有 `002371.SZ.csv`、`688012.SH.csv` 两份（mtime 12-05 12:00）。仓内没有任何脚本写该目录——`git grep "market/valuation"` 只命中读端 `valuation_percentile.py`、两处文档句（`research.md:104`、`research-report.md:33`）与测试夹具；`fetch_market_data.py:1967` 的 `daily_basic` 只拉 14 天市值快照。写端实为 12-05 协调者的 `/tmp` 临时脚本（`/tmp/coordinator-20261205/tushare_window_family_check.py:29`、`tushare_valuation_check.py:27`，`daily_basic(...).to_csv(path)`），`data/research/` 下无存档。
- 为什么重要：工具对「全史」无真伪校验——`partial` 只按「缓存首根 vs 滚动窗起点」判（:111），全史分位完全不查覆盖。下一位使用者照文档落一份只从 2023 年起的缓存，「全史分位」与滚动窗都会静默当满窗读数。被修的病灶（会话内临时脚本自定口径）在读数面修掉了，在数据面原样还在。
- 建议修法：`tools/daily-watch/scripts/` 补一个缓存拉取脚本（tushare `daily_basic` 全史、固定列序 `ts_code,trade_date,close,total_mv,pb,pe_ttm`、`total_mv` 万元、覆盖=上市首日至今、分页拉取），工具输出里带缓存首末日期与行数；最低限度把列 / 单位 / 覆盖区间在 `research.md:104` 写成硬合同，并要求生成脚本存档进 `data/research/<id>/code/`。
- 证据：席 A `out/p2-oracle.txt`；协调者 `/usr/bin/grep -rln "market/valuation" data`（零命中，阳性对照 `daily_basic` 同域 3 命中）。

**I-3（合并：A-M7 + B-M3 + B-M2）｜week52 读数口径——被强制回源的工具只出不复权价，窗内含除权事件的票读数经济上不成立，文档零处交代怎么办**
- 现象（三面合成）：
  - ① `price_windows.py` docstring（:17）只有一句「价格按 series 原样（不复权）；除权缺口自负其责」，没讲何时必须复权、怎么复权。
  - ② 研究通路三文件（`research.md` / `first-research.md` / `research-report.md`）对 `qfq`、`复权`、`adj_factor` 零命中（阳性对照 `price_windows` 在 `research.md`=1）；而模板 :33 与 `research.md:119` 强制「区间读数一律回源 `price_windows.py` 并带基准日」。
  - ③ 实测：`price_windows.py 688012.SH` 输出「52 周盘中最低 200.33@2026-11-03／距 +40.27%」——这是 2026-05-29「10 转 4.9」（因子 0.670617）除权后的名义低点；qfq 真值 = 171.82@2025-12-04、现价上方 +63.55%（12-05 协调者一手核验件 `tushare_qfq_check.txt:30`）。差 23 个百分点，不是舍入级。勘正后在案的 qfq 读数（北方华创 +19.67% / 421.87，中微 174.01）实际出自协调者 12-05 的 `/tmp` 临时 qfq 脚本，不是被强制回源的这个工具。
- 为什么重要：上轮 I-5 修根的落点是「区间读数一律回源 `price_windows.py`」，但工具口径与在案主读数口径不同。下一位照 skill 走的人拿到的是 +40.27% 这类不可比读数，且无从察觉——工具输出没有任何除权提示。A 股 6 月除权密集，52 周窗跨除权是常态而非例外。两席各见一面各记 Minor，合成后是「修根工具与被修读数不同口径」。
- 建议修法（取舍见拍板项 D2）：最小修根 = 文档桥 + 工具自述——研究通路三处加一句「窗内含除权除息日的票，52 周 / YTD 读数须用复权序列（tushare `daily`×`adj_factor` 自算，注明因子与日期）；`price_windows.py` 出不复权口径，其读数不得与在案 qfq 读数并列」；`price_windows.py` 的 JSON 加 `adjust: "none"`，markdown 52 周表加固定提示行。增强 = 工具加 `--qfq`（需 `adj_factor` 缓存）。两票同步：中微 R2:95 与 `wiki/entities/688012.md:60` 补一句「日历窗 qfq 低 171.82@2025-12-04（174.01=2025-12-03，系末 252 根式旧窗值，在日历窗外一天）」。
- 证据：`/tmp/maxreview-20261207-B/out/p3_pw_688012.json`、`p3_pw_002371.json`；`/tmp/coordinator-20261205/out/tushare_qfq_check.txt:30`。

**I-4（B-I1）｜`research-profile.md:135`、`wiki/entities/688012.md:67`、`R20261205-01:211`｜把代理口径上界写成「公司口径约 35%~37%」，与权威载体 R2:67 自相矛盾（修复波同步时引入的新错）**
- 现象：三处原文均为「公司口径约 35%~37%」；权威值 R2:67（上轮报告十二节①原话）=「公司口径 9M 约 34.9%~35.7%」。席 B 独立复算：公司口径 9M 区间 = 34.92%~35.69%；37.0%（11.9289/32.2186）是**代理口径**的值。另有七处载体（R2:82/:120/:129/:163、R1:146、queue:388、archive:21）用「约 35%~37%（代理上界 37.0%）」的并集式写法。
- 为什么重要：这正是上轮 I-9 / I-1 要消灭的「同数字多载体漂移」与「派生指标同口径」族——本波包⑤ 新增的纪律自己先违反了：代理口径的值被并进「公司口径」区间。
- 建议修法：三处统一改「公司口径约 34.9%~35.7%（代理上界 37.0%）」；并集式七处或改精确区间、或标注「35%~37% = 公司口径下界到代理上界的跨度」。
- 证据：`/tmp/maxreview-20261207-B/out/p3_arith.txt`、`p1_R1R2.txt`、`p1_profile.txt`、`residue_scan.txt`（`35%~37` 11 处、`34.9` 5 处）。

**I-5（A-I5）｜`tests/test_price_windows.py`｜week52 五发变异全仓零锁（含 markdown 52 周表零断言）**
- 现象：A-M1（`>=`→`>`，窗起点日被排除）、A-M8（`week52.max_close` 取成 `w_max_high`）、A-M10（并列主日期 `dates[0]`→`dates[-1]`）、A-M11（markdown「全史 / 日历」标签条件反转）、A-M12（删「距 52 周盘中最低」行）五发在 `tests/test_price_windows.py` 全绿，合并后全量 1524 仍绿。协调者在独立克隆复跑 A-M1、A-M12 两发，同样 11 passed 存活，复原后 sha256 一致。
- 为什么重要：week52 是上轮 I-5 事故的修根读数，破位线（「距 52 周盘中最低」）恰在零锁区。对照同波 `test_valuation_percentile.py` 十发全红——同一修复波里两个工具的锁口质量差一个量级。
- 建议修法：补 markdown 渲染断言（含「距 52 周盘中最低」行、并列 ≥3 形态、full_series 两种标签）、窗边界含端断言（fixture 放一根恰等于窗起点的 bar）、`max_close` 值断言、并列主日期=最早断言。
- 证据：`/tmp/maxreview-20261207-A/out/mutations-P1.txt`；协调者 `/tmp/coordinator-20261207/out/week52-mutants-coordinator.txt`、`scripts/week52_mutants.sh`。

**I-6（A-I4③）｜`guard/sitecustomize.py:52`｜护栏放行判据是字符串前缀，主机名 `127.*` 可过闸**
- 现象（协调者读码复核）：`text.startswith("127.")` 对主机名同样放行——`127.evil.com` 一类名字会直达真实 `getaddrinfo` / DNS。代码级结论，席位与协调者均未实跑，以免外联。
- 为什么重要：README 合同是「放行：回环（127.0.0.0/8）」；按名字而非按 IP 判，合同被主机名形态打破。实际风险低（评审代码非敌意），但这是护栏「零外联」承诺上的一个逻辑洞。
- 建议修法：先 `ipaddress.ip_address(text)`，解析成功才按回环网段判，主机名一律拦；补一例主机名形态的负向测试（`getaddrinfo` 打桩，不打真实 DNS）。
- 证据：席 A `out/p3-guard-probes.txt`。

**I-7（A-I6）｜`selfcheck.py:135-136,199-206`｜沙箱覆盖面可被静默整体关闭，SKIP 计 PASS**
- 现象：`SANDBOX_AVAILABLE=False`（变异 C-M9）→ 第 5 项显示 `[SKIP]` 且 `REVIEW_INFRA_SELFCHECK PASS`、exit 0；pytest 计 2 passed / 4 skipped。`SANDBOX_AVAILABLE` 依赖 `shutil.which("bash"/"git")`，PATH 异常即全跳过，无任何报警。
- 为什么重要：README 承诺「五项任一失败 exit 1」，在「全部跳过」时不会失败——整个沙箱实搭验证可以无声消失。
- 建议修法：`main` 统计 SKIP 数，非 Windows 本机出现 SKIP 即 exit 1；测试加一条「`SANDBOX_AVAILABLE` 为真时 skip 数 = 0」。
- 证据：席 A `out/mutations-C.txt`。

**I-8（C-I1）｜`2026-12-07-premarket.md:76`｜货币ETF 温度计行引陈旧一个交易日的读数，「读数截至上一交易日」标签为假（系统性 2/2）**
- 现象：报告写「12-03 读数 +0.31bp / -0.10bp（正常噪声区间，读数截至上一交易日）」。序列现值（快照）：511880 末行 `date=2026-12-04, value=1.86`（12-05 18:13 入库）、511990 末行 `2026-12-04, 0.4`（12-04 18:22 入库）；+0.31 / −0.10 是 12-03 的值。两行 12-04 数据在报告生成（12-07 08:38）之前都已在库——是取数取错，不是数据没到。
- 系统性：`2026-12-04-premarket.md:74`「12-03 收盘读数：+0.28bp / +0.00bp」实为 12-02 的值（序列 12-03 = +0.31 / −0.10）。该行自 12-04 出现以来两期全错。
- 根因（推测，证据充分）：盘前 agent 从上一份收盘日报转抄——`2026-12-04.md:53` 渲染的正是「511880：12-02 +0.28；12-03 +0.31｜511990：12-02 +0.00；12-03 -0.10」。12-04 晚 511880 的 12-04 行尚未入库，渲染器按 511880 对齐到 12-03，这句在当晚是对的；次日早上照抄即陈旧。盘前 prompt 对这一行没有任何规定（即兴面）。
- 为什么重要：温度计以「最新读数」为语义，错值与假标签进了已推送的盘前日报。两值都在基线 P5 / P95 内、不改状态判定；但下次读数一旦越过触发线，同样的转抄会让盘后判读晚一个交易日。
- 建议修法：`system/skills/daily-watch.md` 盘前档加一条硬规定——读数行与派生涨跌幅一律取序列 / 实时源现值复算，禁止从上一份日报转抄；温度计行 tail 序列取真末行、标签写实际日期。这一条同时覆盖 I-9 与 C-M1（同一机制的三个形态）。改 cron prompt 须您批准（D7）。
- 证据：`/tmp/maxreview-20261207-C/out/p1_tails.txt`；协调者直读快照序列末 4 行与三份报告原文行。

**I-9（C-I2）｜`2026-12-07-premarket.md:35,74`｜伦敦金「周五 +3.7%」是两日累计，被标成周五单日**
- 现象：「**周五 +3.7% 收 3,795**（3,660→3,795）」正文两处。序列（新浪全球日线）：12-02 收 3660.58、12-03 收 3733.27、12-04 收 3794.92——周五单日 = **+1.65%**；3660→3795 = +3.69% 是 12-03、12-04 两日累计。同报 :96 自引「周五收 3,794.92」，与 +3.7% 直接矛盾；3,660 取自上一份日报（`2026-12-04-premarket.md:33`「3606→3660→3733 三日连升」）。
- 协调者联网裁决：Global Gold Prices（周四收 3,734 → 周五收 3,795，当日 +1.65%）、Kitco（+1.63%）、Texas Precious Metals（+1.63%）——单日 +1.6% 左右，无一源为 +3.7%。
- 为什么重要：放大了「NFP 爆冷当日避险强度」的读数（实际是两日）；黄金ETF 行（:74）同样引用。已推送，历史文件不改，登记勘误。
- 建议修法：并入 I-8 的硬规定（涨跌幅一律用序列相邻交易日收盘复算）；queue 登记一条勘误行。
- 证据：快照 `data/market/series/XAUUSD=X.jsonl` 末 4 行；`/tmp/maxreview-20261207-C/out/p1_tails.txt`。

**I-10（C-I3，协调者勘正加重）｜已 close 的日报与证据卡被评审修复改写后未记账——同族第 4 簇，仓内自带的巡检一跑即红却没接进任何例行闸门**
- 现象：`run_archive.py verify` 对快照账本的输出 = `clean: False`，`undeclared` 2 条。① `output/daily-watch/2026-12/2026-12-04.md` 整文件哈希不符（账本 L497 期望 `6963d2f5…`，现文件 `43822618…`，mtime 12-04 22:56；主检出同值同 mtime）；② 证据卡 `E-20261204-mover-300476-sz-h1` 归一化哈希不符（席位未报，协调者补）。改动内容 = 当晚评审勘正（`12-04.md:75`「2026-12-04 评审勘正原『12-01 高点 146.70…』」括注）。飞书发送账本显示 12-04.md 只在 18:30:15 推过（2 片），改后未重推——读者手里是改前版。L497 之后无对应 amend 行。
- 席位勘正：席位称「amend 通路从未被走」不成立——账本有 `amend` 21 行、`amend-done` 20 行，最后一次 2026-11-22；那次正是给 11-12、11-18 两份「评审修复后未走 amend」的日报补记（L228 / L232 的 reason 原文即「盘后补记…未同步走 amend」），另有 11-09 三张证据卡同族补录（L75~L79）。所以这是同族第 4 簇（11-09 证据×3 → 11-12 → 11-18 → 12-04 报告 + 证据），每次靠事后补记，没有加过防复发的闸门。12-04.md 也是全账本唯一未被 amend 覆盖的 report 哈希不符（另 4 份 11 月不符均有 amend-done 且终值吻合）。
- 为什么重要：账本与实物不符、飞书内容与仓库现文件分叉。更关键的是检测器早就有——`verify_ledger`（未申报修订 / 未完成修订 / 孤儿 open / sentinel / 哈希链），仓内只有夹具测试调用它，三份 cron prompt 导出件零调用（阳性对照 `run_archive.py` 1 处）。按「同一个问题第 2 次出现禁止再打补丁」，这次要修根，不是只补一条 amend。
- 建议修法：① 修根 = 把 `run_archive.py verify` 接进例行闸门（候选见 D7），`clean=False` 即红；② 本例补 amend ×2（报告 + 证据卡），并决定是否向飞书重推勘正版；③ 评审修复波的清单加一句「动了已入账的产物必走 amend」。
- 证据：协调者 `scripts/ledger_check.py`、`ledger_check2.py`、`ledger_verify_and_leak_files.py`；席位 `out/p2_deep.txt` A 节。

**I-11（C-I4）｜friction-log 12-06「push2his 封禁」条的项目级拍板项未进 review-queue**
- 现象：该条写明「改法（留用户拍板，未动手）：a / b / c」「范围：项目级」，但 queue 里没有对应行（快照内 12-05 之后零新增；主检出当前亦无）。协调者开席前线索 K-C7 与席位结论一致。
- 为什么重要：AGENTS 规定需确认的动作先追加 queue，不能只留在别处；拍板项只留日志会丢。限流家族第 4 案、两种新形态首记，值得一次定规则。
- 建议修法：补一条 pending 行，选项见 D5。
- 证据：`workspace/meta/friction-log.md:1118-1123`；queue grep（带阳性对照）。

**I-12（协调者补充，三席均未报）｜运行账本与日快照明文落盘一把 API 钥匙——写入端不脱敏，沙箱密钥闸门看不见这一形态**
- 现象：EODHD 的 `api_token`（14 位，1 个值）原样出现在 `data/.state/run-log.jsonl` 17 行（26 处，全部是 `watch` 的 data-close 里 `missing[].reason`，11-11 21:24 → 12-04 18:26，每个交易日累加）和 `data/market/daily/<日期>.json` 17 份日快照（11-11 → 12-04；主检出今晚收盘后又多一份）。来源：`fetch_market_data.py:475-476` 把钥匙拼进查询串，`requests` 的 HTTPError 文案带整条 URL，写账本与日快照时不做脱敏（`run_archive.py`、`update_finance_snapshots.py` 内 redact / mask / 脱敏 0 命中）。
- 暴露面（已核）：未进 git——已跟踪文件按键值查 0（阳性对照 `EODHD` 字样 15 个文件）；`data/` 确被 gitignore。但 `data/` 会整份叠加进每个评审沙箱（12-05、12-07 共六个），`build_sandbox.sh` 的 `secrets_in_sandbox=0` 只查 `config/` 下 env / yaml 的文件名。本轮三席的 `out/` 与报告经查未抄出该值（0 命中，阳性对照 26）。协调者自己的核对脚本输出带出了它的 8 位前缀（已进入本会话上下文），如实记录。
- 为什么重要：这把钥匙本身价值低（EODHD 免费档），但机制通用——FMP（`apikey=`）、Finnhub（`token=`）一旦配置，报错文案同路落盘；日快照还在逐日新增副本。
- 建议修法（取舍见 D6）：① 写入端单点脱敏（查询串凭据参数一律掩码）+ 单测，必做；② 存量处置二选一：换掉这把钥匙（已落盘的值即作废，不动账本史），或对 17 行 + 17 份做掩码改写——后者会断账本 `prev_sha256` 哈希链，需一次性迁移说明；③ 沙箱闸门扩形态：对叠加面做凭据模式扫描并如实报数，README「密钥零外泄」声明收窄。
- 证据：协调者 `scripts/secret_scan.py`、`secret_scan2.py`（只出计数与掩码样本）。

**I-13（协调者补充）｜每周日 9:30 冻结墙钟时间炸弹巡检自 12-02 起停用，无任何留痕**
- 现象：ZCode automation「每周日9:30 冻结墙钟时间炸弹巡检」`enabled=false` / `paused`，`updated=12-02 14:34:55`，只跑过 1 次（11-29 09:30:12），12-06 周日未跑。queue、friction-log、active-context（含归档）对「暂停」零记录（阳性对照均命中）；该 cron 在仓内的唯一落点是 `system/skills/daily-watch.md:32`「四份 prompt 一致性」一句，没有状态登记处。
- 为什么重要：这是 11-28 评审（Q-20261128-05 拍板①）建的修根面——背景案是夹具写死日期 2026-12-20 起必红，距今 13 天。巡检停着，到期炸弹只会在下次有人跑全量测试时才冒头。若是您有意暂停，这条降为「补登记原因」。
- 建议：见 D3。
- 证据：`/tmp/coordinator-20261207/out/automations-20261207.txt`、`scripts/list_automations.py`（只读任务库）；CronList 现查同态。

## 五、Minor

| 编号 | 位置 | 问题 | 修法 |
|---|---|---|---|
| A-M1 | `price_windows.py:118-131,236-237` | week52 高点距离只有 JSON（`from_max_high`），markdown 只渲染低点两行 | 补「距 52 周最高收盘」行 |
| A-M2 | `price_windows.py:65-72` | `low=0` 的行被当真值参与 52 周盘中最低（真实数据零发生，潜伏形态） | `_extreme` 对 `value <= 0` 按缺失处理 |
| A-M3 | `price_windows.py:112`、`valuation_percentile.py:88-89,104` | 窗起点锚 = 末根 bar 日期，而非 `--as-of` 参数值 | docstring 写明「窗起点=末根日期−365 天」 |
| A-M4 | `valuation_percentile.py:162-164` | `--windows abc` 裸抛 `ValueError`；`0`、`-3` 静默接受 | argparse type 校验、拒绝 <1 |
| A-M5 | `valuation_percentile.py:85`、`price_windows.py:81` | `--as-of` 传紧凑日期（20261118）截断失效，静默给全窗读数 | 入参格式校验 |
| A-M6 | `price_windows.py:236-237` | 并列 >3 只列前 3 个日期、不显示总数（真实数据 704/7579 个文件 ties>3） | 行尾带「共 N 个并列」 |
| A-M8 | `build_sandbox.sh` | 叠加带入 `.DS_Store` 等杂物 8+ 个（无害、不涉密钥） | overlay 排除 dotfiles |
| A-M9 | `guarded.sh:19` | 无参数 rc=0（`build_sandbox.sh` 同形态 rc=2） | 统一为 rc=2 |
| A-I3 残留 a | `selfcheck.py:57` | `check_guard` 判据不扫 `[LEAK]` / `[WRONG-EXC]` 行（护栏完好时休眠的变异） | 判据加「stdout 不得含 `[LEAK]` / `[WRONG-EXC]`」 |
| A-I3 残留 b | `selfcheck.py:57` | `len(lines) >= 6` 弱化为 `>= 0` 不红 | 判据改「每个 kind 至少 1 条」 |
| A-I4① | `guard/sitecustomize.py` | `_socket.socket` 未包装，README 拦 / 不拦清单未声明（实测该属性可赋值，修法可行） | 同样包装三个方法，或写进「不拦」清单 |
| A-I4② | `guard/sitecustomize.py` | `getnameinfo` 未包装，也未列入 README 清单 | 加包装或列入清单 |
| 协调者补充 | `price_windows.py:112-113` | 52 周窗两端皆含 = 366 个自然日（52 周 + 1 天），docstring 与提交信息称「日历 365 天窗」；测试 `test_week52_excludes_bars_older_than_365_days` 断言 `<= 365` 恰把这一天差锁成合法 | 窗长定为 364 或 365，断言改等式 |
| B-M1 | `EXP-20261202-01` frontmatter | 同笔勘正未同步 `updated_at` / `last_reviewed_at`（仍 2026-12-03；同笔另两卡为 12-05） | 两键改 2026-12-05 |
| B-M5 | `research-report.md:37` | 「数字转引族第 5 类」的前四类无在案锚点 | 各补首案指针，或去掉编号 |
| B-M6 | `2026-12-05-max-review.md:150` vs `:4` | 十一节「14 个已跟踪文件」是包⑥加入前的快照，头部与 queue 为 18（实树 18 修改 + 10 新增） | 十一节补「包⑥后增 4 件，终态 18」 |
| C-M1 | `2026-12-07-premarket.md:34` | 美元指数行：headline 104.94（自周五 105.22 微落 0.3%）与括注「新浪 DINIW 105.1065 / 东财同值」不可能同时为真——括注是从 `2026-12-04-premarket.md:32` 逐字复用的互证句（彼时与 headline 105.11 自洽）。与 I-8 同机制 | 并入 I-8 硬规定：互证括注禁止跨日复用 |
| C-M2 | `2026-12-07-premarket.md:7` | 自检行「batch 七组逐组点名全在账」带计数词，与 cron 标题「计数词禁用」有张力；规则（11-28）生效后 5 份盘前报告 5/5 同型，实质合规（kind 逐组点名齐全） | 盘前 prompt a 项补一句「自检行同样不写计数词」（须 CronUpdate，D7） |
| C-M3 | `2026-12-07-premarket.md:70,75,76,78` | 池内表：511880 / 511990 不在 config 股票池（零命中，阳性对照 688256 = 1）却占池内表一行；:70「688041 海光（H10）」——H10 只注册 688256.SH，config 688041 的假设列为空；:75 一行并置紫金 / 洛钼 / 铜陵并指向 H6——H6 注册载体为 2899.HK / 3993.HK / 603799.SH，铜陵 000630 完全不在 H6 | skill 提示「假设 ID 只挂注册载体；温度计行移出池内表」 |
| C-M4 | `2026-12-04.md:310` | 尾注「push2his 昨日全断今晨部分恢复」「HG00Y 今晨写入被守卫拒绝」——账本显示首轮 18:17:16–18:19:18、补跑 18:19:24–18:21:55，均在前一晚；「今晨恢复」只属于 push2 快照 | 随 I-10 的勘误一并登记 |
| C-M5 | `data/wyckoff/daily/*.jsonl` | `weak_scan` 的 wyckoff 缓存写入不进运行账本（账本零处提及，阳性对照 gpcw 23 处）；000001.SZ mtime 12-06 18:14、内容逐字节未变（sha `c0667a07…`）。派生缓存、追加式、可重建——账本覆盖面盲区，本次无害 | `weak_scan` 接 batch_ledger，或 daily-watch.md 明文「wyckoff 缓存为账外派生缓存」 |

并入他条、不单计：B-M4（= I-2）、B-M2 与 B-M3（= I-3，连同 A-M7）；B-M7（−48.4% 与 −48.5% 并存，勘正值与基线时点值已桥接）记观察项，不计 finding。

## 六、协调者核实与对席位报告的勘正

**席 A（逐条回源，记录在 `/tmp/coordinator-20261207/out/seatA-verification.md`）**

- A-I1、A-I2、A-I5、A-I6：读码与独立复现均**成立**。I-5 的两发变异（窗边界、删 markdown 行）协调者在独立克隆重跑，确认存活。
- **A-I3「变异五发全红声明冲突」撤销。** 席位按字面新发了一发变异（`expect_blocked` 的 LEAK 分支改 `return True`）并存活，据此判定 12-05「变异五发全红」声明不成立。协调者找到并重跑原变异脚本 `/tmp/coordinator-20261205/review_infra_mutations.py`：原「检测器 LEAK 路径」一发是把自检 `sendto` 目标改回环、须报 `[LEAK]` 并 FAIL——现树仍红，四发 RED + 一发静态探针，`MUTATIONS ALL RED`。声明成立。席位的两点残留（`check_guard` 不扫 `[LEAK]` 行、`len >= 6` 弱化）属实但属「护栏完好时休眠」的变异，降为 Minor。
- **A-I4 拆分。** ③ 放行判据字符串前缀——成立，Important。① `_socket.socket` 未包装、② `getnameinfo` 未包装——属实，属合同 / 文档缺口，Minor。席位原列的「`getfqdn` 未包装」**证伪**：本机 Quant-3.11 的 `socket.getfqdn` 源码只调用已包装的 `gethostbyaddr`，不构成外联入口。协调者原以为 `_socket.socket.connect` 不可赋值，实测可赋值——席位修法①可行，协调者判断有误。
- 线索对拍：K-A1 = A-I1、K-A2 = A-I2（协调者补证写端出处为 `/tmp` 临时脚本）——协调者开席前的独立线索与席位结论一致。K-A5（自检与测试同源）是 A-I3 残留与 A-I6 的结构成因。K-A3 前半（窗含两端 = 366 天）**席位未报**，记协调者补充 Minor；后半（高点距离不渲染）= A-M1。**K-A4 证伪**：协调者原疑「`--overlay-dirty` 密钥跳过只匹配顶层」，席位夹具实测 bash `case` 的 `*` 跨 `/`，嵌套密钥同样跳过——线索撤销。

**席 B（逐条回源，记录在 `/tmp/coordinator-20261207/out/seatB-verification.md`）**

- B-I1：主检出只读 grep——三处原文均为「公司口径约 35%~37%」，R2:67 为「公司口径 9M 约 34.9%~35.7%」，**成立**。
- B-M2 / B-M3 / A-M7：三条各自成立，但合成一个事实（见 I-3）。两席各见一面，按单席口径都是 Minor；合并后是「修根工具与被修读数不同口径」，升 Important。
- B-M4 并入 I-2。B-M1、B-M5、B-M6 成立（Minor）。B-M7（−48.4% 与 −48.5% 并存）属勘正值与基线时点值并存、勘注已桥接，不计 finding。
- 线索对拍：K-B1 = B-M6（上轮报告 14 vs 18）、K-B2 = I-2 + I-3 的口径桥缺口——一致。

**席 C（逐条回源，一律对冻结快照——主检出的本地侧已被今晚收盘批次改过）**

- C-I1、C-I2：读序列末行与报告原文行均成立。C-I2 另经协调者联网裁决（三源一致，单日 +1.6%）。两条与 C-M1 是同一机制（从上一份日报转抄）的三个形态，修法合并为一条硬规定。
- C-I3 成立，但席位的两处表述被协调者勘正、定性加重：①「amend 通路从未被走」不成立——账本有 20 条 `amend-done`，最后一次 11-22，恰是给 11-12 / 11-18 两次同族漏记补记；② 席位只报了 12-04.md，`run_archive.py verify` 还点出证据卡 `E-20261204-mover-300476-sz-h1` 一并未申报。协调者独立核对：527 行配对零缺、哈希链零断；全史 close 行 report 哈希不符 5 份，其中 4 份有 amend-done 且终值吻合，唯一未覆盖的即 12-04.md。
- C-I4 成立，= 协调者开席前线索 K-C7。
- C-M1~C-M5 均成立：C-M3 的注册关系经协调者读 H10 / H6 frontmatter 与 config 原行核实；C-M5 经 mtime、sha 与账本零命中（带阳性对照）核实；C-M2 的 5/5 由协调者重数吻合。
- 线索对拍：K-C1 = C-I1、K-C2 = C-M2、K-C7 = C-I4——协调者开席前的独立线索与席位结论一致。K-C3（达摩达兰 ERP 三次失败，未达连续 7 天阈值）、K-C5（gpcw 12-05 重写 = 纯元数据，5,576 行财务数据零变化）、K-C6 前半（^SOX 周末重写内容逐字节相同）均核为通过项。K-C8 撤销：盘前写「12-11 中证调样生效」、12-15 的 cron 写「~12-14」——中证指数公司 11-27 公告为「12-11 收市后生效、新样本首个交易日 12-14」，两种说法都对。K-C4 席位无从报告（cron 状态不在沙箱可见面内），由协调者列为 I-13。
- 协调者补充两条三席都没报的：I-12（账本明文密钥——回源时看 missing 原因串才发现）、I-13。

**协调者自身的三次失误（均已留痕或如实记录）**

- zsh 未加引号标量不分词，同根因**第 2 次**：复跑 I-5 的两发变异时，把整条 `guarded.sh` 包装命令放进标量变量再展开，zsh 当成一个命令名——变异已生效而 pytest 零执行，空输出差点被当结果。改落 `.sh` 脚本用 bash 跑后一次通过。按「同一个问题第 2 次出现禁止再打补丁」硬规则，未再给单点绕法，friction-log 12-07 条已记，修根方案摆给用户拍板（D4）。
- 一次凭记忆断言被实测推翻（`_socket.socket.connect` 可赋值），见上。
- 回源脚本把一条含密钥的报错原因串打印进了会话（8 位前缀），此后排查脚本一律只出计数与掩码样本，见 I-12。

## 七、通过项（核过且成立的声明）

1. 七笔提交声明↔树：包①③两笔提交信息与 CHANGELOG 条目逐句落树（席 A）；五笔文档笔逐条可对，无一处声明超前树或跨笔错落（席 B）。
2. 逐提交健康检查七笔全绿（协调者独立跑，见二节）。
3. `price_windows.py` week52 口径与实现逐条一致：7,579 个序列文件独立 oracle 全量对拍零不一致；旧版回归零回归（JSON 508 次全同、markdown 精确增量 11 行）。
4. `valuation_percentile.py` 与独立 oracle 36 格逐位吻合；002371 三年窗 82.4 / 74.0 / 83.0、五年窗 69.8 / 77.8 / 89.8 与上轮 I-12 修正读数逐位一致；`_norm_day` 对紧凑日期归一化是必要的（席 A 的 oracle 第一版恰好复现出 I-12 事故读数）。
5. `tests/test_valuation_percentile.py` 十发变异全红，零存活。
6. 评审基建：沙箱语义四条（合并不嵌套 / 密钥两通路含嵌套 / 拒建 / 只读主检出）实测成立；bash 3.2 兼容成立；`guarded.sh` 参数 / 退出码 / PYTHONPATH 顺序 / 空格路径全形态成立；护栏 Python 层六入口先判后拦、回环与 AF_UNIX 放行、asyncio / ssl 经由已拦入口。
7. 12-05「变异五发全红」声明：原变异脚本重跑，现树仍全红。
8. 上轮 31 条处置 + 7 处残留 + D2 / D3 / D4 全部如声明落地（席 B 逐条核查 49/50 格，唯一例外即 I-4）；残留扫描 60+ 串 × 24 载体零真残留；p36 重跑产物与在案 diff 为空。
9. 上轮报告十二节三组复核的离线可验数字逐位复现（433.04 / 437.77、39.06 / 36.95 / 34.9~35.7、19.65%、+3.21~5.32pp）。
10. 协议四处同源（AGENTS / CLAUDE + 双模板）逐字节一致；新增句六项事实声称实测成立。
11. 12-07 盘前日报隔夜头条事实全部一手源逐字核实（协调者联网抽查）。
12. 测试数声明全部实测吻合（8→11、+10、+6）；三个干净检出 passed / skipped 与提交信息一致（1504→1517→1523，各 12 skipped）。

13. 运行账本（协调者独立复核）：527 行零坏行；215 个 run 全部有 close / data-close，零孤儿；`verify_ledger` 哈希链零断、孤儿 open 零、sentinel 零、未完成 amend 零；窗口内 data-close 目标哈希 8/8 与现值一致。
14. 12-07 盘前日报第零步自检的事实声明逐条复算成立；A 股基线 9 项、美股五票与 SOX 涨跌幅表内算术、COMEX−LME +165 USD/t、三个月均值 +4.7 万、放量 3,950 亿、HSTECH −1.384% 全部由序列复算吻合。
15. 失败留痕链完整：crossasset 每晚 11 票逐票 missing 带 reason；达摩达兰 ERP 失败带完整异常串；三条「连续 N 天才记 friction」阈值规则无一漏报。
16. 幂等与重写纪律兑现：XAUUSD=X 与 ^SOX 周末两晚重复写入 sha256 逐字节相同；gpcw 12-05 重写仅内嵌 file_hash 变化；数据缺口（^GSPC / ^DJI / ^IXIC / HG00Y 缺 12-04 bar）有界、留痕齐全，自愈路径明确（尾部 30 根修复窗，`market_data_io.py:272-273`）。
17. 检测机制在岗：12-01 盘前档整档失败被 12-02 盘前档 d 项检出（隔日对账首次实战）；HG00Y 单位守卫持续拦截降级源错口径行。
18. 状态面三闸门全过：prune dry-run 无事可做、`check_queue_tables` 全对齐、归档指针抽查命中；飞书分片离线复算与账本逐位一致（12-07 盘前 1 片、12-04 收盘 2 片）。
19. 盘前日报的传闻标注、六段结构、假设「只提示不裁决」、越界检查（无 data-close、无证据注册）全部合规。

## 八、联网一手源复核清单（2026-12-07 当日复核完毕）

席 B（沙箱禁网，留给主会话）：

1. 交银 11-04 最新 2027E 归母 54.17 亿与 49.7x（R2:90）——需研报原件核对。
2. 中微 2026-094 回购进展公告原件数字（126.1976 万股 / 30,934.3438 万元 / 区间 222.768~269）——上轮十二节③称已原件核实，席 B 仅做算术自洽。
3. 中微日历 52 周窗 qfq 低 171.82 是否受 2026-05-29 之后其他除权事件影响（需 `adj_factor` 全量）。
4. 上轮报告「会话 grep 1 vs `/usr/bin/grep` 6」是 12-05 的历史时点数字，不可离线重建。

席 C 点名的 5 条联网复核项，协调者已在主会话逐条回源：

1. NVDA 10-Q 延期 + 内控重大缺陷：SEC 文件 12-04 盘后披露（Axios / CNBC / AP），股价常规时段 −7.8%。对上。
2. 11 月非农 −6K（共识 +82K~+90K）、失业率 4.0%、9 月 / 10 月下修合计 −78K（9 月 +3K、10 月 +144K）：BLS 原值多源一致。对上。
3. 恒生科技 30→50 扩容、12-07 生效：恒指公司 11-23 Index Flash——12-04 收市后实施、12-07 生效，20 只新增名单与报告所列逐一对上。
4. CME「12-09 加息 25bp 概率 96.6% 不变」：三源未见 96.6——周日读数 95.6%（Babypips / FiscalHour），数据发布前约 91%~94%。「不变」说得通（barely moved），96.6 疑为 95.6 的转写；FedWatch 逐时变动，不断言有错，记观察项。
5. 美股 23 小时交易今日启动：Nasdaq 12-06（周日）21:00 ET 起 23/5，五家交易所同步（BBC / Reuters、Nasdaq 新闻室）。对上。

I-9（金周五单日涨幅）见四节，已由三源裁决。B 席清单第 3 项（中微 qfq 低 171.82 是否受 2026-05-29 之后其他除权影响）——12-05 一手核验件用的是全量 `adj_factor` 序列，已覆盖。仍未复核：席 C 清单「其余」各条（传闻类为主）。I-6（主机名 `127.*` 过闸）为代码级结论，刻意未实跑。

## 九、拍板项

| # | 事项 | 选项 | 协调者建议 |
|---|---|---|---|
| D1 | 修复范围 | a. 全部 Important + Minor 一次修完；b. 只修 Important；c. 另行指定 | **a**（沿 12-05 先例；均不动裁决） |
| D2 | I-3 修法 | a. 文档桥 + 工具自述（三处文档一句、JSON `adjust` 字段、markdown 提示行、中微两处勘注），零新依赖；b. 在 a 之上给 `price_windows.py` 加 `--qfq`（tushare `adj_factor`，需落缓存） | **a** 先行，b 视使用频率再定 |
| D3 | 每周日 9:30 冻结墙钟时间炸弹巡检 | 现状：12-02 14:34:55 起暂停（`enabled=false`），只跑过 1 次（11-29），12-06 周日未跑，queue / friction-log / active-context 均无暂停留痕。a. 恢复（须您在 Automations 页面操作——工具改不了启用状态）；b. 维持暂停并补登记原因 | 若非有意暂停 → **a** 并登记；有意暂停 → b，补一句为什么 |
| D4 | zsh 未加引号标量不分词（同根因第 2 次）修根 | a. 协议级：AGENTS / CLAUDE「工作方式」加一条——Bash 工具里多参数 / 路径 / 命令进变量再展开、或多步骤组合的命令，一律落 `.sh` 脚本用 `bash` 执行；评审任务书模板与 closeout 清单同步；b. 机制级：会话 zsh 配置 `setopt shwordsplit`（一次根治，但改变交互 shell 全局分词行为，须您自己改 dotfile）；c. 只把 12-05 条的措辞从「路径清单」扩成「任何多词载荷」（仍是补丁，不推荐） | **a**；b 可与 a 并用 |
| D5 | push2his 封禁 ≥48h 跨周末不收敛（friction-log 12-06 条，限流家族第 4 案） | a. 混合轮中失败票全为 `RemoteDisconnected` = 视为限流前兆，跳过补跑；b. 全断后写冷却标记（48h 内跳过东财 11 票、只跑 ^SOX / XAUUSD 两票）；c. DATA-SOURCES / AGENTS「共享 IP 级限流」改「端点级为主，快照 / 基金端点不同池」。三项可叠加。该条 friction-log 写明「留用户拍板」但**未登记 queue** | **a + c**（b 等「每日批次重复触发续期」假设被证实再加）；无论选哪项都补 queue 行 |
| D6 | I-12 密钥落盘处置 | 存量二选一：a. 换掉 EODHD 钥匙（已落盘的值即作废，不动账本史，一个动作）；b. 对账本 17 行 + 日快照 17 份做掩码改写（会断 `prev_sha256` 哈希链，需一次性迁移说明）。写入端脱敏 + 单测、沙箱闸门扩形态两项无论如何都做 | **a + 写入端脱敏 + 闸门扩形态**；b 不建议 |
| D7 | cron prompt 修改（行为变更，须您批准并双登记） | 盘前档两处：① 读数行与派生涨跌幅一律取序列 / 实时源现值复算、禁止从上一份日报转抄（I-8 / I-9 / C-M1）；② 自检行不写计数词（C-M2）。另 I-10 的修根要给 `run_archive.py verify` 选一个例行闸门：a. 盘前第零步加一项；b. 18:10 批量末步；c. 只进评审 closeout 清单 | 盘前两处都改；verify 挂 **a**（与既有 d 项「隔日对账」同一节，每日可见） |
| D8 | 提交 / 推送 | 本报告入库、修复波的提交与推送 | 须您点名；另 `9767a7c` 尚未推送 |

## 十、证据索引

- 协调者：`/tmp/coordinator-20261207/`——`coordinator-clues.md`（线索 K-A1~A5 / K-B1~B3 / K-C1~C8）、`brief-{A,B,C}.md`（任务书）、`out/health-d48cff1..9594c97.txt`、`out/health-9767a7c.txt`、`out/online-spotcheck.md`、`out/seatA-verification.md`、`out/seatB-verification.md`、`out/mutations-1205-script-rerun.txt`、`out/week52-mutants-coordinator.txt`、`out/automations-20261207.txt`、`scripts/`（`week52_mutants.sh`、`append_friction_zsh.py`、`health_9767a7c.sh`、`list_automations.py`、`ledger_check.py`、`ledger_check2.py`、`ledger_verify_and_leak_files.py`、`secret_scan.py`、`secret_scan2.py`）。
- 席 A：`/tmp/maxreview-20261207-A/report.md` + `scripts/` 17 件 + `out/` 31 件（变异 35 发：23 红 / 11 存活 / 1 发静态分析；每发 sha256 复原核验）。
- 席 B：`/tmp/maxreview-20261207-B/report.md` + `scripts/` 11 件 + `out/` 41 件（`run-hub/` 为 p36 重跑副本）。
- 席 C：`/tmp/maxreview-20261207-C/report.md`（198 行）+ `scripts/` 8 件 + `out/` 14 件（`p1_tails.txt`、`p2_deep.txt`、`p2_runlog2.txt`、`p2_gpcw_diff.txt`、`p3_queue_check.txt`、`p3_prune_dryrun.txt` 等）。
- 12-05 一手核验件（只读引用）：`/tmp/coordinator-20261205/out/tushare_qfq_check.txt`、`/tmp/coordinator-20261205/review_infra_mutations.py`。

## 十一、范围外新到件与观察（未评审）

**评审快照（12-07 约 10:05）之后到达、本轮未评审：**

- 提交 `9767a7c`（12-07 16:05:51，另一会话、用户点名）：HNB 国标进度核查落卡 `wiki/explorations/EXP-20261207-01-…md` + explorations 索引，2 文件 +94 行，**未推送**（远端仍 `9594c97`）。协调者只在独立克隆跑了机械健康检查：1523 passed / 12 skipped、ruff 0 错、护栏零拦截。**内容未经评审**，留待下一轮。
- 12-07 收盘批次产物：`output/daily-watch/2026-12/2026-12-07.md`、`hypothesis/H1-ai-pcb-shenghong-q4.md` 与 `H9-hongqiao-fy2026-final-dividend.md` 更新、两张 mover 证据（`E-20261207-mover-300476-sz-h1`、`E-20261207-mover-01378-hk-h9`）及其 queue 行 `Q-20261207-01`（本轮评审因此登记为 `Q-20261207-02`）。该 queue 行前多了一个空行（`review-queue.md:395`），markdown 表格在此被截断——`check_queue_tables` 判 OK（不查这一形态）；协调者登记时未动它，是否删由您定。
- friction-log 12-07 另三条（screen 通路 preflight `--record` 顺序坑 / exa MCP 批量并发失败 / exa 结果混入 SEO 旧文）——另一会话所记，未评。

**本轮评审自身的副作用（仅此一项）：** `workspace/meta/friction-log.md` 追加 zsh 不分词第 2 次一条（追加式写入，既有内容未动，写后回读校验）。主检出其余文件未改；评审脚本与证据全部在 `/tmp`。

## 十二、处置回填（2026-12-07 当日拍板并执行完毕）

**拍板记录（2026-12-07 晚，用户四问）**：D1=全部修复（13 Important + 21 Minor 一波全修，沿 12-05 先例，均不动裁决）；密钥处置=**存量先不动**（只落写入端脱敏+沙箱闸门扩形态，已泄漏的 EODHD 值不改写、不换钥匙）；冻结巡检=恢复（用户在 Automations 页自行操作，工具层不可改 enabled）；cron 改动=盘前两处+verify 挂盘前第零步（批准）；D2/D4/D5 按建议（文档桥+工具自述／zsh 协议级修根／push2his a+c）。**D8 提交与推送未动，待用户点名**（含范围外 `9767a7c`）。

**逐条处置**（编号=四/五节；「落地」=文件:要点）：

| 条目 | 处置 |
|---|---|
| I-1 | 落地 `valuation_percentile.py`：`last` 带 `last_date` 日期锚，markdown 陈旧值标 `值@日期`+尾部提示行；测试 3 发（陈旧回退/渲染/JSON last_date） |
| I-2 | 落地 `tools/daily-watch/scripts/build_valuation_cache.py`（在册唯一写端：tushare daily_basic 全史/增量、10 年分片+限频间隔、token 不落日志）+离线单测 11 发（阳性对照=真读端 load_rows 回读；原记 9 发=计数错报，2026-12-07 复查 r2 M-1 勘正）。〔2026-12-07 复查 r2 I-复查1 勘正：原记「`research.md:104` 契约行已指名该写端」系声明超前树——当时契约行只有读端与缓存路径；写端指针随复查修复笔补进 research.md/first-research.md/README 脚本表〕 |
| I-3 | 工具自述：`price_windows.py` JSON 加 `adjust:"none"`、52 周表尾固定口径提示行（指 research.md「复权口径」段）、docstring 改「日历回看 365 天、含两端共 366 自然日」；文档桥三件=`system/skills/research.md`（区间读数回源 bullet 后新增复权口径 bullet）/`first-research.md`/`system/templates/research-report.md`（新 blockquote）——窗内含除权除息日须用 tushare daily×adj_factor 自算并注因子与日期，不得与在案 qfq 读数并列；中微勘注两处=R2:95（174.01=旧末 252 根窗值、日历窗 qfq 低 171.82@2025-12-04、+61.5%→日历窗 +63.55%）与 `wiki/entities/688012.md` 技术面行同注 |
| I-4 | 公司口径精确化三处（profile:135／entity 688012 复评增量／R1:211→「公司口径约 34.9%~35.7%」）+跨度标注八处（R2:82/120/129/163、R1:146、queue Q-20261205-02 行、active-context-archive 12-05 条、entity 002371 对照行——末处为修根覆盖面换位形态补检，评审枚举外）＝「35%~37%=公司口径下界到代理上界的跨度」；friction-log 12-05 条内的旧引文按史不改 |
| I-5 | week52 测试锁补齐：窗口边界含两端（365 天前 bar 在窗、366 天前不在——366 天口径锁）、max_close 值断言、并列主日期=最早、ties>3 露总数、full_series 两标签、四个距高距低渲染；定向变异一发（`>=`→`>`）确认必红后还原 |
| I-6 | 落地 `guard/sitecustomize.py`：`ipaddress.ip_address` 先解析再判回环，主机名一律拦（127.evil.com 形态堵死）；guard_selftest 加该形态一发+getnameinfo 一发；精确变异（ValueError 分支放行）两测试同红后还原 |
| I-7 | 落地 `selfcheck.py` `_verdict`：本机可跑（SANDBOX_AVAILABLE）时 SKIP 按 FAIL；沙箱实搭断言照跑 |
| I-8 | 硬规则落 `system/skills/daily-watch.md` 新节「盘前档读数纪律」（读数与涨跌幅一律现算、禁转抄、口径括注现写=含 C-M1、池内表行只挂注册载体=含 C-M3）+盘前 prompt 第三步同款；勘误记录进 queue Q-20261207-04（史文件不改） |
| I-9 | 同 I-8 规则覆盖（跨日累计/单日换算明列）；queue 勘误行 Q-20261207-04 |
| I-10 | amend×2 当场闭账（`RUN-20261204-1826-watch`：12-04.md 补记 22:56 评审改写+本轮 C-M4 勘正；`E-20261204-mover-300476-sz-h1` 补记既有修订）；`run_archive.py verify` **首次全绿**；「动了已入账的产物必走 amend」落 daily-watch.md 运行账本段+verify 挂盘前第零步 e 项（见 D7）；Feishu 重推勘正版待用户拍板（Q-20261207-04） |
| I-11 | 补 queue 行 Q-20261207-03（done）：D5=a+c 当日拍板当日落地，b 不采纳 |
| I-12 | 写入端两收口脱敏：`run_archive.py` `redact_secrets()` 深遍历接 `_append_prepared`（全部账本行单点）+`persist_market_data.save_daily_snapshot`（快照侧 fail-closed）；假钥匙单测 6 发；`build_sandbox.sh` 闸门扩形态=叠加面凭据样式扫描 `credential_hits_in_overlay=<文件数>` 如实报数（真实仓首测 **19 文件**命中=存量足迹，只报数不回显内容、存量先不动期间不拦建）+`.DS_Store` 剔除（A-M8，首测 10）；README「密钥零外泄」收窄为「密钥文件零叠加」；**存量已落盘的钥匙值未动**（用户拍板） |
| I-13 | cron 档启停留痕落协议四处（AGENTS/CLAUDE/双模板「系统维护」段，实例版带 automation-07819dc4 与 12-02 paused 案）；恢复由用户在 Automations 页操作 |
| A-M1~M9 / A-I3 残 a·b / A-I4①② / 协调者补充 366 天 | A-M1 距高双行渲染+A-M2 价格 ≤0 脏数据不进峰谷+A-M3 docstring 窗起点自述+A-M4 `--windows` 非整数/非正硬错+A-M5 两工具 `--as-of` 硬错+压缩式归一+A-M6 ties>3 露总数+A-M8 见 I-12+A-M9 guarded.sh 无参 rc=2；A-I3 残 a=check_guard 显式扫 [LEAK]/[WRONG-EXC]、残 b=`kinds == BLOCK_KINDS` 逐面留痕（立現原形：connect 面从未留痕——create_connection 先撞 getaddrinfo；补 IP 直连一发）；A-I4①`_socket` C 层直连=README 文档化限制（guard_selftest 首行恰好借它探测加载态）、②getnameinfo 已包装入面；366 天=docstring/表格标签「含两端」+边界测试锁 |
| B-M1 | EXP-20261202-01 frontmatter updated_at/last_reviewed_at → 2026-12-05 |
| B-M5 | 模板「数字转引族第 5 类」前四类补首案锚点（①汇总误读=friction-log 2026-11-12 条 EXP-20261112-01／②舍入差分=金辰／③单季混用=源杰／④跨文件漂移=同 11-12 条枫叶互动） |
| B-M6 | 12-05 报告「14 个已跟踪文件」补勘注（计至包⑥前；包⑥再加 4 件终态 18） |
| C-M1/C-M2/C-M3 | 并入 I-8 纪律节（括注现写／自检行不写计数词——skill 副本+盘前 prompt 简报段双落／池内表行只挂注册载体+温度计行移出池内表） |
| C-M4 | 已按 amend 两步当场勘正 12-04.md 两处「今晨」（见 I-10） |
| C-M5 | wyckoff 结构派生缓存定性「账外派生缓存」落 daily-watch.md 18:10 批量段（不入账本、读数回源以 series 为准） |

**cron prompt 改动（D7+D5-a，行为变更双登记=本节+CHANGELOG+queue Q-20261207-02/-03）**：8:35 盘前（automation-c2895bd5…）=①第零步加 e 项 `run_archive.py verify`（clean=False 红色警告点名，不自动 amend）②第三步读数禁转抄硬规则 ③简报自检行不写计数词；18:10 批量（automation-1e7fca91…）=第 3 条补跑规则改「补跑仅限非连接类失败，RemoteDisconnected=限流前兆跳过补跑」。两档 CronUpdate 后经 `automation_prompt.py verify --expect` 逐字节回读一致（盘前 5601 字符／批量 5067 字符），导出与对照文件在 `/tmp/coordinator-20261207/cron-*-v3.txt`。

**zsh 修根（D4）**：AGENTS.md / CLAUDE.md / `system/templates/AGENTS.md` / `system/templates/CLAUDE.md` 四处同源「工作方式」各加一条（未加引号标量不分词→多步骤/组合命令一律落 .sh 用 bash）；friction-log 12-07 条改法段回填拍板结果（a 采纳已落四处、b 不采纳、c 撤销）。

**验证**：护栏（guard_selftest 8 面+伪装主机名+IP 直连）与一键 selfcheck 五项全 PASS（`REVIEW_INFRA_SELFCHECK PASS`）；全量 `pytest tests/` 护栏下通过：**1553 passed / 11 skipped / 48 subtests，nonet.log 0 行，ruff 全仓净**（首轮 1 红=`test_repository_contract` 模板字节同源契约——I-13 曾按实例/通用分叉写，统一实例版后绿）；`run_archive.py verify` 全绿；`check_queue_tables` OK（记录行 298）。评审沙箱凭据扫描真实仓首测=19 文件（存量足迹，与 I-12 计数吻合）、`.DS_Store` 10——两数即存量清理的基线。

**遗留（待用户）**：①D8 提交/推送点名（本报告+修复波；`9767a7c` 亦未推）；②Q-20261207-04：12-07 盘前日报飞书重推勘正版与否；③密钥存量清理与换钥匙（现拍板=先不动；`credential_hits_in_overlay` 归零即清理完成信号）；④冻结巡检 cron 用户在 UI 恢复后可在 friction-log 顺手留一行（登记纪律已落）。

**修复波触面统计**：代码 8 文件（run_archive.py／persist_market_data.py／build_valuation_cache.py（新）／valuation_percentile.py／price_windows.py／sitecustomize.py／selfcheck.py／build_sandbox.sh+guarded.sh+guard_selftest.py）＋测试 5 文件（run_archive／persist／build_valuation_cache（新）／valuation_percentile／price_windows／review_infra）＋文档 10 文件（AGENTS/CLAUDE/双模板——D4 zsh 条、D5-c 限流措辞、I-13 cron 启停登记三主题，模板与入口逐字节同源由 test_repository_contract 机械兜底（I-13 曾按实例/通用分叉写，契约测试立红后统一实例版）；daily-watch.md；research.md；first-research.md；research-report.md 模板；review-infra README；DATA-SOURCES.md 与 tools/daily-watch/README.md——D5-c「共享 IP 级限流」六活文件清零，两处「[推测] 同域共享」被 12-06 实证证伪改「分池」）＋本地侧（12-04.md 勘正、R1/R2/entity×2/profile/queue×3 行/archive、friction-log×2 条）；两档 cron prompt。
