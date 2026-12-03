# 2026-12-02 晚场 max 评审：`b2712d3..e19c0d1` 九笔（上午修复波 r2 对靶复查 + append_frontmatter 修根 + 迈威两卡注记 + EXP-20261202-01 无形价值与质量双因子实证）

- **处置状态（截至 2026-12-02 晚评审回收）**：三席串行回收，协调者逐条回源并跑独立探针后定稿 **1C / 7I / 20M**——A 席（代码 + 变异 + 九笔承诺账 + 上午代码腿 r2）席上 0C/1I/4M → 回源 **0C / 1I / 6M**（增补 `A-M5`/`A-M6`，深化 `A-M3` 机理）；B 席（`EXP-20261202-01` 回测复现 + 7 维压测 + 全链文档）席上 1C/4I/7M → 回源 **1C / 4I / 8M**（勘正 `B-I2` 金融定性并打通 `B-I1` 哑铃机理，增补 `B-M8` 卡内自相矛盾，另牵出上游 `R20261201-01` 范围外连带发现）；C 席（上午文档腿 r2 + `3f4a3d3` 迈威与两卡注记）席上 0C/2I/6M → 回源 **0C / 2I / 6M**（补强 `C-I1` 句内算术自证矛盾，扩充 `C-M3` 第五查残留至 5 处）。**处置（截至 2026-12-02 23:5x）**：用户拍板「全修」——包 ①–⑧ 当日全部落地（包②取方案 a：`screen.md` 第三预设改 50/50 哑铃双腿法），Q-20261202-08 done；联网重跑三项（含退市公司财务源重跑全市场腿 / 申万 PIT 对照 / 顺带复核 F-Score G2）另立 Q-20261202-09 pending。终验：全量 **1377 passed / 11 skipped / 36 subtests**、ruff 净；变异 **9/9 KILLED**（M5 空串判定初跑存活→补 1 例并把 API 断言从「抛 SystemExit」强化为「锁前置门错误信息、排除 YAML 复验兜底」后全杀）；`check_commit_health.py` 真机 `bdcb90c~1..e19c0d1` 缺省档 **bdcb90c 红 / e19c0d1 绿**（A-I1 修根前两笔均假绿）；三面表格网 OK、自证 0 面外、两账本 OK（profile 76 行/观察行 77）、序号断言 84；第五查对本批 Q-id 无活残留。处置明细见第五节末。拆笔：`811b689` fix(infra) 代码腿+CHANGELOG+profile 第 80/83 次行归位 / `951e43d` fix(wiki) 文档勘误腿 / 本笔报告入库。**拆笔自纠一笔**：首拆把 profile 行归位放进文档笔，逐提交健康检查抓出代码笔中间态红（`test_real_repo_ledger_is_balanced` 读未归位的 profile、段外行 2）——包⑤的代码/测试/数据修复三位一体须同笔；三笔均未推送，`reset --soft` 重拆后逐笔 `--full --ruff` 全绿（拆笔判别法「声明超前树」新例，见 friction-log）。push 按用户 2026-12-02 指令执行。
- **范围**：`b2712d3..e19c0d1` 共 **9 笔**（18 文件 +1075/−170）——上午修复波 5 笔：`a691974` fix(daily-watch)（渲染器全表 `table_cell`/`table_row` + `check_table_shapes` + 测试 4→23 例）、`2a4f809` fix(review)（校验器机械网五处补强 + closeout 三面面② `output` + 测试 48→59 例）、`5f0a83e` docs(wiki)（`EXP-20261111-03` 勘误）、`6b60222` docs(profile)（康方观察行三处勘注）、`e1360d9` docs(review)（上午 max 评审报告入库）；下午至晚间新变更 4 笔：`b09235b` fix(append_frontmatter)（`_StoreOnce` 重复/混用守卫 + 4 例测试）、`3f4a3d3` docs(wiki)（迈威 R20261202-02 第 84 次观察行 + `EXP-20261108-01`/`EXP-20261109-01` 注记 + `_index.md`）、`bdcb90c` docs(wiki)（`EXP-20261202-01` 落卡 + `research-profile.md` 检查项 + `screen.md` 第三预设 + CHANGELOG）、`e19c0d1` fix(templates)（补 `system/templates/research-profile.md` 同步修复 `bdcb90c` 契约红笔）。
- **评审方式**：三席严格串行（1308 配额纪律），`general-purpose` 三席——A 席 0.99M tokens / 30 次工具 / 9.4 分钟；B 席 10.65M tokens / 74 次 / 19.7 分钟；C 席 11.61M tokens / 99 次 / 17.3 分钟；任务书 `/tmp/review-20261202-pm-{A,B,C}/taskbook.md`。三席各自独立沙箱克隆（`e19c0d1`）并叠加 787 个 gitignored 本地侧面文件（B 席只读软链 `data/` + 复制 `/tmp/` 两脚本与行业表），全程禁网护栏 `gpy` 执行，`nonet.log` 三席全程不存在（C 席另按有界规则做 exa 一手抽查 4/6 次，零东财域）。协调者派发前独立线索 22 条落盘（`/tmp/coordinator-20261202-pm/coordinator-clues.md`），三席回收后逐条独立复现核实（`probe_{A,B,C}.py`）。全量基线：`check_commit_health --base b2712d3 --full --ruff` 9 笔里 **8 绿 1 红**（`bdcb90c` 因模板单侧遗漏在 `test_repository_contract` 报红；`e19c0d1` 转绿至 `1357 passed + 12 skipped + 29 subtests`，叠加本地 queue 为 `1358 passed + 11 skipped + 29 subtests`，`ruff` 0 错）。

## 结论先行

1. **上午 max 评审拍板包 ①–⑦ 独立对靶复查全部通过**：渲染器 17 处全走 `table_row`、12-02 18:10 生产日报 9 表 160 行全对齐（「本周待披露」空态行实为 5 格，历史 `2026-12-01.md` L131 仍被检出）；校验器真机 `chmod 000` 与 6 发变异全通过；旭创 `06809` 全扩散面 17 文件 live 错码清零；Nomura 25 行机械重数 3/14/7/1 四处口径对齐；康方文本 3+7 处与 R4B-M9 不采纳理由全部核实属实；piotroski 围栏与 `e1360d9` 回填引用逐项一致。
2. **代码与量化数字面整体诚实扎实**：A 席 18 发独立变异 16 KILLED / 2 SURVIVED、`b09235b` 全仓换位面清点属实；B 席独立重跑两份实证脚本，**41/41 处定量声明全部逐位一致、零捏造**，7 维压测里 5 项核心方向存活（三重控制行业×市值×S/P 后 HL 仍 `+5.33%`、`t=+4.28`；费用与折旧窗口不敏感；NW(1) 后 t 仍 >2）；C 席迈威 30 项核心数字 28 项复算通过。
3. **Critical 1 条（B-C1）**：`EXP-20261202-01` 主打的「退市补价覆盖 99.998% 复验全通过」实为空转机制——`stock_basic` 中样本窗内 250 只 SH/SZ 退市股（总 344 只 `list_status=D`）在 `obs_signals.csv`（43,036 行）中恰好 **0 行 / 0 只**（因 `mootdx gpcw` 现存档不含退市公司，0/250 命中），1,111 条补价全是在市股（`L`）停牌补价，-50%/-100% 悲观臂为死代码，真实幸存者缺口 **2,923 股年（6.8%，2011 队列 17.4%）** 未披露。**并连带波及上游 `R20261201-01`（Piotroski F-Score A 股回测，`RULE-20261201-01`）**。
4. **Important 7 条**：`A-I1`（`check_commit_health.py` 默认档漏 `test_repository_contract.py`，模板单侧遗漏第 2 次复发仍未修根）；`B-I1`/`B-I2`（`screen.md` 综合分 Top20% 实测仅 `+2.45% / t=1.64`、条件表写交集均值仅 9.1 只、依据句却引用 50/50 哑铃双腿并集 ~139 只的 `+4.12% / t=3.90`；且隐去两单腿 VW 读数 ROE `+4.45% (t=1.35)` / Intang `+3.78% (t=1.23)` 及两腿年度超额强负相关 **`r=-0.782`** 哑铃对冲机理）；`B-I3`（申万分类为今日静态快照回溯全史，无 PIT 日期）；`B-I4`（FY2008–2014 研发覆盖 0.03–0.05%≈全零，早期队列实为纯 30% SG&A 未披露）；`C-I1`（迈威 1.6936 亿股解禁按公告 2026-067 占 A 股 **42.38%**、占总股本 **37.91%**，仓内五面含入库卡 `EXP-20261109-01` 错写为「42.38% 总股本」，报告 L45 自身四项之和即 37.91% 句内矛盾）；`C-I2`（`research-profile.md` 第 80 次中微 L157 / 第 83 次康方 L159 落在「校准日志」之后，两账本切片不可见，且 closeout 收尾第一查 `grep … \| tail -1` 现返回 **83** 非真最大 **84**，下次深度研究将误报跳号）。
5. **判定**：九笔已在主干；**建议在完成包 ①（B-C1）与包 ②（B-I1/I2）勘误前，暂不将 `screen.md` 第三预设用于真实选股、不在估值裁决中直接引用「退市补价 99.998%」或「+4.12%/t=3.90 最强落点」**；并在下次深度研究（第 85 次）前先完成包 ⑤（`C-I2` 观察行归位与断言修根）。

## 一、Findings 总表（1C / 7I / 20M）

| 编号 | 定级 | 落点 | 一句话 | 来源 |
|---|---|---|---|---|
| B-C1 | **Critical** | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:6/:68`、`CHANGELOG.md:6`、`workspace/review-queue.md:374`、`wiki/sources/2026-12-02-buffett-legacy-replicable-framework.md:99` | 「退市补价 99.998% 复验全通过」为空转机制：`obs_signals.csv` 中 344 只退市股（窗内 250 只）恰好 **0 行**（`mootdx gpcw` 不含退市公司），1,111 条全为在市股停牌补价，-50%/-100% 悲观臂为死代码，真实幸存者缺口 2,923 股年（6.8%，2011 队列 17.4%）未披露 | B 席；协调者 P1 复现 |
| A-I1 | **Important** | `system/scripts/check_commit_health.py:32-33`（及 `e19c0d1`） | `DEFAULT_TESTS` 漏掉 `tests/test_repository_contract.py`（仅 0.05s），导致单侧漏同步模板的 `bdcb90c` 在缺省档/`--ruff` 档均假绿；`e19c0d1` 自认第 2 次复发仍只打补丁未修根 | A 席；协调者复核 |
| B-I1 | **Important** | `system/skills/screen.md:115/:122-126`、`workspace/review-queue.md:374` | 规则—证据三向错位：依据句引 `+4.12% (t=3.90)` 系双腿各自前 20% 并集（~139 只）50/50 收益平均；条件表写双腿前 20% 交集（~9.1 只）；排序行写综合分排序（Top20% ~61.5 只实测 VW 仅 **`+2.45% / t=+1.64`**、EW `+0.10%`），照 skill 跑拿不到引用业绩 | B 席；协调者 P4 复现 |
| B-I2 | **Important** | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:79/:82`、`CHANGELOG.md:6`、`workspace/research-profile.md:18`、`system/templates/research-profile.md:18` | 隐去单腿 VW 读数与哑铃对冲机理致归因夸大：大盘行业中性下 ROE 单腿 VW `+4.45% (t=1.35)`、Intang 单腿 `+3.78% (t=1.23)`，**Dual − ROE 均值 = `-0.33% (t=-0.11)`**；t 跃升至 3.90 系两腿年度超额强负相关 **`r=-0.782`** 压缩波动（12%→4.09%）的真实风险调整收益，非均值超单腿（协调者勘正 B 席「伪影」措辞并打通 B-I1） | B 席发现；协调者 P3 勘正定性 |
| B-I3 | **Important** | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:69`、`CHANGELOG.md:6` | 申万一级行业中性采用拉取日静态快照回溯 2011–2025 全史（`sw_l1_full.csv` 仅 4 列、5,926 唯一票零 `in_date`/`out_date`），存在前视近似且未披露 | B 席；协调者 P2 复现 |
| B-I4 | **Important** | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:6/:64`、`CHANGELOG.md:6` | 因子定义样本内突变未披露：`gpcw` 研发费用覆盖 FY2008–2014 仅 0.03–0.05%（≈全零）、FY2017 起跳至 87.6%，2011–2014 队列实为纯 30% SG&A 版本（两子样本 11–18 `+7.86%` / 19–25 `+6.21%` 方向存活；双重计算不成立） | B 席 |
| C-I1 | **Important** | `wiki/explorations/EXP-20261109-01-valuation-space-timing-split.md:100/:134`、`workspace/research-profile.md:127`、迈威报告 `:45/:164/:168/:184`、实体页 `wiki/entities/688062.md:45/:54` | 迈威 1.6936 亿股解禁公告 2026-067 原文为「占 A 股 **42.38%**、占总股本 **37.91%**」，仓内五面错写为「42.38% 总股本」；报告 L45 自身四股东总股本占比相加（31.46+4.48+1.52+0.45）即 37.91% 句内矛盾（聚合文污染家族新案） | C 席一手源坐实；协调者补强内证 |
| C-I2 | **Important** | `workspace/research-profile.md:157/:159`、`system/scripts/workspace_status.py:131-132/:269-270`、`system/skills/research-closeout.md` 收尾两查① | 第 80 次（中微 L157）/ 第 83 次（康方 L159）观察行落在「校准日志」之后、脱离「本轮观察」段，两账本切片不可见；closeout 序号断言 `grep -o … \| tail -1` 现返回 **83** 非真最大 **84**，下次研究（第 85 次）将误报跳号 | C 席；协调者 P1 复现 |
| A-M1 | Minor | `tools/daily-watch/scripts/generate_daily_report.py:139-145` | `table_cell()` 对已转义 `\|` 二次转义为双反斜杠加竖线（偶数反斜杠+竖线），在 GFM 与 `check_table_shapes` 中反致劈格（3 格≠2 格）；尾反斜杠 `foo\` 因两侧有空格未劈格 | A 席；协调者 P1 复现 |
| A-M2 | Minor | `system/skills/research-closeout.md:7` | 「三面覆盖自证」字面命令未排除隐藏/缓存/备份目录，真实工作区面外实为 32 个 `.md`（`.superpowers` 23 / `.zcode` 5 / `*pytest_cache` 3 / `.hub-backups` 1），非宣称的 0（业务目录确为 0） | A 席；协调者 P6 复核 |
| A-M3 | Minor | `system/scripts/append_frontmatter.py:312-317` | `--list "" --map …` 因 truthy 判断绕过 parse 混用检查（带 `--item` 时拼出非法空键 `:`，靠 YAML 复验 `rc=1` 兜住）；跨模式冗余参数（`--list`+`--entry` / `--map`+`--item`）静默忽略；Python API 缺双字段互斥 | A 席；协调者 P4 深化 |
| A-M4 | Minor | `tests/test_daily_report_table_shape.py`、`tests/test_append_frontmatter.py` | 2 处测试零锁变异：`generate_daily_report.py:1295` 围栏闭合行尾文本检查（`M-A8`）与 `append_frontmatter.py:316` `--list` 缺 `--item` 检查（`M-C4`） | A 席 |
| A-M5 | Minor | `CHANGELOG.md:29`（及 `b09235b` 提交信息） | 声称全量 `1328 passed+11 skipped+29 subtests`（并行会话旧基线未重跑），但前笔 `e1360d9` 已 1353、`b09235b` 树上实测 1357 passed + 12 skipped（叠本地 queue 1358 + 11），测试数倒挂 | 协调者增补（P3） |
| A-M6 | Minor | `3f4a3d3` 提交信息 | 仅称 `_index.md 与 research-profile.md 同步 bump updated_at/last_reviewed_at.`，漏报 `workspace/research-profile.md` 实为新增整条迈威第 84 次观察行（历史笔不改史，记承诺账偏差） | 协调者增补（P5） |
| B-M1 | Minor | `system/skills/screen.md:13/:61`、`workspace/workspace-config.md:115`、`system/templates/workspace-config.md:115` | 第三预设落地后，4 处仍写「两个预设」/ `{价值股/AI产业链/自定义}` / `presets: 价值股 / AI产业链`（双 config 一致地过时，契约测试抓不到） | B 席 |
| B-M2 | Minor | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:6` + `wiki/explorations/_index.md` | `summary` 末句仍写「待确认嵌入日常研究检查表与 screen 大盘预设」，同笔 `bdcb90c` 已执行嵌入且 queue done（第五查残留） | B 席 |
| B-M3 | Minor | `wiki/sources/2026-12-02-buffett-legacy-replicable-framework.md:97-103`、`wiki/concepts/intangible-value-quality-factor.md:52` | 本地源页与概念卡停留在初测（41,924 股年 / +3.52% / iBM +0.46%），未同步复验与 iBM 纠偏；源页 `:99`「全市场非 ST、上市满 1 年」不实（上游 `st_flag` 为死代码，仅滤形成日前已上市） | B 席 |
| B-M4 | Minor | `CHANGELOG.md:6`、`system/skills/screen.md:124` | 硬编码引用 `/tmp/backtest_intangible_*.py` 与 `/tmp/sw_l1_full.csv` 易失路径，未在 `data/research/R20261202-01/` 留持久副本 | B 席 |
| B-M5 | Minor | `workspace/research-profile.md:10` | 头部 `last_updated: 2026-11-14` 未随 12-02 已确认偏好更新 | B 席 |
| B-M6 | Minor | `/tmp/backtest_intangible_{quality_ashare,neutral_delist}.py` | r1 `clip(-0.99, 5.0)` vs r2 `clip(-1.0, 5.0)` 边界不一致（影响 59 行/0.14%，可忽略，归档时统一） | B 席 |
| B-M7 | Minor | `/tmp/sw_l1_full.csv` | 混入 1 行国民经济行业名 `计算机、通信和其他电子设备制造业`（不在样本面板内，零影响，数据卫生注记） | B 席 |
| B-M8 | Minor | `wiki/explorations/EXP-20261202-01-intangible-value-quality-ashare.md:57/:60-64` | L57 第二节仍写「加做透明 `iBM` 还原并与 `ROE` 对照」，与 L83 第四节纠偏「禁用 `iBM`、用纯 `Intang/MV`」同文件直接矛盾；L60–64 第三节局限 1/2 未加 dated 括注衔接第四节与 C1/I3 现状 | 协调者增补 |
| C-M1 | Minor | 迈威报告 `:94`、`EXP-20261109-01:134`、`workspace/research-profile.md:127` | 净资产时钟「~1.5 年」缺推导：朴素 `7.16/9.5≈0.75 年`（2027 年中转负），~1.5 年仅在「至 2027 年报审计 *ST 落地≈2028-04」口径成立，建议拆双读数 | C 席 |
| C-M2 | Minor | `wiki/explorations/EXP-20261108-01-pe-pb-percentile-split-cycle-position.md:277` | 第十五次复审记录记 `concepts 26`，实际 YAML 为 27 项（25+2） | C 席；协调者 P3 复现 |
| C-M3 | Minor | 迈威报告 `:180/:182/:203`、`workspace/review-queue.md:369`、`workspace/research-profile.md:127` | 迈威批第五查残留共 5 处：报告 3 处「待用户拍板/候选」、queue Q-20261202-04「卡面改动在工作树未提交，等点名」（已于 `3f4a3d3` 提交推 origin）、profile L127「新源候选」（同笔已正式落第五源） | C 席 + 协调者 P5 扩全 |
| C-M4 | Minor | 迈威报告 `:135`、`workspace/research-profile.md:127` | 「池内创新药第四敞口候选（百济 WARM/513120/康方之后）」与 `config/daily-watchlist-watchlist.md` 偏差：池内创新药实为恒瑞 600276（L9）+ 百济（L10）+ 513120（L98），漏恒瑞且康方不在池 | C 席；协调者 P2 复现 |
| C-M5 | Minor | `EXP-20261108-01` vs 迈威报告 `:120` | PB-BPS 断裂例数跨文件差一（卡写「升向源第 3 例，旭创/立讯后」vs 报告「第 4 例，立讯/旭创/兆易后」），未写明 H 股募资族 vs 全谱系两种计数基准 | C 席 |
| C-M6 | Minor | `EXP-20261109-01` frontmatter `summary` + `wiki/explorations/_index.md` | 新增「双时钟」「解禁承诺价」钩子未回写 summary 与索引行摘要，与同笔 `EXP-20261108-01` 路由可见性不对称 | C 席；协调者 P4 复现 |

## 二、Critical 与 Important 明细

### B-C1（Critical）`EXP-20261202-01`「退市补价 99.998% 复验全通过」实为空转机制
- **现象与复现**：`stock_basic`（L/D/P）中 `list_status='D'` 已退市公司 344 只，SH/SZ 且退市日落在样本窗（2011-04-29~2026-04-30）内 250 只。协调者独立探针（`probe_B.py` P1）复现：`obs_signals.csv`（43,036 行）中全部 `list_status='D'` 公司出现 **0 行 / 0 只**。逐层追因：`mootdx gpcw{FY}1231.zip` 现存档不含已退市公司（250 只在各自最后合格年报中命中 0/250），财务表内连接将其全部过滤。因此 `backtest_intangible_neutral_delist.py` 的 1,111 条补价全为在市股（`L`）停牌补价，`delist_unpatched=0`，-50%/-100% 退市悲观臂从未执行（两段 14 格输出逐位相同）。缺失股年达 **2,923 个（6.8%）**，且呈强时间倾斜：2011 队列缺 17.4%、2015 队列缺 13.0%、2025 队列 0.5%。
- **为何 Critical**：99.998% 只是「非缺失行保留率」，不是「防幸存者偏差后的可投宇宙覆盖率」；若将全市场腿 `+7.09% (t=2.98)` 视为已过退市风险检验，属于根本性方法论误判（大盘 Top-300 腿受影响较小，因退市股形成日极少进前 300）。
- **修法**：dated 勘误将「退市补价」改述为「停牌补价（样本内退市股=0）」并量化 6.8% 幸存者缺口与悲观臂空转；全市场腿结论降级标注幸存者偏差未闭合；联网会话用含退市公司的 tushare 财务接口重跑全市场腿。

### A-I1（Important）`check_commit_health.py` 默认档漏 `test_repository_contract.py`（模板单侧遗漏第 2 次复发未修根）
- **现象**：`bdcb90c` 只改 `workspace/research-profile.md` 漏改 `system/templates/research-profile.md`，全量 `check_commit_health --full` 检出 `bdcb90c` 红笔（`test_repository_contract` 1 failed），但缺省档与 `--ruff` 档均报 9/9 绿（`DEFAULT_TESTS` 仅 3 文件，不含 `test_repository_contract.py`）。`e19c0d1` 提交信息自认「模板/实例契约同步单侧更新致红教训第二次本日复发」，按 AGENTS 硬规则第 2 次出现禁止再打补丁，却未修根（对照 11-28 I-12 为同类漏网将 `test_registration_contract.py` 并入 `DEFAULT_TESTS`）。
- **修法**：将 `tests/test_repository_contract.py`（耗时 0.05s）加入 `DEFAULT_TESTS` 并补测试锁与 docstring 说明。

### B-I1 & B-I2（Important）`screen.md` 第三预设三向错位 + 大盘哑铃对冲机理隐蔽
- **现象与机理打通**：大盘 Top-300 行业中性下，协调者独立复算（`probe_B.py` P3/P4 + 年度相关性探针）：
  - `IndNeu_ROE_Top20_VW − VW_Mkt`：`+4.45%`（胜率 67%，`t=+1.35`，std `12.74%`，avg 74.7 只）
  - `IndNeu_Intang_Top20_VW − VW_Mkt`：`+3.78%`（胜率 67%，`t=+1.23`，std `11.91%`，avg 74.7 只）
  - **`Corr(int_ex, roe_ex) = -0.782`**（风格轮动强负相关镜像对冲：2014 Intang +37.6% vs ROE -23.5%；2020 ROE +21.6% vs Intang -9.6%；2022 Intang +22.1% vs ROE -8.4%）
  - **50/50 哑铃双腿并集（回测口径，avg 138.8 只）**：`+4.12%`（胜率 80%，`t=+3.90` / NW1 `2.88`，std 压降至 **`4.09%`**；但 `Dual − ROE = -0.33%`，`t=-0.11`）
  - **`screen.md:126` 综合分排序 Top20%（avg 61.5 只）**：VW 仅 **`+2.45%`（胜率 73%，`t=+1.64`）**，EW `+0.10%`（`t=+0.08`）
  - **`screen.md:122-123` 条件表字面交集（avg 9.1 只）**：VW `+9.90%`（`t=+2.74`），但样本过小非预设本意
- **协调者勘正 B 席定性**：t 从 1.35 跃升至 3.90 **不是数学伪影**，而是两条强负相关（`-0.782`）正均值腿 50/50 哑铃对冲带来的真实追踪误差压缩（IR 从 ~0.35 升至 ~1.01）。正因如此，改为综合分排序会挑出两端都不极端的折中股、摧毁哑铃对冲，导致超额与 t 值腰斩。隐去单腿读数与哑铃结构、又把综合分挂靠到哑铃业绩上，构成双条 Important。
- **修法**：`screen.md` 预设规则与依据二选一对齐（**推荐改规则为 50/50 哑铃双腿池**，注明综合分仅 `+2.45%/t=1.64`）；EXP 卡/研究偏好/模板/CHANGELOG 补写两单腿 VW 读数、`r=-0.782` 哑铃对冲机理及均值对 ROE 单腿 `-0.33%` 事实。

### B-I3 & B-I4（Important）行业静态快照前视 + 早期研发覆盖近零断点未披露
- **现象**：`sw_l1_full.csv` 仅 `ts_code/industry/l1_name/sw_l1` 四列（5,926 唯一票 0 重复），用 2026-12 分类静态回溯 2011–2025；`gpcw` 研发费用覆盖 FY2008–2014 仅 0.03–0.05%（≈全零）、FY2015 1.1%、FY2016 12.0%、FY2017 起跳至 87.6%，故 2011–2014 队列实为纯 30% SG&A 版本（子样本 11–18 `+7.86%/t=2.15`、19–25 `+6.21%/t=1.94` 均存活，且双重计算检验 NoDC `+7.14%` vs `+7.09%` 证实无重复计算问题）。
- **修法**：EXP 卡与 CHANGELOG 显式披露两项口径边界；带日期 PIT `index_member_all` 对照挂联网待办。

### C-I1（Important）迈威解禁 42.38%（A 股）vs 37.91%（总股本）双口径写反
- **现象**：公司公告 2026-067（cninfo 一手原文）写明 1.6936 亿股「占公司 A 股股份数量的 42.38%，占公司股份总数的比例为 37.91%」。仓内五面（含已入库 `EXP-20261109-01:100`「42.38% 总股本」与复审记录 L134、`workspace/research-profile.md:127`、迈威报告 L45/164/168/184、实体页 `688062.md:45/:54`）均错写为总股本占比；且迈威报告 L45 自己所列四股东总股本占比 `31.46%+4.48%+1.52%+0.45%` 加总恰为 `37.91%`，同句写「合计控制 42.38%」自相矛盾。系每经/同花顺快讯标题错抄引发的聚合文污染新案。
- **修法**：五面 dated 勘误统一双口径（A 股 42.38% / 总股本 37.91%），并记 friction-log（A+H 公司解禁必回 cninfo/hkexnews 原文双口径段）。

### C-I2（Important）`research-profile.md` 观察行 80/83 落错段致收尾序号断言返回 83 非 84
- **现象**：`workspace/research-profile.md` L157（中微第 80 次）与 L159（康方第 83 次）位于「校准日志」与尾注释之后（不在 L20–128「本轮观察」段内）。`workspace_status.py` 两账本均按段切片，两行完全不可见（今日 ok=True 全靠两报告头注格式不匹配正则的巧合）；更紧迫的是 `research-closeout.md` 收尾第一查 `grep -o '四模块第 [0-9]* 次' workspace/research-profile.md \| tail -1` 现返回 **83** 而非真最大 **84**（协调者 P1 复现），下一次深度研究（真序号 85）将直接触发跳号误报。
- **修法**：将 L157/L159 迁回「本轮观察」段按序归位 + closeout 第一查改数值排序取最大 + `workspace_status.py` 增「段外观察行」检测防复发。

## 三、协调者勘正、增补与范围外连带发现

1. **协调者勘正 B-I2 金融定性**：B 席称大盘 Dual `t=3.90` 为「平滑伪影」；协调者测得两腿年度超额相关性 `r=-0.782`、波动由 12% 压降至 4.09%，属真实的哑铃多样化风险调整收益（并非伪影），且一举解释了 B-I1 综合分失效的机理。I2 维持 Important，病灶定性勘正为「隐去单腿读数与哑铃对冲机理」。
2. **协调者增补 4 处**：`A-M5`（`b09235b` 旧基线测试数 1328 vs 实测 1357 倒挂）、`A-M6`（`3f4a3d3` 提交信息漏报迈威观察行）、`B-M8`（`EXP-20261202-01` L57 第二节 iBM 与 L83 纠偏同文件矛盾 + L60–64 缺括注），以及扩充 `C-M3` 第五查残留补入 `review-queue.md:369`（Q-04「未提交」）与 `research-profile.md:127`（迈威「新源候选」）、深化 `A-M3`（`--list "" --item BOOM --map …` 拼非法空键机理）与 `C-I1`（L45 句内算术自证矛盾）。
3. **范围外高价值连带发现①（上游 `R20261201-01` Piotroski F-Score）**：昨日 `R20261201-01`（`RULE-20261201-01`）共用同一份 `obs_signals.csv` 与 `mootdx gpcw` 缓存，其 `prereg.md:24` 宣称的「含已退市 344 只（幸存者偏差防线）」同样因 `gpcw` 零退市公司而实为空转（0/344 入样），且 `02_backtest.py:113` `st_flag` 为死代码。F-Score 的 G2 左尾排除器判据（高 BM 池避开退市垃圾股）恰好最依赖退市样本——建议在联网用含退市公司财务源重跑 `EXP-20261202-01` 时顺带复核 `R20261201-01` 的 G2 判据。
4. **范围外工具卫生②（BSD `grep -r` 静默漏扫坑）**：C 席实测本机 BSD `grep -r` 从仓根递归静默漏扫 `output/` 大部分命中（exit 0 无 stderr），全库普查应一律改用 `find -print0 \| xargs grep` 或 `git grep`（建议入 `friction-log.md`）。

## 四、上午修复波 r2 对靶复查与九笔承诺账

| 块 / 提交 | 核查结果 |
|---|---|
| 包① `a691974`（渲染器扩全表） | ✅ 对靶通过：17 处全走 `table_row`、无第 18 处遗漏；12-02 18:10 生产日报 9 表 160 行全对齐（空态行 5 格）、12-01 对照组仍检出；8 发变异 7 红 1 零锁（`A-M4`）；边缘 `\|` 二次转义见 `A-M1` |
| 包②⑤ `2a4f809`（校验器+closeout） | ✅ 对靶通过：真机 `chmod 000` 与符号链接环实测通过、6 发变异 6/6 红；三面自证点目录见 `A-M2` |
| 包③④ `5f0a83e`（旭创+Nomura） | ✅ 对靶通过：全扩散面 17 文件 live 错码 0；Nomura 25 行机械重数 3/14/7/1 四处对齐 |
| 包⑥ `6b60222`（康方勘注） | ✅ 文本面全通过（入库 3 处+本地 6+1 处+R4B-M9 不采纳回源属实）；账本面发现 `C-I2` |
| 包⑦ `e1360d9`（评审报告入库） | ✅ 对靶通过：piotroski 围栏修复且全库误开围栏 0；报告回填引用逐项一致 |
| `b09235b`（`append_frontmatter`） | ✅ 核心守卫与全仓换位面清点属实；3/4 变异红（零锁 `A-M4`）；边缘空串/跨模式见 `A-M3`；旧基线测试数 1328 见 `A-M5` |
| `3f4a3d3`（迈威+两卡注记） | ⚠️ 机械面全绿、28/30 数字通过；`C-I1` 解禁 42.38%/37.91% 双口径写反、`A-M6` 提交信息漏报观察行、6 条 Minor |
| `bdcb90c` + `e19c0d1`（无形价值双因子） | ⚠️ 41/41 数字逐位可复现、`e19c0d1` 补绿至 1357 passed；但 `bdcb90c` 契约红笔暴露 `A-I1`，且存在 `B-C1`、`B-I1~I4`、`B-M1~M8` |

## 五、拍板包（①–⑧ 全修落地，2026-12-02 晚）

| 包 | 内容 | 对应 |
|---|---|---|
| ① | **Critical**：`EXP-20261202-01` / `CHANGELOG` / `queue Q-07` / 源页四件套 dated 勘误（「退市补价」→「停牌补价，样本内退市股=0」+ 量化 6.8% 幸存者缺口 + 悲观臂空转）+ 挂联网重跑待办（含顺带复核 `R20261201-01` F-Score G2 左尾与申万带日期 PIT） | B-C1、B-I3、范围外① |
| ② | **Important**：`screen.md` 第三预设规则—证据对齐（**推荐 a**：改为与实证一致的 50/50 哑铃双腿法并注明综合分仅 `+2.45%/t=1.64`；备选 b：保留综合分但把依据改为 `+2.45%/t=1.64`）+ EXP 卡/研究偏好/模板/CHANGELOG 补单腿 VW 读数、`r=-0.782` 哑铃机理、静态行业与 FY08–14 研发近零披露 | B-I1、B-I2、B-I3、B-I4 |
| ③ | **Important**：`check_commit_health.py` 修根——`tests/test_repository_contract.py` 并入 `DEFAULT_TESTS` + 回归锁 + docstring 同步 | A-I1 |
| ④ | **Important**：迈威解禁 42.38%（A 股）/ 37.91%（总股本）五面 dated 勘误（入库卡 `EXP-20261109-01`、profile、报告、实体页 `688062`）+ friction-log 聚合文新案 | C-I1 |
| ⑤ | **Important**：`research-profile.md` 第 80/83 次观察行迁回「本轮观察」段归位 + closeout 第一查改数值排序取最大 + `workspace_status.py` 增段外观察行告警防复发 | C-I2 |
| ⑥ | **代码 Minor**：`table_cell()` 正则防 `\|` 二次转义 + closeout 三面自证排除点/备份目录 + `append_frontmatter.py` 堵空串混用/跨模式参数/API 互斥 + 2 处零锁变异补单测 | A-M1~M4 |
| ⑦ | **双因子文档与卫生 Minor**：`screen.md` L13/L61 与双 `workspace-config` L115 补第三预设、EXP 卡 L6/L57/L60–64 清残留与自相矛盾、本地源页/概念卡同步复验与 universe 勘误、两脚本与行业表归档 `data/research/R20261202-01/` 统一 clip 并更新 CHANGELOG 路径+L29 测试数勘注、`research-profile` `last_updated` 更新 | B-M1~M8、A-M5 |
| ⑧ | **迈威与两卡文档 Minor**：净资产时钟双读数推导、`EXP-20261108-01` concepts 26→27 与 PB 断裂双口径、第五查残留 5 处清零、创新药敞口补恒瑞与康方口径、`EXP-20261109-01` summary 扩钩子 + `rebuild-index` + BSD grep 坑记 friction-log | C-M1~M6、范围外② |

### 处置明细（2026-12-02 晚，用户拍板「全修」）

| 包 | 落点 | 状态 |
|---|---|---|
| ① | `EXP-20261202-01` summary/第三节/第四节/第五节 dated 勘误（停牌补价、样本内退市公司=0、缺口 2,923 股年 6.8%、悲观臂空转）；CHANGELOG L6 括注 (a)(b)(c)；queue Q-07 勘注；source 卡第 4 条；范围外三面（`prereg.md:24` / F-Score 报告 L31 / RULE 卡 L84）最小勘注；联网重跑挂 Q-20261202-09 | ✅ |
| ② | `screen.md` 第三预设规则改「两腿各自行业内前 20% 取并集、50/50 哑铃」+ 综合分 `+2.45%/t=+1.64` 读数与禁挂靠纪律；EXP 卡第四节表新增单腿 VW/`r=-0.782`/Dual−ROE/综合分 4 行、第三节新增第 5 条归因边界；双 `research-profile` L18 ④ 口径边界 | ✅ |
| ③ | `check_commit_health.py` `DEFAULT_TESTS` +`test_repository_contract.py`、docstring、两测试锁 | ✅ 真机红绿对照通过 |
| ④ | 迈威双口径五面（`EXP-20261109-01` L100/L134、profile 迈威行、报告 L45/L164/L168/L184、实体页 L45/L54、queue Q-04）；friction-log「聚合文污染第 7 案·分母错位首案」 | ✅ |
| ⑤ | profile 第 80/83 次行迁回段内（逐字搬运）；`workspace_status.py` 段外观察行检测+4 测试；closeout 序号断言改数值最大 | ✅ |
| ⑥ | `table_cell` 奇偶判定幂等；`append_frontmatter` 空串/配对/跨模式/API 互斥；closeout 三面自证补 `quotePath=false`+`data/`+点目录；两处零锁补测 | ✅ 变异 9/9 |
| ⑦ | `screen.md` L13/L61 与双 `workspace-config` presets 补第三预设；EXP L6 尾句/L57 iBM 矛盾/L60–64 括注；source/concept 卡同步复验与 universe 勘误（「非 ST、上市满 1 年」不实）；两脚本+行业表归档 `data/research/R20261202-01/`（r1 clip 统一 -1.0、路径改归档位、混入行 README 注记）；双 profile `last_updated` 2026-12-02；CHANGELOG L29 测试数勘注 | ✅ |
| ⑧ | 净资产时钟双读数（0.75 年 vs ~1.5 年口径）三面同步；`EXP-20261108-01` concepts 27 勘注+PB 断裂双口径；第五查残留 5 处清零（报告 3 + queue Q-04 尾 + profile「新源候选」）；创新药敞口补恒瑞/康方不在池；`EXP-20261109-01` summary 扩钩子+`rebuild-index`（索引仅两行变动、卡集零漂移）；friction-log BSD grep 条 | ✅ |

- **验证中额外抓出并修掉的两处**（评审未列）：①`append_frontmatter` API 测试原只断言「抛 SystemExit」，空串判定退回 truthy 时非法空键会一路写进 frontmatter、由 YAML 复验兜底拦下——行为上「未落盘」成立但测不到前置门，已把断言强化为锁前置门错误信息（评审 A-M3 原话「靠 YAML 复验 rc=1 兜住」的精确形态）；②`SelectorPairingGuardTests` 补「空串选择器与另一字段并传须先报互斥」独立用例。
- **验证中自我纠正的因果**：BSD grep 条首稿把漏扫归因「深目录/大量文件」系未验证推断，主工作区复现实测**触发条件=从仓根 `.` 整体递归**（仓根 11 行 vs `find` 25 行；分目录扫 docs/output/wiki/workspace 各自与 `find` 行数全等），friction-log 按实测重写；closeout 第五查面②命令同笔改 `find -print0 | xargs -0 grep` 并加阳性对照规则。
- **拆笔教训（本波自查）**：C-I2 修根跨「代码（workspace_status）—测试（真实仓用例断言 outside_rows==[]）—数据（profile 行归位）」三层，分笔时按「代码 vs 文档」的文件类型切，把 profile 归到了文档笔，代码笔树上测试必红。判别法补一条：**真实仓冒烟类测试依赖的数据修复，与断言它的测试同笔**。
- **遗留（非本波）**：`A-M6`（`3f4a3d3` 提交信息漏报迈威观察行）=历史笔不改史，仅记承诺账偏差；profile L87（伊利）/L127（汇丰）两处「新源候选」属各自研究的真候选、不在本评审范围未动。

## 六、证据索引

三席沙箱：`/tmp/review-20261202-pm-A/`（`report.md` + `out/` 10 份）、`/tmp/review-20261202-pm-B/`（`report.md` + `out/` 26 份复现与 7 维压测工件）、`/tmp/review-20261202-pm-C/`（`report.md` + `out/` 7 份含 `web_checks.md`）；协调者 `/tmp/coordinator-20261202-pm/`（`coordinator-clues.md`、`coordinator-verification-{A,B,C}.md`、`probe_{A,B,C}.py` → `out/probe_{A,B,C}.txt`）。
