# 2026-12-21 max 评审 r5：近期变更（HEAD=`bc40eb7` + 未提交工作树 + 本地侧）

> 两席串行 + 协调者逐条回源。定稿 **1 Critical / 4 Important / 17 Minor**（+范围外生产运行面 X1~X6）；两席均判 **With fixes**。报告本体落盘不提交，入库/修复波拆笔等用户点名（D10）。

## 一、范围判定

- **已提交八笔**（`2f41e5e..bc40eb7`）：12-12 同秒六笔=r4 修复波（r4 已终审，本场不重评）+ 12-13 两笔知识卡 `273245f`（EXP-20261213-01 落卡）/`bc40eb7`（GSIB 终版回填）。全部已上 origin/main（ahead 0，主检出核）；`bc40eb7` push CI success（run 49092180883）。
- **未提交工作树**（16 文件 +402/-9，快照 2026-12-21 20:48:46）：①`update_cn_liquidity.py` cb 块（集思录转债估值聚合五序列 ~207 行）+ `_append_many` note 透传；②`run_archive.py` watch 补做查重（`watch_backfill_conflicts` + append_open 告警，12-16 双会话重复补做实案的机制面）；③`fetch_market_data.py`/`update_cross_asset_history.py` 000832 双表；④三测试文件 +121 行（watch 5 发/cb 7 发/000832 2 发）；⑤文档面（AGENTS/CLAUDE/templates×2/DATA-SOURCES/skill——四源同源协调者字节级自验：新增句 sha 逐字相同、AGENTS↔template diff=0）。
- **未跟踪**：EXP-20261216-01 转债信用重构窗选窗卡 + `_index.md` 同波行 + inbox FRN 底稿四件。
- **本地侧**（叠加面 20:48 时点）：research-profile 四条新行（第 88~91 次）、queue 13 行新条目、friction-log 12-13~12-21 条目、12-16/17/21 三份研究报告、entity 卡、active-context。
- 生产运行面（cron/自动化库）协调者只读核实，归第七节 X 系列。

## 二、方法

两席串行 A→B（沙箱 `/tmp/maxreview-20261221-{A,B}`，HEAD=`bc40eb7`+20:48:46 叠加，22 文件与快照 sha256 逐字节一致双验；`config/*.env` 密钥零叠加；review-infra selfcheck PASS；nonet 双席零拦截记录）+协调者逐条回源与独立线索 K1~K20 交叉（私有目录物理隔离，`/tmp/.mr-private-20261221/`）。席 A=代码与测试（基线+15 发变异+cb 边界矩阵+watch 查重 13 项边界+真实账本复算+000832 生产面+冻结四档 sweep）；席 B=知识卡数字三方对拍+底稿 9 组抽查+提交信息改动级对照+登记面对账（queue 13 行/friction/CHANGELOG/数据源表/启停留痕全表/watchlist 判别法实跑）+研究报告两份抽查。

## 三、结论

**定稿 1 Critical / 4 Important / 17 Minor。席 A 判 With fixes、席 B 判 With fixes（以「未提交波可否照单提交」为口径：Critical 必须先修）。**

- Critical 一条（两席独立撞线互证）：`test_update_cb_valuation_free_tier_guard` 真时钟炸弹——基线非绿（1 failed/1753 passed）、Q-20261220-01 冻结周检四档全红的**本体**、照单提交当晚 CI 即红。
- Important 四条：源标签错位（cb 分支）、000832 接线生产失效零告警、EXP-20261216-01 溯源注记失实、集思录未入数据源表。
- 功能面：watch 补做查重设计质量高（真实账本复算逐位一致）；cb 块降级语义完整；EXP-20261213-01 两笔是「提交信息↔树改动级对照」模范样本（九条声明逐条可指认、15 组数字三方一致、9 组底稿抽查零偏差）；profile 四行 30+ 抽验仅 1 数字无报告对应。
- 范围外撞见生产运行面六项（X1~X6）：12-19 全天三档零产出且不进任何自检窗、TIP 金丝雀停 12-16、新 cron 档零启停留痕、档位级失败无告警无诊断、jisilu cookie 已配 5 天未生效、000832 序列四天零落盘。

## 四、席 A：代码与测试（0C/3I/9M，With fixes）

基线：护栏全量 **1 failed / 1753 passed / 12 skipped**（唯一失败=下述 C-1，即工作树基线 12-17 起非绿；CI 绿只因该测试在未提交面）；ruff 1 error（F841 未用变量 `report`，`tests/test_run_archive.py:865`）。变异 15 发：13 杀 / 1 自然红（即 C-1）/ 1 零锁（`_jsl_post` 内部失败路径）。沙箱终态与初始逐字节一致。

### Critical（≡席 B C-1，同一发现）

- **C-1 `tests/test_cn_liquidity.py:256-266` `test_update_cb_valuation_free_tier_guard` 只在 2026-12-16 当天能过**。`update_cn_liquidity.py:352/:356` 闸门用 `date.today()`（真今天），测试只 mock 了 `datetime`（:257）未 mock `date`——`from datetime import date, datetime` 两名独立，patch 够不到。12-16 当天真今天==mocked 锚（12-16）→放行→`assertRaises(RuntimeError)` 过；12-17 起真今天≠锚→走 ：353「锚不一致跳过」提前 `return` 不 raise→断言落空必红。**即 F4/Q-20261220-01 冻结周检四档全红的本体**（12-20 周检四档全红同 1 测试；12-13 全绿 1752→炸弹随 12-16 接线波引入）；11-28 `test_us_liquidity.py` 写死 2026-12-20 同族第 2 案——按「同一个坑不打第二次补丁」应修根。其保护的 n<100 防有偏闸自 12-17 起无锁。修法（席 B 建议修根+席 A 验证最小补丁）：生产侧 :352/:356 改用 ：343 已有 `now.date().isoformat()` 单一时间源，或测试补 `@patch("update_cn_liquidity.date")`；改后做锚日期变异验证。协调者读码核实 ✓（:352 与测试 mock 形态逐位属实）。

### Important

| # | 位置 | 问题 | 回源 |
|---|---|---|---|
| I-1 | `update_cn_liquidity.py:424` | cb 分支 `used.add("eastmoney-datacenter")` 源标签错位（copy cn10y :409 未改；写入行 `source="jisilu-webapi"`）——违反 M-3「账本记实际写入源」，`--only cb` 单跑账本谎报。复刻实验：data-close `sources=['eastmoney-datacenter']` vs 行内 `jisilu-webapi` | 协调者 diff 独立撞线（K2）✓ |
| I-2 | `update_cross_asset_history.py:353,422-434` | **000832「18:10 链自动增量落 series」生产失效零告警**：fetch 空→`return "empty"`→main `stats["skip"]+=1`，不进 failed_tickers、不进 missing、退出码 0；生产事实=`data/market/series/000832.jsonl` 四个生产日（12-16/17/21 三跑+12-16 手工）零落盘（`find data -name '*000832*'` 零命中，阳性对照 000300 命中 26 文件）、三档 close `missing=[]`。empty 静默系族级形态（旧票同吞）。东财侧 empty 根因（push2his 对「1.」段指数 secid 空返回？）需联网分诊 | 协调者读码+生产面独立撞线（K3）✓ |
| I-3 | EXP-20261216-01:40（席 B） | 「（[数据] 本地 series 000832）」溯源注记失实——序列从未建成（2026-12-16.md:181「首建撞限流未成」→2026-12-21.md:186「连续四晚未成」），研究当日实际通路=东财 kline 现拉自算；84.1/23.8 两分位当前唯一载体是报告文本，无可复算序列 | 协调者读卡核实 ✓（:40 原文） |
| I-4 | AGENTS.md 数据源表/DATA-SOURCES.md（席 B） | **集思录（jisilu-webapi，`update_cn_liquidity.py:64/:371`）已进生产 18:10 链但两数据源表零登记行**——对照同波 000832 四文件登记，登记标准不一致；「新源进表即受结构锁」的机制在此绕过 | 协调者 grep 独立撞线（K5）✓ |

### Minor（9 条）

M-4 `_load_jsl_cookie`（:221）cwd 相对锚 vs data_root 脚本位锚不一致（main 传 workspace 锚定 config dir）；M-5 missing reason「未配置前本序列不落盘」文案与生产实况（已配 5 天仍免登录）错位，排障被带偏；M-6 BOM 首行静默 None（`utf-8-sig` 一行修；生产文件已实测无 BOM=首 3 字节 "CB_"，故 M-6 非本案根因）；M-7 `_jsl_post` 内部路径零测试锁（补 mock `subprocess.run` 单测）；M-8 CHANGELOG「测试 4 文件 102 绿」今日不可复现（92+1 实况，当日口径未注时效）；M-9 band 空集 raise 文案「样本不足」不精确；M-10 skill「停机/隔日补做」第 1/4 条未注明 cb 五序列停机日不可回补（快照价锚=今日闸，停机日行永久缺失）；M-11 000832 禁入 `_CORE_INDICES` 无测试断言（清单制防护成立但无锁）；M-12 fetch 侧 000832 表项仅间接锁（两表同值不变量）。

### 亮点

watch 查重判别键（started 日>trade_date 补做对补才命中、实时双档不误报、closed/open-未close 区分、kind 双层防护单层破坏有兜底、真实账本复算 12-15 命中 1126/1132 双行/12-14 零命中与 CHANGELOG 逐位一致）；cb 块降级语义完整（不连坐退出码、missing 记账、防有偏闸 99/100 边界、幂等 skip 不假报错〔`_append_many` 「已有」转 skip，同日二跑 skipped=5 实证〕、note 透传 n/n_total）；闸门边界 15:04/15:05/周末冻结/105 行含 5 脏值全对拍；影子序列三层防护成立（`_CORE_INDICES` 清单制/裸码禁入 `_cn_quote_symbol`/persist 只写 watchlist 票）；变异一锁一发精准红。

## 五、席 B：知识卡 / 登记面 / 数字重导（1C≡C-1 / 3I〔I-3、I-4 计入，B-I4 销案〕/ 8M）

**B1 EXP-20261213-01 两笔（零立案）**：15 组数字 source 卡↔EXP 卡↔_index 三方一致；底稿抽查 9 组零偏差（-22.0%=frn-gsib 转写 :3958、-40bp/$235→$212bn=:4084-4088、23.003=:1195、+26%=:22527、+132.1%=:23128、+0.4%=:569、-8.8%=:23125、-3.7%=:23130、表 4 基线=:3588；「表 4/7/8」表号核实一一对应）；提交信息↔树改动级对照逐条相符（273245f 恰 2 文件、bc40eb7 九条声明逐条在 hunk 可见）；「source/concept 卡 gitignored 不随笔」核实（`.gitignore:55-56` + 叠加面存在）；frontmatter 20 键与 EXP-20261209-02 逐键一致、based_on 无缩进前科形态。

**B2 EXP-20261216-01**：12 组数字与研究报告逐位一致（428.22/3,460 根/84.1%/542 根/23.8%/-12.95%≈-13.88%/150.08/884 亿/600 亿·400→309/10.5%）；分位复算不可行（序列不存在，见 I-3）；_index 行与卡面 summary 脚本验证逐字节一致；「单样本挂起」「双窗并报」表述自洽、引用 ID 全存在。

**B3 profile 四行**：序号 87→88→89→90→91 连续；每行超 3 个数字对拍全对（胜宏 PE 10.6%/25.7%、BPS +104%、29.2x=1261.4/43.12；涛涛 2.9%/332.15%/16.0x；盐湖 8.84→35.90/27.86→54.33/-305 亿、n=1,299 后 55%、-25.51 亿、9.99x→12.2x、-85.08 亿）；「preflight 未直接召回」有收据留痕 ✓；queue 13 行状态↔实物全对上；check_queue_tables OK（2 表/38 行/332 记录行）。

**B4 登记面**：启停留痕全表复核——I-13 立法后生命周期三起全有痕（07819dc4 恢复 :1183、c2895bd5 paused :1389、45e0fe47 删除 :1402）、零提及 5 档全系 pre-rule 建档无立法后事件=无违法档；**B-I4 三档 updated 时间戳 20:48-49 簇已由协调者定性销案**（见第八节）；friction 12-16 实为 5 条（事实件「×4」系协调者计数勘误）；12-16 并行补做条↔run_archive 查重功能逐项咬合；CHANGELOG 三条登记文件清单↔16 文件吻合、五序列名与代码逐字一致；数据源表 000832 句两表在案（I-4 集思录缺行）；skill↔prompt「零 cron prompt 变更」声明成立、执行歧义低；watchlist 000792 行已修位（:47 紧贴 :46 数据行、parse 实跑 82 条命中，81→82 验证口径达成——friction 12-21 条当日闭环核实）。

**B5 研究报告抽查（两份）**：cb-etf/盐湖两报告四模块结构完整（技术面验证三值判定、双窗分位、反方 4/7 条、触发器表带时间变量、Wiki check、preflight 收据）；20+ 抽验数字全对上各自标注。

**Minor（8 条）**：M-5 胜宏报告 :65 BPS 38.57 vs :127/:184 38.98 无日期标注；M-6 profile :147「非经常合计仅 0.65 亿」报告无对应（报告 :102 只营业外 ±0.16 亿）——补来源标注或改引报告口径；M-7 CHANGELOG :7「DATA-SOURCES 同句登记」措辞过强（实为缩略改写，四份 AGENTS 族才是 sha 同句）；M-8 EXP-20261216-01 based_on 裸 ID 混格式（:13-15）；M-9 EXP-20261213-01:57 替代方案摆幅未标「附加费层（表 8）」口径（source 卡 :51 三值为分数层表 7，两卡各自忠实底稿、口径不同层）；M-10 friction 12-17~12-20 五条 bullet 附挂未立 `## ` 标题（`grep "^## "` 扫描漏）；M-11 四文件登记句 `1.000832` 无机械锁（可选）；M-12 18:10 prompt 第 4 条描述句未含 cb 块（下次 prompt 窗口顺手补）。

**亮点**：bc40eb7 是「提交信息↔树改动级对照」模范样本；数字纪律扎实（三方 15 组+底稿 9 组+profile 30+ 全对）；口径诚实度高（单样本挂起/双窗并报/剔一次性并列陈述）；登记面三向闭环；知识复利真实（信用重构窗推进 EXP-08-01 谱系）。

## 六、K 系列线索去向（协调者 20 条）

| 线索 | 去向 |
|---|---|
| K1 cookie 三天零生效 | 席 A M-4/M-5/M-6 代码面 + 协调者生产面排除 BOM → 收敛「cookie 值失效/被 jisilu 判游客」待拍板（X5/D4） |
| K2 源标签错 | =席 A I-1（独立撞线互证） |
| K3 000832 零落盘 | =席 A I-2（独立撞线互证，席位补全 empty→skip 代码链与族级定性）（X6/D3） |
| K4 实时表项无消费方 | 席 A A5 实锤（快照票池无 000832、唯一消费方 `fetch_eastmoney_global_quote`:1394 按票触发）——前瞻性登记无现役消费者，未立案 |
| K5 集思录未入表 | =席 B I-4（独立撞线互证） |
| K6 append_record 同日 raise | 席 A 实验证伪风险面（`_append_many` 「已有」转 skip，skipped=5 无 raise）——数据面幂等成立，销案 |
| K7 12-19 全天缺口 | =X1（协调者生产面） |
| K8 TIP 停 12-16 | =X2 |
| K9 冻结四档红 | =C-1 定位（两席独立撞线；Q-20261220-01 的答案） |
| K10 启停留痕 | 席 B B4 复核=无违法档；aa5bfff2/e15cebe5 pre-rule 建档零提及=X3 补记候选 |
| K11/K12 failed error=None、盘前失败 | =X4 |
| K13 知识卡数字 | 席 B B1/B2 全对（零立案） |
| K14 prompt 零 cb | =F3/B4 核实成立（声明属实） |
| K15 profile 四行 | 席 B B3 全对（仅 M-6 一处） |
| K16 feishu partial→ok | 正常续推形态，注记 |
| K17 watchlist 000792 | 席 B B4 核实已修位+82 条命中（当日闭环） |
| K18 EXP-12-16 rebuild | 席 B B2（summary 逐字节一致） |
| K19/K20 | 快照时点纪律（已执行）；B-I4 时间戳簇=K19 同族，已销案 |

## 七、范围外撞见：生产运行面 X 系列（协调者 automation_runs 库副本只读核实）

- **X1（12-18~12-20 停机窗——〔12-22 勘正：初版误判 12-19 为周五交易日；周历核实 12-17=周四/12-18=周五/12-19=周六/12-20=周日/12-21=周一，初版三处定性撤回〕）**：真实缺口=**12-18（周五）**：18:10/18:25 双档 computer_asleep、18:10 档 running 卡死至今、收盘档与 series 12-18 根双缺——由 12-21 晨盘前自检（c 项+series 尾行）检出、12-18 根已由 12-21 18:10 档自愈补上（511380 尾 6 行=12-14/15/16/17/18/21）、收盘档缺失经 12-16 先例维持未补（补否另听点名）；**12-20（周日）**：18:10/18:25 双档 failed（error=None）——由 12-21 晨 a 项「昨日 batch 全缺」红色警告抓到 ✓。初版「12-19 全天三档零产出+收盘档缺失+隔日自检窗盲形」撤回：12-19=周六非交易日（08:35 盘前档 cron 1-5 不排程属正常、18:25 档三组 open 正常在账、周末无收盘档=正常形态），d 项跳过周末系**正确设计**而非盲形；12-19 18:10 档 running 卡死为真异常但周六零增量损失小。残余防御面=孤立中间全缺日（如周五睡+周六缺+周日恢复，该日不进昨日窗也不进 d 项交易日窗）——D7② 中间日扫描保留为**防御性扫描（无实案）**。
- **X2（TIP 金丝雀停 12-16）**：尾行 12-16（recorded_at 12-17 10:26Z）；12-17/19 实跑零落行（yfinance 失败恒 exit 0+ledger missing）、12-18 asleep、12-20/21 档 failed。连续 5 自然日无新读数；prompt「连续 7 天失败才 friction-log」门槛未达。2 日防抖一直挂 12-16 旧读数（-0.2）。
- **X3（cron 档启停留痕缺口）**：aa5bfff2（前导链巡检，runs=8，今晚 20:00 刚跑）与 e15cebe5（海康监控，11-07 建）friction-log 零提及——系 pre-rule（12-07 I-13）建档，无立法后违法；补记与否待拍板。
- **X4（档位级失败无告警无诊断）**：12-20 18:10/18:25、12-21 08:35/18:10/18:25 五档 outcome=failed 全部 **error=None**（3~13 秒败）；12-21 盘前 08:35 failed 4 秒→09:34 用户手工重跑 succeeded。turn failed 无自动重试、无告警出口（TIP/ERP 的 friction 门槛只覆盖脚本级失败）。
- **X5（jisilu cookie 已配 5 天未生效）**：`config/jisilu.env` 键值 593 字符、mtime 12-16 13:44；12-16/17/21 三档 missing 均免登录文案（n=29/30）。BOM 已排除（首 3 字节 "CB_"）；生产 cwd=仓根（workspace_path）使 cwd 候选弱化；收敛=cookie 值失效（会话过期/复制不完整）或 jisilu 对 curl+cookie 仍按游客对待——需用户重配 cookie 或放行联网分诊。
- **X6（000832 序列零落盘）**：=I-2 生产面。东财 push2his 对 `1.000832` 的返回内容需放行联网重放 `fetch_kline_rows("1.000832")` 分诊（东财域探测纪律须放行）。

## 八、登记面与账本 + B-I4 定性

- run_archive verify（主检出 20:44）：全部干净（本波未动已入账产物）。
- 四模块账本体检 OK（36 序号/profile 83 行）；check_queue_tables OK。
- **B-I4 定性（销案）**：07819dc4/2b56f6a0/c2895bd5 三档 automations `updated_at`=12-21 20:48:56/20:49:08/20:49:31（评审窗内）——三档 prompt 现值与 20:48 导出件 **verify 逐字节一致**（6632/6629/2854 三发全「一致」）=内容零变化；被 touch 集与协调者导出集（1810/0835/1825）不同、1e7fca91 未被 touch=排除本协调者三工具（全部走只读库副本，代码有据）。定性=无害 touch 伪迹（操作者不可考，候选=平台伴生/并行会话 UI 操作），非 CronUpdate、无双登记缺口。
- CI：`bc40eb7` success；origin/main=bc40eb7、ahead 0。

## 九、不可证 / 待验证清单

1. X5 cookie 失效根因（联网分诊或用户重配后自证）。
2. X6 东财 push2his 对 `1.000832` 返回内容（联网重放，东财域探测须放行）。
3. 12-19 08:35 零运行记录的确切机制（asleep 未补记 vs 未派发——工具层无审计）。
4. 12-19 18:10 running 卡死会话内部状态（sess_9c0c086c）。
5. 「测试 4 文件 102 绿」12-16 当日口径（现值 92+1，当日组合无法重构）。
6. B-I4 touch 操作者（平台层若有审计可查）。

## 十、证据索引

- 沙箱：`/tmp/maxreview-20261221-A`（基线+15 变异+exp_a3/a3b/a4+mutate.py+report.md）、`-B`（对拍脚本+report.md）；两席报告快照存 `/tmp/.mr-private-20261221/seat-{A,B}-report-snapshot.md`。
- 协调者：`/tmp/.mr-private-20261221/`（coordinator-clues.md、facts1~5、dirty-sha256.txt、prompt×3、list_automations.py、verify_prompts.sh、seat-ids.txt、report-draft.md）；`/tmp/coordinator-20261221-r5/seats/`（任务书 A/B+事实件 A-F1~F4、B-G1~G4）。
- /tmp 易失，定稿以本报告与仓内文件为准。

## 十一、拍板项（pending，等用户）

| # | 项 | 内容 |
|---|---|---|
| D1 | C-1 炸弹修复 | 生产侧单一时间源（`update_cn_liquidity.py:352/:356` 改 `now.date()`）和/或测试补 `@patch(date)`；顺修 F841（test_run_archive.py:865）；修后锚日期变异验证；Q-20261220-01 定位结果回填 queue 行 |
| D2 | I-1 源标签 | `used.add("jisilu-webapi")` 一行；已落盘三档 close 行 sources 是否 amend 勘正（评估飞书重推） |
| D3 | I-2/X6 000832 | ①放行联网分诊东财 push2his `1.000832`（东财域探测须放行）；②empty 可见化机制拍板（新票首周 empty→告警/missing） |
| D4 | X5 cookie | 重新复制完整 CB_JSL_COOKIE（用户侧动作）或放行联网分诊 |
| D5 | I-3 注记勘正 | EXP-20261216-01:40「[数据] 本地 series 000832」改「东财 kline 现拉自算（接线日 series 未落库）」；序列建成后复算两分位回写（gitignored 本地侧可直接落） |
| D6 | I-4/X3 登记面 | AGENTS/CLAUDE/templates×2/DATA-SOURCES 补集思录源行（正常写表即受结构锁）；friction 补 aa5bfff2/e15cebe5 pre-rule 建档留痕行 |
| D7 | X1 缺口处置 | 〔12-22 勘正：12-19=周六，「12-19 收盘档补做」系伪缺口不执行——用户拍板基于初版误判，采信勘正；12-18（周五）收盘档缺失=真缺口、12-21 晨已点名维持未补（12-16 先例），补否另听点名〕；停机中间日防御性扫描已落盘前 a 项+skill（见 D7②） |
| D8 | X2/X4 档位失败面 | ✓（12-22 执行）：automation_runs_health.py 新脚本+盘前 f 项（见十三节）；TIP 连续失败观察（12-22 18:25 档第 4 实跑日） |
| D9 | Minor 处置范围 | 席 A 9 条+席 B 8 条（共 17 条，无重叠）——全修/核心修/登记不改三档选一；含事实件勘误（friction 12-16 实为 5 条）与 M-10 friction 标题格式 |
| D10 | 报告入库+修复波 | 本报告入库+queue 登记+修复波拆笔提交——点名才做 |

## 十二、执行与协调者自伤

- 搭台两处一次性小疵（均为协调者临时脚本，未涉仓内工具，不记 friction-log）：①`automation_prompt.py` 不吃短 id，三档全量 id 重跑；②自写叠加校验循环一行脚本错（改 python 重写即过）。沙箱建成与评审不受影响。
- 协调者本会话踩仓规 zsh 坑一次：`set -- $pair` 不分词（未加引号标量），verify 脚本改落 .sh 用 bash 跑即过——一次性。
- 席位运行：A 席 21:03 派发、21:36 交稿（8.2M tokens/106 工具调用/33 分钟）；B 席 21:37 派发、21:52 交稿（10.7M tokens/107 次调用/14 分钟）。两席 nonet 零拦截记录、沙箱收工干净、密钥零叠加。

## 十三、终态回填（2026-12-22 用户拍板 D1/D3/D4/D9 当日执行完毕；本节随执行入库）

- **D1 ✓**：C-1 修复双保险=生产侧单一时间源（`update_cn_liquidity.py` 闸门 `:352/:356` 改 `now.date()`，:357 起 `fetch_cb_bonds(config_dir=data_root.parent/"config")` 顺修 A-M4）+测试补 `@patch("update_cn_liquidity.date")`；F841 顺修（`test_run_archive.py:865` 去未用赋值）。变异三发验证：V1' 撤测试 mock（签名同步）生产自足 **PASS**／V2 撤生产单一时间源测试 mock 兜住 **PASS**／V3 两撤=原始缺陷 **FAIL**（锁死确认）；复跑修复态 PASS。护栏全量 **1761 passed / 11 skipped 全绿 + ruff 全净**（基线 1 failed → 0）。Q-20261220-01 回填 done（cron 静态分诊①「无真实钟依赖」判定有误已勘注；sweep 失败名丢弃盲点=修根候选另行）。
- **D3 ✓（分诊完成，「东财空返回」假设证伪）**：`fetch_kline_rows("1.000832", beg)` 单发重放 **478 行正常**（2025-01-02~12-22，含当日 423.46）；`0.000832` 0 行（1. 段正确）。通路无恙 → 生产四日零落盘=当时限流/断连态下 fetch 空 → `empty` 静默吞（I-2 机制面原样成立，**empty 可见化机制修复仍待拍**）。**序列已建成**：手工 `update_cross_asset_history.py --tickers 000832` 落盘 535 行（2024-10-13~12-22 全窗，source=eastmoney-kline），batch-crossasset 自动入账；今晚 18:10 档起增量自愈链恢复〔r6 勘注 2026-12-25：未兑现——000832 序列停 12-22、HG00Y 停 12-16（r6 X5），改由 Q-20261225-02 替代源接线承接（`9836d7b`，验证窗=12-26 18:10 生产轮）〕。**两分位复算终验**：全史窗 3,465 根/p50=356.4/**84.1% 逐位复现**；重构窗截至 12-15 口径 n=542/**23.8%（129/542，严格 < 口径）逐位复现**、p50=470.2≈卡面 470.7——EXP-20261216-01 数字全部站得住（B-I2 的「无可复算载体」解除；卡面溯源注记勘正仍属 D5 未点名）。
- **D4 ✓（分诊完成，根因收敛）**：游客基线（无 cookie）=code 200、30 行、prompt「游客仅显示前 30 条转债记录」；**cookie 态与游客基线逐字同响应**（值 601 字符行已正确读出并随 `-H @file` 发送，不进 cmdline、响应文件不留盘）→ **cookie 值不被 jisilu 认（过期/复制不完整）**，用户侧动作=重新从浏览器复制完整 Cookie 写入 `config/jisilu.env`；A-M5 的两分支文案已保证复现时可区分两态。
- **D9 ✓（16/17 条全修+1 证伪销案）**：A-M4 config_dir 锚 ✓／A-M5 cookie 两分支文案（已配置态→「仍按游客口径…cookie 可能已过期」）+新锁 1 发 ✓／A-M6 `utf-8-sig` +新锁 1 发 ✓／A-M7 `_jsl_post` 补 3 发锁（code≠200 重试尽 raise/curl 败 raise/**cookie 进 cmd 断言**=X5 机制面首锁）✓／A-M8 CHANGELOG「102 绿（当日口径）」注记 ✓／A-M9 band 空集独立文案 ✓／A-M10 skill 第 1/4 条 cb 不可回补注记 ✓／A-M11 `_CORE_INDICES` 断言新锁 1 发 ✓〔r6 勘注 2026-12-25：该锁初版形态 `assertNotIn("000832", _CORE_INDICES)` 系空锁——清单元素为 dict、字符串恒不相等（席 A 变异 M9 零杀实锤）；实修=改取 code 字段列表、变异立红，随本日 tests 笔入库（I-3）〕／A-M12 知悉（间接锁可接受，不另加锁）；B-M5 胜宏 :65 补双值关系注记（38.57 实算 +102% 与 +104% 不自洽，断裂叙事以自洽口径为准）✓／B-M6 profile :147 补「未入报告、引用前回源」标注 ✓／B-M7 CHANGELOG 登记措辞分写（AGENTS 族 sha 同句+DATA-SOURCES 缩略）✓／B-M8 EXP-20261216-01 based_on 三裸 ID 补全路径 ✓／B-M9 EXP-20261213-01:57 补「附加费层（表 8）vs 分数层（表 7）」口径注 ✓／B-M10 friction 12-17~12-20 五条补 `## ` 标题 ✓；**B-M11 证伪销案**——变异实测 AGENTS 改 `1.000832` 后 contract 两发立红（模板字节一致+fetch_symbol_tables 登记锁），五文件登记句已被现有网覆盖，席 B 系检索盲区；B-M12 按席 B 建议挂「下次 18:10 prompt 窗口顺手补 cb 描述句」。新增测试共 **6 发**（BOM/`_jsl_post`×3/cookie 配置态/`_CORE_INDICES`），目标四文件 111 passed → 全量 1761 绿。
- **12-22 用户全表确认（D2~D10）当日执行完毕**：D2 ✓ 源标签改 `jisilu-webapi`（三档 close 行 `sources_used` 核实不含错误标签=无需 amend）／D5 ✓ EXP 卡 :40 注记勘正+复算终验补注／D6 ✓ 集思录四文件同句+DATA-SOURCES 行（contract 先红后绿）+friction 两档 pre-rule 建档补记／D7 ✓ 勘正执行（12-19=周六伪缺口不补；12-18 维持未补另听点名；中间日防御性扫描落 a 项+skill）／D8 ✓ automation_runs_health.py+盘前 f 项（CronUpdate 6629→7151 字符 verify 闭环）／D10 ✓ 拆笔提交（见下）。**D7 执行中的周历勘正**：初版 X1 误判 12-19 为周五交易日（mootdx 全池 bars+东财两指数一致无 12-19 根触发复核）——12-19=周六非交易日，「收盘档补做」系伪缺口撤回；真缺口=12-18（周五，已检出/series 已自愈/收盘档维持未补）与 12-20（周日双档 failed，a 项已抓）。集思录 cookie 用户 12-22 重配，首落盘待观察〔r6 勘注 2026-12-25：未兑现——12-23/24/25 三轮仍游客口径 n=29~30（r6 X6），重配未生效待分诊〕。
- **仍未点名 pending**：~~D2/D5/D6/D7/D8/D10~~ 全部 12-22 执行完毕；遗留=Q-20261222-03（empty 可见化机制候选）+Q-20261212-02（HG00Y）+12-18 收盘档补否（另听点名）。
