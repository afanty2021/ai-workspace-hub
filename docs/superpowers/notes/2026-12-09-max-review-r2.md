# 2026-12-09 max 评审 r2：近期变更（`3300c11..5077417`，12 笔 + 当日本地侧）

> 三席串行 + 协调者逐条回源。评审期间主检出只读（HEAD=`5077417`，树净，领先 origin/main 26 笔、未推送）；修复与推送均等用户口令，本报告落盘时未提交。
> 上一轮（上游合并评审）报告：`docs/superpowers/notes/2026-12-09-max-review.md`；本轮查出该报告两处口径问题，见第六节末。

## 一、范围判定

- **被评审对象**：`3300c11..5077417` 共 12 笔、39 文件 +1360/−108。

| 组 | 笔 | 内容 |
|---|---|---|
| 并行两笔（上一轮评审之后、合并之前落地） | `7488b1e`、`87842a7` | TIP 通胀金丝雀接线；FMP 免费钥匙换新 + `/stable` 迁移 |
| 合并落地 | `29508bd` | 二次合并（父 `3300c11` + `87842a7`），仅 CHANGELOG 冲突 |
| 修复波 | `75f95cf`、`5d22296`、`11fd102`、`e098b94`、`fdf2042` | CI 收敛；两处补锁；fork 文档整备；review-infra 凭据扫描两段式；上轮报告入库 |
| 知识与协议 | `865c562`、`33a326f`、`79c3f36`、`5077417` | LEAPS 两卡；cron 档位纪律（协议四处）；纽威 profile 行；纽威三卡落注 |

- **范围漂移（事实）**：开场工作树有 10 改 2 新增未提交，协调者摸底途中被并行会话落成 4 笔（`865c562`/`33a326f`/`79c3f36`/`5077417`）；范围按 SHA 重钉，三席沙箱均以 `--head 5077417` 构建。
- **本地侧面（评审快照，12-09 19:00–21:00）**：TIP 序列与账本、12-09 日报、两档 cron prompt（`automation_prompt.py export` 回读）、纽威研究报告与本地财务/估值数据、LEAPS raw 与摄入卡、queue、friction-log。
- **不在范围**：网络实测类声明（禁网，且东财域 IP 封禁在身）；GitHub 上 CI 的实际运行；纽威卖方预测/CR9/合同负债等会话拉取数（本地无缓存、无法重导，只做算术自洽检查）。

## 二、方法

- 三席串行（一席交稿 → 协调者回源 → 再放下一席），各占独立沙箱（`tools/review-infra/build_sandbox.sh`，HEAD=`5077417` + gitignored 本地侧叠加，密钥文件不叠加）：

| 席 | 范围 | 沙箱 | 实验面 | 报告 |
|---|---|---|---|---|
| A | `7488b1e` TIP 接线 + `87842a7` FMP 迁移：代码、测试锁、生产现场、提交声明↔树 | `/tmp/maxreview-20261209-r2-A` | 变异 24 发（TIP 14 + FMP 10），9 发幸存者全量复判；`tip_canary_state` 与 `main` 退出路径实验 | `report.md` 163 行 |
| C | `865c562` LEAPS 两卡 + `79c3f36`/`5077417` 纽威 profile/三卡 + `33a326f` 所引 LEAPS 读数 | `/tmp/maxreview-20261209-r2-C` | 数字重导表 20 行（gpcw 差分、估值分位、qfq 重建、本地对照冻结快照重算）；raw 论文逐数字回源 | `report.md` 144 行 |
| B | 修复波四笔（CI / review-infra / 补锁 / fork 文档）+ `33a326f` 四处同源 + 全区间 12 笔声明↔树与逐笔健康检查 | `/tmp/maxreview-20261209-r2-B` | 变异 14 发 + selfcheck 2 发 + SIGPIPE 夹具实验；逐笔 `check_commit_health --full --ruff` | `report.md` 123 行 |

- 席位纪律：主检出只读、不派子代理、Quant-3.11 + 禁网护栏（三席 `nonet.log` 均 0 行）、脚本落文件、变异逐发 sha256 还原核对、零命中带阳性对照、边做边写 `report.md`。
- 协调者：①派发前攒独立线索（`coordinator-clues.md`，不透露给席位）；②席位报不出的面自己核——cron prompt 两档 export 回读、主检出推送态、生产现场（序列/账本/日报/friction-log）；③每席交稿后逐条回源（`verify-{A,C,B}.md`），关键 finding 换打法独立复现：三处编码回退合并变异（I4/I5）、写入端脱敏实验（证伪 I1 的落盘表述）；④三沙箱并发全量一轮试复现 V1。

## 三、结论

**0 Critical / 9 Important（另 1 条待验证）/ 32 Minor —— With fixes（三席均判 With fixes）；建议修复波落地后再推送。**

- **12 笔逐笔健康检查 12/12 绿**（每笔 detached worktree 跑全量 pytest + ruff，ruff 全 0 错）：`7488b1e` 1570/12 → `87842a7` 1589/12 → `29508bd`/`75f95cf` 1596/12 → `5d22296`…`5077417` 1606/12（裸检出口径；带本地侧的主检出=1607 passed / 11 skipped，差 1 例=`tests/test_check_queue_tables.py:537` 缺 gitignored queue 时跳过）。提交声明↔树逐笔改动级对照无「声明超前/落后树」，三笔纯 md 提交自述「freshness 声明盲区」属实。
- **两笔代码的核心实现无需返工**：TIP 的口径（日历月锚/月末钳位/asof 取日）、append-only 幂等、账本降级、`alarm_2d` 写法与预注册一致，8 发变异被预期用例杀死；FMP 的迁移与归一面 6 发（F1–F6）全灭，另 3 发脱敏接线变异存活（即 I1）。生产首日即遇到 Yahoo 限流，missing/告警/exit 0 全按设计走。
- **9 条 Important 分三层**：
  1. **上轮修复面的差口（I4、I5）**——上轮 I-1 点名 5 个调用点、拍板「全修」，实际补锁 3 个；且新夹具全 ASCII，「GBK 锁」在树上的实际覆盖为 0 个调用点（真锁住的是 BOM 形态）。
  2. **TIP/FMP 两笔的守护缺口（I1–I3）**——stdout 副本未掩码 + 三处脱敏接线零锁；历史不足 12 个月时静默成功；防抖前置门零锁。无密钥明文新增落盘面（落盘表述已证伪）。
  3. **知识卡引用错误（I6–I9）**——LEAPS 两卡三组数字写错并写成论文口径，其中 EXP-20261209-02 的能力层命题在两种口径下都得不到论文支撑（I8，本轮最重的一条）；EXP-11-02 新增条目对既有谱系的描述与事实不符。
- **无 Critical**：无数据丢失、无生产行为回退、无新泄漏面；涉事知识卡均为 tentative，裁决与状态不受影响。

## 四、Important

| 编号 | 席 | 位置 | 现象 | 修法 |
|---|---|---|---|---|
| I1 | A（协调者勘正） | `tools/daily-watch/scripts/fetch_market_data.py:82-90`（`_note_fetch_failure`）、`:1594-1601`（degradations 装配）；接线仅 `:72`、`:2063` | 降级链 reason 原样存 `str(exc)`：同一异常文本经 `log()` 已掩，stdout JSON 的 `meta.quotes.degradations[].reason` 副本未掩（Finnhub `token=` / EOD `api_token=` 形态）。**落盘面不漏**：`persist_market_data.py:48-66` 与 `run_archive.py:233` 写入前整 payload 脱敏（协调者实验：两种凭据形态经两条写端落盘均为 `[REDACTED]`）。本笔三处脱敏接线点全量零锁：F7（macro 掩码去 `token=`）/ F8（`log()` 脱接线）/ F9（profile error 去掩）全量 1607 绿 | `_note_fetch_failure` 入口单点过 `sanitize_secrets`；补三 sink×三形态测试；三份同构实现合一（m3） |
| I2 | A | `tools/daily-watch/scripts/update_us_tip_canary.py:118-140` | `MIN_ROWS=30` 只挡取例行数：取到 ≥30 行但历史不足 12 个月 → `compute_rows=[]` → imported 0、missing 空、exit 0。仪表盘可无 missing 停更，连「连续 7 天失败」的人工计数都不触发。同族先例 `update_crack_spread` 对 0 行可算=退出码 1 | 可算行数为 0 → raise（进 missing）；渲染段加陈旧标注（与 m2 同修） |
| I3 | A | `update_us_tip_canary.py:164`；`tests/test_us_tip_canary.py:143-155` | D-B 防抖的 `alarm_now` 前置门零锁：去掉 `alarm_now and` 后全量 1607 绿。唯一看似锁它的 `assertIn("正常", …)` 被月末信号片段的「正常」满足，未锁 verdict 出处。同批零锁：月末行月初边界（席位 M6）、日报段渲染降级 `except Exception` 收窄（M11） | 断言字段不 assertIn 文本：补 `alarm=False∧prev≤0 → alarm_2d=False` 直锁 + 两处边界 |
| I4 | B（协调者独立复现） | `tools/daily-watch/scripts/generate_daily_report.py:58`、`check_setup.py:79` | 上轮 I-1 点名五处调用点（上轮报告 `:40`），`5d22296` 只锁三处；这两处至今零锁。协调者把三处一并回退成 `read_text(encoding="utf-8")` → 护栏全量 1607 passed / 11 skipped，还原 sha 与 HEAD 一致 | 补两发同款参数化（夹具带非 ASCII，见 I5） |
| I5 | B | `tests/test_user_file_encoding.py:24-26` | 新测试的 GBK 腿是空转锁：`CONFIG_YAML`/`ENV_TEXT` 纯 ASCII，gb18030 编码后字节与 UTF-8 相同。fetch `load_env_file` 回退 UTF-8 硬编码全量存活（席位 M2）；`read_user_text` 的 gb18030 退化只被旧 `parse_watchlist` 测试杀 | 夹具加非 ASCII 内容（如 GBK 中文注释行） |
| I6 | C（席位定 Critical，协调者降级） | `wiki/explorations/EXP-20261209-01-external-state-constant-memory.md:6,:40`；`wiki/sources/2026-12-09-leaps-lclm-benchmark.md:31`；`wiki/concepts/lclm-three-capabilities.md:19`；`wiki/explorations/_index.md:47` | Coins swap 消融写「短上下文掉最多 90%、128K 比瞎猜基线差 60%」。论文原文（raw L1781-1786）：swap 占比增加使四模型性能「下降幅度高达 50%」；128K 附近两变体收敛到「约 60%」的水平，低于 naive 基线——60% 是绝对水平不是差距。定性结论（非交换变换最弱）不变 | 四处同步改 50% /「收敛至约 60% 水平且劣于基线」，`rebuild-index --apply` |
| I7 | C | `EXP-20261209-01…md:54`（引号「崩坏主要出现在 64K+」）；概念卡 `:25,:30`；`data/research/Q-20261209-05-thinking-vs-base/README.md:64`；queue Q-20261209-05 行；`865c562` 提交信息 | raw 全文 `64K` 12 处全是坐标轴/设定行，无此表述；论文只给「8K→128K 最多掉 80%」与连续下降，无 64K 阈值。同卡 `:67` 自认「64K 红线是从论文外推的推算值」——同卡自相矛盾 | 去引号，统一为「本仓推算的经验阈值（论文未给阈值）」 |
| I8 | C（协调者加重判读） | `wiki/explorations/EXP-20261209-02-event-probability-over-price-prediction.md:6,:38,:40`；摄入卡 `:38` | ①frontier 三值标「512K」实为 128K 值或他人值：Sol@512K=Kaggle 40.0 / 社媒 28.0 / Forecast 83.1（25.0=Sol@128K、83.8=Terra@128K、社媒 20.0=Sonnet-5@512K）。②「唯一小幅跑赢基线的预测形态」两种口径都不成立：512K 最强模型三任务全部跑赢且 Kaggle 幅度最大（+22.3pp；Forecast +6.7pp、社媒 +6.0pp）；30 模型均值（Table 5）Forecast 0.711 **低于**基线 78.1，Kaggle 0.229 **高于** 17.7，社媒 0.230≈22.0。**协调者判读（推测层）**：卡的能力层命题「事件概率优于价格预测」得不到 LEAPS 支撑——论文原句是「many models barely outperform the naive baselines, especially on the forecasting-related datasets」（raw L416-417）。能站住的只有「多数模型在行情/事件类任务上贴基线」；「事件概率优先」须降为本仓方法论选择（依据=因子层证伪案与可校准评分），见拍板项 D2 | 按 512K 重写三值与模型归属；删「唯一」；能力层段、summary 与标题按 D2 口径改写 |
| I9 | C | `wiki/explorations/EXP-20261111-02-oil-major-dividend-dual-anchor.md:156`（对照 `:115`、`:149`） | 新条目称「按息差读数排序」插入既有完整式，但完整式是承诺强度轴：汇丰 +2.05 排在招行 +3.1~3.4 与 CNOOC +3.6 之上，宏桥 +5.19（卡内最厚）整条消失。排序轴分离的注记方向对，对既有链的描述与事实不符 | 注记改「仅插入点按息差定位，完整式其余沿承诺强度谱系，两轴并存」+ 补回宏桥或注明省略 |

**待验证（不计入 9 条）**

| 编号 | 席 | 现象 | 协调者核实 |
|---|---|---|---|
| V1 | B（I-B3） | 并发 3–4 个全量套件时出现一次 `1 failed, 1606 passed`，死例名未捕获；安静环境两次全绿 | 协调者三沙箱并发全量一轮（20:57–20:58）：三席均 1607 passed / 11 skipped，**未复现**。全套件是否存在负载敏感用例=待验证 |

## 五、Minor（32）

**A 席与 A 侧协调者新增（m1–m13）**

| 编号 | 来源 | 位置 | 现象 | 备注 |
|---|---|---|---|---|
| m1 | A | `update_us_tip_canary.py:164` | 2 日防抖按序列尾两行推导，序列缺口（更新失败日/停牌）时「连续 2 交易日」实为「最近两个可得读数」 | 生产已出现失败日；渲染加「隔缺口确认」注记或措辞改「最近两行」 |
| m2 | A | `format_tip_canary_section` | asof 一年前仍 `state=ok` 照常渲染报警，无陈旧标注（ERP 段有 45 天陈旧先例） | 与 I2 同修 |
| m3 | A | `fetch_market_data.py:64-72`、`fetch_macro_data.py:95-101`、`check_setup.py:222` | 三份同构脱敏实现并存且互不锁；macro 版只归一 `changePercentage` 一键 | 并入 I1 修法 |
| m4 | A | `update_us_tip_canary.py:191-196` | 「仪表级任何失败恒 exit 0」的字面边界：argparse 用法错=exit 2，`resolve_data_root`/import/`batch_ledger` 失败在 try 外=非零。设计合理，可研 §4.2 宜注明边界=运行时数据/网络失败 | 文档注记 |
| m5 | A | `update_us_tip_canary.py:93-94,:103`；`fetch_market_data.py:1735-1740` | `fetch_tip_closes` 无直接测试（过滤/tz/同日多段/800 天窗与 `MIN_ROWS` 边界均零锁）；`item.get("eps", …)` 对「键在值为 null」不回退——stable 是否返回 `eps=null`+`epsActual`【待验证·禁网】 | 补 fetch 层测试 |
| m6 | A | `system/skills/daily-watch.md:94` | 账本段 18:25 档枚举漏 `batch-us-tip-canary`（同文件 `:81/:141` 有） | 补登 |
| m7 | A | `tools/daily-watch/scripts/generate_daily_report.py:549` | docstring 仍写旧端点名 `earning_calendar`（迁移后=`earnings-calendar`） | 与 m13 同笔改齐 |
| m8 | A | `fetch_market_data.py:2135-2140` | `fmp_tickers` 只排 CN/.HK/.TDX，13 只跨资产票进逐只 FMP quote——免费档大概率 402，每日 Warning 噪音+无谓配额（≈27 次/日 ≪250，配额结论不变） | 加 US 个股符号域门控 |
| m9 | A | `tools/daily-watch/scripts/save_custom_data.py:112-126` | `append_record` 每行全文件重写，300 行回补为 O(n²)；实测约 0.17 秒/行，量级可接受 | 仅注记 |
| m10 | A | `tip_canary_state` | 尾行 value=null 回退前一行无注记；绕过 `append_record` 的乱序写手会把文件序当时序（现状唯一写手强制排序+判重，不构成现行 bug） | 防御注记 |
| m11 | 协调者 K1 | `AGENTS.md`/`CLAUDE.md`/`system/templates/{AGENTS,CLAUDE}.md` 数据源表；`DATA-SOURCES.md:13` | 协议四处数据源表对 TIP/`batch-us-tip-canary` 零命中（阳性对照「达摩达兰」命中），而 ERP、货币ETF、RRP、HY OAS 腿均带账本 kind 登记；yfinance 行仍「多市场个人研究备用」，与 DATA-SOURCES「唯一现役用途=TIP 通胀金丝雀」分叉 | 四处同源补登记 |
| m12 | 协调者 K2 | cron prompt：盘前 `automation-c2895bd5` 第零步 a 项；18:25 `automation-2b56f6a0` 第 5 条 | ①「（均 18:25 独立档双命令）」=计数词残留，该档现为三条命令，且同 prompt 自带「计数词禁用」纪律；②「stdout 有 Warning 行」——脚本 `log()` 实打 stderr。两档 TIP 的 kind 名单/补跑分档/第 3 命令/简报格式均已落地 | CronUpdate 两档 + 双登记，见 D3 |
| m13 | 协调者 K6 | `tools/daily-watch/README.md:268`；`generate_daily_report.py:846` | 旧端点名 `earning_calendar` 另两处活文档/注释残留（`git grep`，阳性对照 `earnings-calendar` 多文件命中；`fetch_market_data.py:1705` 与 CHANGELOG/DATA-SOURCES 为迁移史述，不算） | 与 m7 同笔改齐 |

**C 席与 C 侧协调者新增（m14–m26）**

| 编号 | 来源 | 位置 | 现象 | 备注 |
|---|---|---|---|---|
| m14 | C（席位定 Important，协调者降级） | `EXP-20261111-02…md:156` | 「陕煤前瞻（+3.2）」未标出处与口径：有推算基础（陕煤报告 `output/research/2026-11-14-R20261114-11-shaanxi-coal-601225.md:127` 前瞻股息 ~4.8% 减当时 CN10Y≈+3.2），TTM 口径为 +1.98（同报告 L149；纽威报告 L169 用此口径）；同句「前瞻」与「TTM」混用 | 补出处与口径注记；「伊利 +2.74」同补 |
| m15 | C | `EXP-20261209-02…md:6,:45` | RPS -2.81% 是已废弃旧口径，现行 -2.64%（`output/research/R20261110-04-rps-taobo-formula.md:111` 勘误表） | 一句话勘误 |
| m16 | C | `EXP-20261209-02…md:48` | 「IBS 隔夜负效应…证伪」压缩失真：被证伪的是策略超额，隔夜负效应是结构性事实 | 改「IBS 策略」 |
| m17 | C | `EXP-20261209-02…md:47` | 「已冻结为排除器候选」语序反了：RULE-20261201-01 是「排除器用途冻结、规则 status=candidate」 | 改措辞 |
| m18 | C | `EXP-20261209-01…md:6,:39,:42` | 出处挂偏两处：①「8K→128K 最多掉 80%」挂在 state tracking 名下，论文（raw L461/L493）是全 LEAPS 口径；②常数内存标「§2.1/A.3」，原句在 §1 引言（raw L184） | 改出处 |
| m19 | C（上游·本地侧） | 纽威报告 `output/research/2026-12-09-neway-valve-603699-deep-research.md:52` | 总股本 7.753 亿股与其自身市值 316.31 亿/40.58≈7.80 亿、分红 3.27 亿÷0.42≈7.79 亿互证不符 | 报告勘注 |
| m20 | C（上游·本地侧） | 同上 `:54` | 「近三年累计分红 28.11 亿=三年平均净利润 242%」与分年合计 3.95+8.76+12.50=25.21 亿矛盾（疑为支付窗口口径）【待验证：分红公告】 | 报告勘注 |
| m21 | C | 同上 `:54`；`EXP-20261111-02…md:156` | 2026 中期 payout 44.2% 重算为 44.4~44.6%（3.27 亿/H1 归母 7.3338 亿=44.59%；0.42×7.753 亿股口径 44.40%）【公告口径待验证】 | 卡面与报告同改 |
| m22 | C（上游·本地侧） | 同上 `:165,:167` | 「2027E 15.4-16.0x」漏华泰 22.71（316.31/22.71=13.93x） | 报告勘注 |
| m23 | C | `EXP-20261111-02…md:156` | 息差 +2.02pp 是舍入后相减，未舍入 2.027→+2.03pp | 已写进多处，本次不改，复审换 2.03 |
| m24 | C | `EXP-20261111-01…md` frontmatter `:49-65`、`:259` | 挂起链 ticker 口径不对称：本次给 n=1 挂起链加了 603699.SH，链内另一成员 00883.HK 不在；代工链 n=2 先例未给中芯/华虹加 ticker | 口径待定，见 D6 |
| m25 | C | `EXP-20261108-01…md:286` | 挂起纪律名单引用的浔兴/铜陵案卷不在本卡内（仓内均有落点，引用成立） | 可接受，附注即可 |
| m26 | 协调者 K5 | `workspace/research-profile.md:139` | profile 行仍写「裁决观察等待·不入池，WARM 入池提名挂 Q-20261209-02」，而同笔（`79c3f36`）标题、三卡条目、queue Q-02（done）、watchlist、entity 均已是「已入池 WARM」；席位「六处一致、无旧状态残留」一句在此点不成立 | 状态表述改「已入池 WARM」 |

**B 席（m27–m32）**

| 编号 | 来源 | 位置 | 现象 | 备注 |
|---|---|---|---|---|
| m27 | B | `ARCHITECTURE.md:4,:85`；`tools/daily-watch/README.md:267,:279` | 包③ 的换位残留：①仍「六大能力」且表无 masters（有「截至 2026-07-20（v0.7.0）」声明缓解）；②「港股：需要 tushare token，没有则对应股票无数据」与本 fork 的东财/腾讯港股 keyless 链路矛盾（同文件 `:266` 自列 A 股无 Key 降级） | 加 as-of 注记或更新；token 表述双形态化 |
| m28 | B | 上轮报告 `:154` | 「主检出复验 1596 passed / 12 skipped」=合并时点 `29508bd` 的裸检出口径，作为终态偏旧且口径未标；HEAD 终态=1606/12（裸）/1607/11（带本地侧） | 勘注 |
| m29 | B | `tools/review-infra/README.md:76-78` | 凭据扫描节未同步两段式口径（占位符-only 不计），下一位评审者会重踩 12-07 的「+1/交易日」误读 | 补口径 |
| m30 | B | `CHANGELOG.md:10` | 包② 条目「load_config 回退→四编码用例红」措辞过强：席位 M1 变异只有 `[utf-16]` 一腿红（utf-8-sig 腿 PyYAML 容 BOM 仍绿、gb18030 腿 ASCII 空转） | 改「utf-16 腿红」 |
| m31 | B | 上轮报告 `:28` | 自述「22 Minor」，Minor 表实为 m-1..m-20 共 20 条（疑并条后头部计数未回改） | 勘注 |
| m32 | B（协调者证伪主表述后的残余） | `CHANGELOG.md:12` | 7488b1e 的提交信息已写「（gitignore 本地侧）」，CHANGELOG 条目的依据句未标 | 条目补「本地侧」 |

## 六、协调者核实与勘正

**逐条回源**：三席 39 条编号 finding（A 12、C 18、B 9）逐条对源码/卡面/raw 论文/本地数据回读——坐实 35 条（其中 2 条降级）、主表述证伪 2 条（保留勘正后的残余）、待验证 1 条（V1）、答题非问题 1 条（C-M12）。另勘正席位行号一处：B 席引 `tools/daily-watch/README.md:265` 为 A 股降级行，实为 `:266`。

**证伪（2 处）**

- **A-I1 的「可落 snapshot JSON 与 run-log 账本」不成立**：`save_daily_snapshot` 对整个 payload 过 `redact_secrets`（拿不到脱敏器即 fail-closed 拒写），`_append_prepared` 对全部账本行脱敏；协调者实验（`verify_A_I1.py`）把含 Finnhub `token=` / EOD `api_token=` 的 reason 分别送进两条写端，落盘产物明文 False、`[REDACTED]` 各 2。finding 以勘正后的理由（stdout 副本未掩 + 三接线点零锁）保留为 Important。
- **B-I-B8 的「提交信息未标注」不成立**：`git log -1 --format=%B 7488b1e` 第 7 行原文即「…canary-asset.md（gitignore 本地侧）+ workspace/proposals/…」。残余=`CHANGELOG.md:12` 依据句未标，降为 m32。

**降级/改判（3 处）**

- **C1 Critical → Important（I6）**：知识卡数字错，引用前须勘正，不涉功能/数据丢失；按本仓惯例（历轮卡面数字勘正均为 Important）定级。四处传播面属实。
- **C-I5 Important → Minor（m14）**：「无源」不成立——陕煤前瞻 +3.2 有推算基础，问题是口径混用与缺出处。
- **C-I3 并入 I8 并加重判读**：席位判「方向性结论仍被 Table 5 独立支撑」——Table 5 支撑的只是「多数模型贴基线」；按同一张表 Forecast 均值低于基线而 Kaggle 高于基线，方向与卡面命题相反。协调者据此把「命题无来源支撑」标为判读（推测层）交拍板（D2）。

**新增（6 条）**：K1（m11）、K2（m12）、K3（见下）、K5（m26）、K6（m13）五条 Minor + K4 一条观察（第十节）。
- **K3 日报段读数时序**（并入 I2 修法，不单列编号）：收盘日报属 18:10 批量、TIP 更新在 18:25 独立档。12-09 的 18:25 骨架态日报（mtime 18:25:10，协调者 19 时实测）早于 TIP 档 18:26:04 open → 读数 asof=12-08；20:59 人工补跑重生成的日报该行不变（序列当日未更新）。批量耗时长的日子会取到当日刚写入的行——asof 取决于当日批量耗时，段内无「读数截至」注记；常态滞后=2 个美股交易日。

**与派发前线索的交叉比对**

- 独立命中且席位也报：TIP 首跑限流、防抖缺口语义（m1）、exit 0 字面边界（m4）、全文件重写（m9）、`eps` 键-null（m5）、64K 假引号（I7）、EXP-11-02 排序轴（I9）、单位混写（并入 I8）、profile 行旧状态（m26）。
- 线索被证不成问题：序列首行 2025-09-30（协调者心算 800 天窗起点有误，实为 2024-09-30，序列与默认窗自洽——**线索撤销**）；`recall_signals` 键名与 `wiki/_schema.md:177` 及加载器一致；PB 6.68x 用 Q3'26 BPS 6.0731、「BPS 压到 5.98」用 2025 年末 BPS 5.9809，两读数各自成立仅取数日不同；挂起做法与 11-19 代工链 n=2 先例同构；profile 行在「本轮观察」段；Q-20261209-01 已随三拍板回写 done（双登记在位）；两档 CronUpdate 落地成立（附 m12 两处残留）。
- 席位命中、线索未列：I2、I3、I4、I5、I6、I8 的三值错位、B 席全部文档/报告口径项、纽威数字层 m19–m23。

**协调者自身失误（如实记录）**

- 线索 #9 心算日期窗出错，被 A 席的自洽核算纠正后撤销，未进报告正文。
- 协调者变异脚本的定向组点了不存在的 `tests/test_check_setup.py`，该步等于只跑编码文件；I4/I5 的证据取自同脚本的全量那一步。
- BSD `sed`/`grep` 区间量词超 255 报错两次，改用 awk/Python（friction-log 已记）。

**上轮报告两处口径勘注（m28、m31）**：`:28` 的「22 Minor」实为 20 条；`:154` 的「主检出复验 1596/12」是合并时点的裸检出数。两处均不动原文，随修复波在上轮报告尾部加勘注指针。

## 七、通过项（核过且成立的声明）

- **逐笔健康检查**：`check_commit_health.py --base 3300c11 --head 5077417 --full --ruff` 12/12 绿；代码/测试笔 CHANGELOG 全部同笔；跨笔引用写明落点且同波落地（`75f95cf`「README 注明随 docs 笔」→`11fd102`）。
- **`33a326f` cron 档位纪律**：条目本体四文件字节级同一（B 席提取比对）；紧随双登记条；所引 LEAPS 六项读数（30 模型 8K–512K、Princeton PLI+Jane Street 2026-10、arXiv 2610.25919、最多约 1σ、16K 后 plateau、摘要卡属本地侧）逐项与 raw 对上（C 席核读表）——协议条文本无需修改，I6–I8 的问题只在 exploration/sources/concepts 三层知识文件。
- **TIP**：口径实现与预注册 §2 精确一致（日历月锚/月末钳位/闰年/`bisect_right-1`），4 发口径变异全被预期用例杀死；`test_exact_value_anchored` 的 6.76 为四锚手工复算值；账本兜底内部全 try+sentinel。生产序列 300 行升序无重、单位/来源齐；提交声明的「300 行回补/幂等重跑 0/末行 -2.11/月末信号 -1.24」与账本 6 行、序列逐位吻合。
- **FMP**：`_stable_to_v3` 只在 v3 键缺位时补，`normalize_profile` 读取面匹配；`/api/v3` 已跟踪面残留仅注释/测试夹具/史述；object-model kind 枚举漏登被首跑体检抓红当场修入同笔。
- **包②–包④**：I-2 修掉（3 发结构变异全灭）；`build_sandbox.sh:141-160` 两段式写法正确，两发变异均被 selfcheck item5 抓红，9.2MB 早退场景 `-c` 计数正确、假想 `-q` 写法复现 rc=141；真实工作区 22/2/20 复算吻合；包③ 八个 findings 的 hunk 全部改动级可指认，INSTALL Step 2 清单与 `system/skills/` 实际目录 diff 为空。
- **纽威数字层**：估值分位（`valuation_percentile.py` 实跑 28.5/81.1/92.1）、gpcw 单季差分（Q3 归母 -20.14%）、payout 78.08%、DV 3.573%、前瞻 PE 端点、技术面 qfq 重建（MA60/120/250、52 周低、YTD）全部重导一致；四模块第 87 次与 EXP-08-01 第十七次序号连续无撞号。
- **本地对照 Q-20261209-05**：判据预注册先于跑、冻结快照可重算，C 席独立推导 key 六题全对拍（33/36、1/18 vs 2/18、amend 4.14%）。

## 八、拍板项

| 编号 | 事项 | 推荐 |
|---|---|---|
| D1 | 修复范围（9 Important + 32 Minor） | **全修，推送前修完**。建议拆笔：①test 补锁笔（I3+同批零锁、I4、I5、I1 的三 sink 锁、m5）；②TIP/FMP 代码笔（I1 stdout 掩码+三实现合一、I2 零行→missing、m1/m2/m3/K3 渲染注记、m8 符号域门控）；③知识卡勘正笔（I6–I9 + m14–m18/m21/m24–m26 + `rebuild-index --apply`）；④文档与协议笔（m6/m7/m13/m11/m27/m29、K1 四处同源、m30/m32）；⑤本轮报告入库 + 上轮报告两处勘注（m28/m31） |
| D2 | EXP-20261209-02 能力层命题改写口径（I8） | **(a)** 标题与「分工判别」实践结论保留；能力层段改写为「LEAPS：多数模型在行情/事件类任务上贴 naive 基线（30 模型均值 Kaggle 22.9 vs 17.7、社媒 23.0 vs 22.0、Forecast 71.1 vs 78.1；512K 最强模型三任务均跑赢、Kaggle 幅度最大），论文未比较事件概率与价格预测孰优」，「事件概率优先」的依据改挂本仓因子层证伪案 + 评分规则可校准；summary 与 `_index` 同步。**(b)** 只改数字保留命题——不推荐，命题无来源支撑，下次评审仍会命中 |
| D3 | cron prompt 两处残留（m12） | **做**：两档 CronUpdate（去计数词、stdout→stderr），export→带计数断言替换→verify 回读；同会话双登记（CHANGELOG + queue）。属自检口径修正，按「cron 行为变更双登记」走。**协调提示**：并行会话 21:01 登记的 Q-20261209-09（盘前自检扩两项）若获批也改盘前档同一 prompt——CronUpdate 是整串替换，两项须合并为一次 export→替换→verify，避免互相覆盖 |
| D4 | TIP 金丝雀补强范围（I2 必修） | **做 I2 + m2 + K3**（零可算行→missing、日报段加「读数截至」与陈旧标注）；m1 的「隔缺口确认」渲染可选，最低限度把可研/日报措辞改「最近两行防抖」 |
| D5 | 纽威相关卡面与上游报告（I9、m14、m21、m24、m26；m19/m20/m22） | 卡面全修；上游报告三处数字（本地侧、不入库）加勘注段。**m24 需你定口径**：(a) 维持 603699.SH 入 ticker（入池票全量召回）+ 卡内补一句注记——推荐；(b) 回退对齐代工链 n=2 先例 |
| D6 | V1 并发抖动 | 不阻塞：friction-log 记一条待观察；下次并发跑全量复现时抓死例名定位 |
| D7 | 上游遗留子项（hub-ui 行情适配器、I-3/I-7 转上游 issue） | 维持挂 Q-20261209-08 子项，不在本轮处置 |
| D8 | 推送 origin | 修复波落地 + 逐笔 `check_commit_health --full --ruff` 全绿后再点名推送（现领先 26 笔=上游 13+合并 2+并行 2+修复波 5+知识与协议 4；上轮「一次推」建议不变） |

## 九、证据索引

- 协调者：`/tmp/coordinator-20261209-r2/`——`coordinator-clues.md`、`task-{A,C,B}.md`、`verify-{A,C,B}.md`、`prod_check.py`/`prod_recheck.py`、`clue_greps.sh`、`prompt-{c2895bd5,2b56f6a0,1e7fca91}.txt`（cron prompt 回读）、`verify_A_I1.py`/`verify_A.sh`、`verify_C_leaps.py`/`verify_C_leaps2.py`/`verify_C_neway.py`/`verify_C_neway_spot.py`、`coord_mut_B.py`/`coord_mut_B.sh`/`coord_mut_B_out.txt`、`coord_flake.sh`/`coord_flake_out.txt`/`flake_{A,B,C}.txt`。
- 席位：`/tmp/maxreview-20261209-r2-{A,C,B}/report.md`、`scripts/`、`out/`（A 的变异 tsv 与 `full_M5.txt`/`full_M6.txt`；B 的 `mutations.md` 与 `health.log`；C 的重算脚本——C 席未按任务书逐发落盘 `out/`，证据在报告正文）。
- 以上 `/tmp` 现场易失，结论以本报告为准。
- 生产现场：`data/custom/us-tip-canary.jsonl`、`data/.state/run-log.jsonl` L572-575/L592-593、`output/daily-watch/2026-12/2026-12-09.md:63`。
- `friction-log` 核读：评审开始时最后一条为 12-09 14:49（纽威入池序数口径断裂），无 TIP 相关条目（设计=连续 7 天失败才记）；21:01 并行会话新增「18:10 收盘日报档 turn 中途失败」条（见第十节）；协调者追加一条自身绕路、一条对该条的 TIP 勘误。
- 本评审处置登记：`workspace/review-queue.md` 的 **Q-20261209-10**（pending；`-09` 在登记前几分钟被并行会话的「盘前自检扩两项」候选占用）。

## 十、生产现场旁证（不计 findings）

- **TIP 首次 cron 运行失败（K4，观察）**：`RUN-20261209-1826-batch-us-tip-canary` 18:26:04 open → missing「Too Many Requests. Rate limited. Try after a while.」→ exit 0，按仪表级设计走；序列仍止于 12-08（-2.11），当日 10:46 的 300 行回补与幂等重跑（0）不受影响。脚本无重试/退避，单源单点——接线第一天即发生，I2（部分降级静默停更）与 m2（无陈旧标注）正是这个真实失败日暴露的两个补强点。
- 日报 12-09 第 63 行已渲染 TIP 段（-2.11%、asof 2026-12-08、报警·近两行 2 日确认、月末信号 -1.24%）；18:25 骨架态与 20:59 人工补跑重生成的版本该行一致。盘前档首次使用 TIP 段=12-10 08:35，其表现未核。
- **同窗两档 cron turn 失败（并行会话查出，friction-log 2026-12-09 条）**：18:10 收盘日报档 `automation-1e7fca91` turn 中途失败——数据环节完好，新闻/close/飞书推送三步缺失，20:59–21:00 人工补跑闭环（日报重生成、close 收账、飞书重推 2/2 片）；18:25 档 `automation-2b56f6a0` 同样 failed（简报阶段失败，账本行已落）。与本评审相关的三点事实：
  1. **时间线**：三席沙箱最早构建于 19:09:32、首席任务书定稿 19:13:20——18:10–18:26 窗口内没有任何评审席位在跑（当时只有协调者一个会话在摸底）。该 friction-log 条把「评审 r2 并行会话活跃」列为并发同向的推测因素，按时间线评审席位的负载不在该窗口内。
  2. **该条一处表述与账本不符**：「RRP/HY OAS/ERP/TIP 数据全落」中的 TIP 不成立——`RUN-20261209-1826-batch-us-tip-canary` 的 data-close 行记的是 missing（yfinance 限流），落的是账本行、不是数据。协调者已在 friction-log 追加勘误条（只追加，不改原条）。
  3. 协调者三沙箱并发全量（20:57:10–20:58:37，本地 pytest 进程）与人工补跑的日报落盘（20:59:36）时间相邻，未见影响。
- 变更面外：TIP 提交的 `git_head` 记 `83fdded`（冒烟早于提交），生产首跑记 `11fd102`。

## 十一、拍板与执行回填（2026-12-09 晚，Q-20261209-10）

**用户拍板「全修」（D1）**；D2/D5 用户未答，按「未答≠拒绝」惯例取推荐项 a 先行、**标待追认**（同日晚用户已追认，标记解除——见下表 D2/D5 行）；D3/D4 按「做」执行；D6 记 friction-log 待观察；D7 维持挂 Q-20261209-08；D8 推送另听指令（未推送）。

| 编号 | 拍板 | 执行 |
|---|---|---|
| D1 | 全修（9 Important+32 Minor 全处置） | 五笔：笔1 test 补锁 `0a8019f`／笔2 TIP-FMP 代码 `69d5afb`／笔3 知识卡 `bec54f1`／笔4 文档协议+D3 `e8e92b5`／笔5 报告入库+上轮勘注（本笔）；逐笔健康检查见十二节 |
| D2 | **用户追认口径 a**（2026-12-09 晚；原「未答→推荐 a 先行（待追认）」标记解除） | EXP-20261209-02 能力层段/summary 改「多数模型贴基线、论文未比较孰优」，「事件概率优先」改挂本仓因子层证伪案+可校准评分；标题与分工判别实践结论保留；卡内复审记录已同步解除待追认标记 |
| D3 | 做 | 两档 CronUpdate（盘前档 22:42:12、18:25 档 22:41:27）+`automation_prompt.py verify` 回读逐字节一致（6317/2854 字符）；双登记=CHANGELOG 笔4 条目+queue Q-20261209-10 行；与并行会话 Q-20261209-09（其 CronUpdate 22:07 先行落地）不覆盖——本笔在其后单独一次 export→替换→verify |
| D4 | 做 I2+m2+K3 | 笔2 落地：I2 零可算行 raise→ledger missing、TIP_STALE_DAYS=7 陈旧标注、「读数截至」+滞后注记；m1 隔缺口（>5 天）注记同笔；可研卡 D-B/exit0 注记同步（本地侧） |
| D5 | **用户追认口径 a**（2026-12-09 晚；原「未答→口径 a 先行（待追认）」标记解除） | 卡面全修（笔3：I9 完整式+陕煤/伊利出处+payout 44.4~44.6%）；m24 挂起链 ticker 口径=入池票进 ticker（603699.SH 保持、00883 不进，代工链先例同口径）；m19/m20/m21/m22 纽威报告勘注段（本地侧，四条待验证标注保留） |
| D6 | friction-log 待观察 | 2026-12-09 V1/D6 条已记（场景/改法=死例名先抓再分诊、不引入 flaky-rerun） |
| D7 | 维持挂 Q-20261209-08 | 不在本轮处置 |
| D8 | 推送另听指令 | 未推送；main 领先 origin/main 32 笔（上游 13+合并 2+并行 2+上轮修复 5+知识与协议 4+本轮修复波 5+并行会话 Q-20261209-09 落地 1=`99024ed`） |

**32 Minor 处置对账**：m1–m26 全落地，唯 m23（+2.02→+2.03 舍入差）按报告原文「本次不改、复审换 2.03」保留；m27–m32 全落地；m5 的 `eps=null` 形态【待验证·禁网】维持标注。9 Important 全落地：I1a（stdout 掩码）笔2、I1b 三 sink 锁（F7/F8 笔1+抽函数 F9 笔2）、I2 笔2、I3/I4/I5 笔1、I6–I9 笔3。`865c562` 提交信息中的「崩坏主要出现在 64K+」引号句系已入历史不改写，勘正落在 EXP-01 复审记录+source/概念卡+data README+queue Q-05 行。

## 十二、修复波终态

- **逐笔健康检查（`check_commit_health --full --ruff`，detached worktree 裸检出口径）**：`0a8019f`=1624 passed/12 skipped、`69d5afb`=1636 passed/12 skipped、`bec54f1`=1636 passed/12 skipped、`e8e92b5`=1636 passed/12 skipped——四笔全绿、ruff 全 0 错；笔5 为纯 md 笔（本报告+上轮报告勘注，freshness 声明盲区），提交后补跑健康检查确认、结果记 queue 行与会话汇报。主检出（带本地侧）全量终态=**1637 passed / 11 skipped / 48 subtests**（含 `99024ed` 后的树实跑）。
- **测试增量**：+30 发（笔1 +18：I4 四编码参数化×2/I3 直锁+单行锁/M6 月初边界两发/M11 渲染降级三连/m5 fetch 层两发/F7/F8 sink 锁；笔2 +12：I2 两发/陈旧+缺口+截至三发/F9 三发/m8 门控两发/I1a 入口+链路两发）；**变异验证 15 发全灭**（笔1 8/8、笔2 7/7），还原 sha256 对拍全 OK；笔2 中途一处测试桩修准（check_setup 连接失败=requests.get 自身抛异常形态）如实记录。
- **并行会话协作事实**：`CHANGELOG.md` 与 `system/skills/daily-watch.md` 两文件当时带并行会话未提交改动（其 Q-20261209-09 已 22:07 自行 CronUpdate 落地）——笔2/笔4 对这两文件走 index-blob 路径（暂存=HEAD+仅本笔 hunk），其工作树改动原样保留未入库；该会话随即自行提交 `99024ed`（22:44:59，skill 副本+CHANGELOG 登记，经 `git show --stat` 核实恰只含其 hunk，与笔1–笔4 零交叠）。
- **本地侧同步（不入库）**：LEAPS source 卡/概念卡/data README/queue Q-05 行勘注、纽威报告四处勘注段、可研卡 D-B/exit0 注记、friction-log +1（V1/D6）、queue Q-20261209-10 行状态回填、active-context 断点。
