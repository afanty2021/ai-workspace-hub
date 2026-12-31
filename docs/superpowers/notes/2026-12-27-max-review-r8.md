# max 评审 r8：近期变更（r7 复查修复波 + r6 修复波链，`9836d7b..4d638f6` 12 笔）

> 三席串行 A→B→C + 协调者逐条回源与独立线索交叉。定稿 **0 Critical / 4 Important / 13 Minor**；三席均判 **With fixes**。报告本体落盘不提交，入库 / 修复波拆笔等用户点名。** Head=`4d638f6`=origin/main（已全部推送）。

## 一、范围判定

- **第一层（主对象）= r7 复查修复波两笔**：`a89a031`（M1 幻影行×覆盖闸修根〔闸门侧全窗源接受，有意偏离报告草图〕+M7 去重+测试 61→65）+ `4d638f6`（I-1 勘注+M8 四处同源+浅返回措辞四处同步+prompt 补口+复查报告入库）。落树后未经独立席位评审 → 本场主对象。
- **第二层 = r6 修复波链 8 笔**（`f31415f`/`65dddea`/`daa54f6`/`914da73`/`425e682`/`eb6265d`/`ed820c2`/`bd62315`）：仓内无 r6 修复波的独立复查报告，r7 与 r7 复查两场均只核了「与修复两笔无交叠混入」→ 按惯例纳入本场实质评审。
- **评审窗内并行改动（不在本场范围）**：另一会话在主检出改 `wiki/explorations/EXP-20261111-03` 与 `_index.md`（UBS 行增补）+ inbox FRN GSIB 材料 5 件未跟踪；三席沙箱叠加面带入了这两个文件的中间态（各席报告已注记、按沙箱既有脏态对拍基线指纹处理）；协调者与三席对主检出全程只读。

## 二、方法

- 搭台：`review-infra selfcheck` PASS；三沙箱 `/tmp/maxreview-20261227-{A,B,C}`（HEAD=`4d638f6`，29 必检文件全在位，密钥零叠加）。席位每条 Python 经 `guarded.sh` + conda Quant-3.11 绝对路径；串行不并发；席位间不共享线索。
- 席 A=代码正确性（M1 逐状态推演 + `daa54f6` 包装器替身 harness E1~E18 + 变异 15 发 + 基线）；席 B=测试质量与变异（逐提交 `check_commit_health --base 9836d7b --full --ruff` 12 笔 + 变异 73 发〔DONE 68 / SPEC_ERROR 5 重跑〕+ 行为探针 + freeze/远期时钟扫描 + 覆盖缺口清单）；席 C=契约 / 登记面 / 提交信息↔树改动级对照 / 生产运行面（生产事实件由协调者只读复制至其沙箱 `out/prod-facts/`：无头会话日志、三包装器月度日志、launchctl print 快照、装态 plist×4、FRED 直读 CSV）。
- 协调者独立线索（K1~K7，私有 `/tmp/.mr-private-20261227/`）：12-26 首个无人值守轮账本↔无头日志↔series 尾行三方核、FRED DGS10 与新浪 HG/XAU 深度直读、f 项 48h×Mon-Fri 盲窗推演、四处同源拆笔 `git archive` 五树实跑、zsh 第 3 形态 52 字母全量实测。
- 运行事件：席 B 于 15:36 撞账号额度中断，现场（基线/12 笔健康检查/~60 发变异 jsonl/pristine 快照）完整落盘，续跑后收席——中断未损失任何结论；席 A 全程 37 分钟、席 C 36 分钟交稿。

## 三、结论

**定稿 0C / 4I / 13M，三席均 With fixes。**

- **修复波内容面质量高、无修坏**：M1 闸门侧修根经席 A 9 状态+16 夜×4 配置推演与席 B 八发变异复验成立（修后东财 1 次/16 夜 vs 修前 15 次；`incremental_beg` 三 rev 哈希一致；Q-20261123-08 两发自愈用例原样全绿）；`daa54f6` 包装器修根替身 harness E1~E18 全过；提交声明八发变异被席 B 100% 复现、红名单逐字对上；测试计数链闭合（+5/+1/+7/+4）；12 笔提交信息↔树改动级对照 12/12 PASS（席 C）。
- **四条 Important 全部落在检出网与登记面**，不在修复波代码语义：①盘前 f 项 48h 窗×Mon-Fri 排程=每周五晚结构性盲窗（首案已在案）；②app 库不可读时 launchd 失败段被整体吞（两席独立撞线）；③12-26 首个无人值守轮结果五面零回填+三处预言落空未勘注+queue 一处事实错误在案；④检出网默认路径常量零锁。
- **逐提交健康检查抓出 2 笔历史中态红**（`f31415f`/`65dddea`：入口 AGENTS/CLAUDE 与模板四处同源被拆笔）——已自报自修（5 分钟后 `daa54f6` 补齐，CHANGELOG/提交信息/queue 三处如实），HEAD 绿；登记缺口=friction-log 无同族复发条（M-11）。契约网在此波真实发挥了作用。
- **生产面**（范围外，X 系列）：12-26 轮 `ok 6 / fail 8` 三方逐票吻合，三票失败定因均在源侧不在闸门；M1「全窗源接受」路径**生产零触发**（最早 12-30 夜）；qlib「上游无新包」口径已被 12-26 探测到新包证伪（卡在下载）。

## 四、席 A：代码正确性（0C/1I/7M，With fixes）

沙箱 HEAD=`4d638f6`；全量 **1801 passed + 12 skipped**（与声明 1802+11 总数同 1813，互换 1=预期沙箱口径差）、ruff 净、nonet 零拦截（带阳性对照证明护栏在载）；15 发变异逐字节还原；报告 `/tmp/maxreview-20261227-A/out/report.md`。

| 席 A 发现 | 协调者回源 |
|---|---|
| **N-I1** `automation_runs_health.py:122-125,159,175-183`——库缺失/损坏时 scan 异常短路，launchd 失败段永不执行：沙箱副本 4 条真实失败记录零点名、exit 0（探针实证） | **属实**（读码+席 B 独立撞线）→ 定稿 I-2 |
| N-M1 `run_zcode_prompt.sh:97` TERM trap `kill` 后未 `wait` 即删锁——E7 实证并发窗≈子进程 TERM 退出延迟（修前 25-40 分钟→修后亚秒级，非零） | 属实 → M-1 |
| N-M2 health launchd 段异常面：JSON 非对象→AttributeError、chmod 000→PermissionError 均炸非零，违「恒 exit 0」 | 属实（与席 B M-6 独立撞线）→ M-2 |
| N-M3 新浪 HG「全量深度」未实证，`--force` 深窗若深度不足静默接受不降级 | **收窄**：协调者直测新浪 API——HG **2589 行/2016-12-27 起**、XAU 5184 行/2006 起，800 天窗远不触及上限；残留=「实证」声称无记录+文案误导 → M-6 |
| N-M4 接受日志「疑似假日/非交易日」在「源历史起点晚于窗起」形态误导 | 属实 → 并入 M-6 |
| N-M5 TIP 测试不锁 `__cause__` 与 try 边界（去 `from exc`、扩边界两变异 0 红；代码本身正确） | 属实（席 B T2/T3 独立撞线）→ M-4 |
| N-M6 腾讯族幻影 bare 行同病理潜伏（^GSPC 实证形态）；放宽会重开 I3 静默截断，不建议改码 | 属实 → M-7（观察） |
| N-M7 处置回执对草图推演①只在主句解读下成立；两种解读下②均成立，偏离判定不变且比回执更强（幻影为尾行时 beg=尾行，beg 侧任何规则都解不了） | 属实 → M-8 |

**M1 逐状态推演**（要点）：9 状态+16 夜×4 配置（A 闸门侧/Z 修前/B 草图主句/C 草图括号）——修后 16 夜东财 **1 次**（T+1 空返回夜）vs 其余三配置各 **15 次**；(c) 幻影为尾行+FRED 空+东财空=`empty` 态、账本对该票无声明无 missing（既有语义）、退出码 0；(h) nasdaq `limit` 两种语义下 800 天窗都不截断（截断需 >9999 交易日≈40 年）；接受/降级日志可区分且有锁。**修复对账**：I-1 docs 面（归席 C）、M1/M3/M4/M5/M6/M7/M9 修对修全、docs 四处与代码逐票逐源一致。

## 五、席 B：测试质量与变异（C-1〔口径〕/2I/10M，With fixes）

全量 1801+12、ruff 净；三文件收集 103；73 发变异（红 46/0 红 22）每发 pristine sha256 还原校验；报告 `/tmp/maxreview-20261227-B/out/report.md`（变异全表 `out/mut_table.md`）。

- **B2 逐提交（12 笔 `--full --ruff`）**：**红 2 笔 `f31415f`/`65dddea`**（同一失败=`test_entrypoint_templates_match_public_entrypoints`；blob 级核对=f31415f 只改入口、`daa54f6` +4.5 分钟补模板）；其余 10 笔绿，各笔 passed 增量与声明新增测试数严丝合缝。该红 CHANGELOG 已明文自报（「红笔后续提交修纪律」）→ 席 B 按任务书口径计 Critical 并附缓解事实；**定稿按登记面口径计 M-11**（见下）。与协调者 K6（`git archive` 五树实跑）完全互证。
- **声明八发 100% 复现**、红名单逐字一致（唯 A8 连 `test_us_liquidity.py` 同跑实为 2 红 → M-12 文件集口径注记）；A4b `list(set)` 六连发稳定杀（无哈希序 flake）。
- **0 红锁缺口**：删 `nasdaq` 全窗成员 0 红（M-5）；`DEFAULT_LAUNCHD_FAILURES` 三种写错 0 红（I-4）；main 三旗透传 0 红+窗边界粗锁（±1h/±1min/写死 24 均 0 红）+缺字段/空行/log 字段 0 红（M-3）；TIP `from exc`/边界 0 红（M-4）；加 `eastmoney` 0 红=路径不可达非缺口（观察）。
- **「库缺失×jsonl 有行」组合零测试覆盖**且行为上被整体吞（探针实证）→ I-2（与席 A 撞线）。
- **B4**：无 mock 的 mock、无空转断言；freeze +0/30/90/180/365 全绿；**M-9**：a89a031 把远期时钟假红提前一天——2029-01-13（+748d）HEAD 红 `test_sina_source_fills_gap` / b850420 同日绿（双树冻结对拍实证），01-14 双红两树同=既有接受类。最强一发 `test_tnx_fred_failure` 五断言单杀四变异。
- **B5 覆盖缺口**（阳性对照齐）：shell×4 / plist×4 / 两份 prompt（真相源）/ `install_launchd.sh` 测试引用全 0 行（仓内 shell 可测先例=`test_review_infra.py`）；plist 硬编码 `/Users/berton/...` 绝对路径 → M-13。
- **行为探针**：`--tickers` 空格/大写/尾逗号/未知票全 fail-loud exit 2，唯空串静默=全量 14 票（M-10）。

## 六、席 C：契约 / 登记面 / 生产运行面（0C/2I/5M，With fixes）

报告 `/tmp/maxreview-20261227-C/out/report.md`。

- **C1 12 笔提交信息↔树改动级对照 12/12 PASS**：无声明超前树/落后树，6 处跨笔引用落点词全部合规。观察不计案：`daa54f6` 条目⑦「笔1 条目声明据此扩及模板面」措辞歧义（`f31415f` 条目实际未回填模板字样）。
- **C2 红笔登记面**：红=`f31415f`+`65dddea`（如上）；提交信息 ✓ / CHANGELOG ✓ / queue ✓ 三处如实，**friction-log ✗ 零登记**（模板↔入口单侧更新同族，11-08 条为同类第 3 案）；r6 报告 §十四零提及属时序不可提及不计缺口 → M-11。
- **C3**：`check_queue_tables` OK（2 表/38 行/344 记录行）；相关 queue 行 7 列完整。
- **C4 四处同源**：`914da73`/`bd62315`/`4d638f6` 三笔四处逐字节 SAME。zsh 清单独立实验：所列 9 字母+A/P/Q+s 全部复现变形/bad substitution，机制=修饰符连缀扫描；清单准确非穷尽（f/g/w 组合形态理论性）→ 并入 M-12。
- **C5 生产面**：12-26 轮简报↔账本↔14 票 series 尾行三方逐票吻合；TIP 翻译层生产首验通过（12-26 日志已是新文案）；装态 plist×4 逐字节 IDENTICAL；launchctl 快照与叙事一致；`launchd-failures.jsonl` 4 行与包装器日志对账无漏记多记；无头会话「零 git 提交」自述与树一致。
- **C6**：`4d638f6` 入库报告处置回执↔树一致（M1 偏离留痕/M8 四处/I-1 两处/M9 子项全落）；报告正文 Minor 9 保留「0008**12**」typo 未勘注（应为 000832）→ M-12。

## 七、定稿清单（三席+协调者合并去重）

### Critical

无。

### Important（4 条）

**I-1 盘前 f 项跨周末永久盲窗：48h 默认窗 × Mon-Fri 排程**（协调者 K-I1 = 席 C I-C2，两方独立撞线）
- `tools/cron/prompts/premarket-0835.txt:9` f 项调用不带 `--hours`（默认 48h，`automation_runs_health.py:170`）；盘前档 Mon-Fri 08:35 → 周一 08:35 窗起=周六 08:35：**周五 18:10/18:25/21:00/23:00 四档的失败永不进入任何工作日扫描窗**。首案即在案：`launchd-failures.jsonl` 12-25（周五）18:26:01 与 21:01:44 两行永不被自动点名。friction-log `:1552`「供次晨 f 项点名」（次晨=周六无盘前档）、`:1579`「次晨盘前 f 项将点名」、盘前 prompt f 项背景句「首案=12-25 18:25 us-liquidity rc=1」三处预言均不可兑现。12-28（周一）08:35 首跑只点得名 12-26 两行 qlib——I-1 将在生产演示。
- 附（同窗语义）：48h 窗按 `created_at` 过滤同样命中 app 库侧「卡死 running」行（r5 D8 起潜伏形态）。
- 修法：f 项加 `--hours 96`（72h 恰闭合、96h 留假日余量）+ skill `daily-watch.md:96` 同步 + 窗语义加锁（席 B H3a-e/H19 证明现窗值零锁）+ cron 行为变更双登记。

**I-2 app 库不可读 → launchd 失败段被整体吞**（席 A N-I1 = 席 B I-1，两席独立撞线；协调者读码确认）
- `automation_runs_health.py:122-123` 先两读库（缺/损即抛）→ `:159` launchd 段在其后 → `:175-183` main 捕获后只打一行 return 0。「库缺失/损坏 × jsonl 有行」组合下检出网对 launchd 侧整段静默失明、exit 0（沙箱 4 条真实记录探针实证），且该组合零测试覆盖（席 B 9 发穷举）。DB 缺席（新机器/未接线）是受支持形态，恰复活 r6 I-5 要堵的「检出网静默死亡」。
- 修法：DB 读局部 try、launchd 段无条件执行、汇总行注明「库不可用」；+2 发测试。

**I-3 12-26 首个无人值守轮五面零回填 + 三处预言落空未勘注 + queue 一处事实错误**（席 C I-C1 = 协调者 K-M2/K-M4）
- 修复波落地后首轮生产（`RUN-20261226-1812-batch-crossasset`，`git_head=4d638f6` 实证）结果 `ok 6 / fail 8`、^TNX 未愈合、XAU fail——queue/friction/active-context/CHANGELOG/r7 复查报告处置回执五面**零回填**（各面阳性对照过）。
- 落空未勘注三处：friction `:1544`「明日 18:10 生产轮自愈」（^TNX 未兑现，只兑现 ^IXIC）；r7 复查处置回执「12-28 轮可验 ^TNX FRED 愈合」（12-27 直读 FRED DGS10 止于 12-22，假日周滞后，12-28 轮大概率仍空——待验证）；active-context `:26` 附近「零东财调用」预言（当夜东财链尾被 5 票打满=部分落空）。
- queue `:445`（Q-20261225-02）「上游确定性无新包」已被 12-26 21:00 探测到 `qlib_bin_2026-12-25.tar.gz` 证伪（qlib 日志 :313/:402——包已发布、卡在 release-assets 下载）。
- 附：^TNX 12-25 bare 幻影行与 XAU 12-25 假日重复行（OHLC=12-24 四舍五入复制）永久残留、清理零登记（代码注释自认不可愈合，清理须 amend 两步）。
- 修法：一条 docs 勘注波闭全部（回填+勘注+queue 勘正）；幻影行清理与否单列拍板。

**I-4 `DEFAULT_LAUNCHD_FAILURES` 常量零锁**（席 B I-2）
- `automation_runs_health.py:42`：路径三种写错（.jsonl→.json / parents[2]→[1] / .state→.stats）全 0 红——9 发测试全走注入路径。写错=生产 f 项静默「尚无失败记录」。与 I-2 同属检出网静默死亡族。
- 修法：一发契约测试断言 `DEFAULT == REPO_ROOT/data/.state/launchd-failures.jsonl`。

### Minor（13 条）

| # | 内容 | 来源 |
|---|---|---|
| M-1 | TERM trap `kill` 后未 `wait` 即删锁，并发重入窗≈子进程 TERM 退出延迟（修前 25-40 分钟→亚秒级，非零；r6 I-1 修法原文本身无 wait=设计残余） | A N-M1（E7 实证） |
| M-2 | health launchd 段异常面：JSON 非对象→AttributeError、read_text PermissionError 均带栈炸非零，违「恒 exit 0」 | A N-M2 = B M-6 撞线 |
| M-3 | health 测试锁薄面打包：main 三旗透传零锁（封闭性依赖旗子正确）、窗边界粗锁（±1h/±1min/写死 24 均 0 红，唯 72h 红）、缺字段/空行/log= 字段 0 红、ts 格式契约只有读侧锁 | B M-3/M-4/M-5/M-9 |
| M-4 | TIP 测试不锁 `__cause__` 与 try 边界（本仓守卫被二次包裹会静默错记到 yfinance 头上；代码本身正确） | A N-M5 = B M-2 撞线 |
| M-5 | 全窗集合 `nasdaq` 成员零行为锁（删 nasdaq 0 红；^SOX/^IXIC 幻影夜退回每夜降级东财将测试全绿） | B M-1 |
| M-6 | 新浪 HG 全量深度「实证」声称无记录（协调者直测 2589 行/2016-12-27 起已补证）+ 接受日志「疑似假日/非交易日」在「源历史起点晚于窗起」形态误导 | A N-M3（K5 收窄）+N-M4 |
| M-7 | 腾讯族幻影 bare 行同病理潜伏（^GSPC 形态实证；放宽会重开 I3 静默截断——挂 friction 观察项，不改码） | A N-M6 |
| M-8 | r7 复查处置回执对草图推演①只在主句解读下成立（括号解读首夜可愈合）；②两种解读均成立、偏离判定不变——建议回执补一句 | A N-M7 |
| M-9 | a89a031 把远期时钟假红提前一天：2029-01-13 单日红（b850420 同日绿，双树冻结对拍）；01-14 双红=既有接受类 | B M-7 |
| M-10 | `--tickers ""` 静默=全量 14 票（其余错误形态全 fail-loud exit 2） | B M-8 |
| M-11 | 红笔同族 friction 零登记：`f31415f`/`65dddea` 中态红已自报自修（提交信息⑦/CHANGELOG⑦/queue 三处如实、5 分钟修复、HEAD 绿、契约网首功），但 friction-log 无模板↔入口单侧更新复发条（11-08 条同类第 3 案）。席 B 按任务书「任一笔红=Critical」口径计 C-1，定稿按登记面口径计本条 | B C-1 + C C2 + K6 |
| M-12 | 文档杂项四件：skill `daily-watch.md:96` f 项同步副本未补 launchd 面（prompt 已写 LAUNCHD-FAIL）/ zsh 条字母清单非穷尽（12 个变形字母实测，条列 9 个为子集，漏 A/P/Q；修法 `${rev}:path` 覆盖全形态）/ 入库 r7 复查报告 Minor 9「000812」typo / A8 红名单文件集口径注记 | K-M1 + K7 + C C6 + B M-10 |
| M-13 | shell 包装器×4 / plist×4 / 两份生产 prompt / `install_launchd.sh` 零测试锁（plist 硬编码 `/Users/berton/...` 绝对路径；仓内有 shell 可测先例）——项目级决策是否入契约网 | B B5 |

观察（不计案）：`eastmoney` 入全窗集合 0 红=路径不可达（B）；`daa54f6` 条目⑦措辞歧义（C）；XAU 12-25 幻影行与 ^TNX bare 行的「接受路径将原样保留」语义已由 M1 修根声明覆盖。

## 八、生产运行面 X 系列（范围外撞见）

- **X1（12-26 首个无人值守轮）**：`ok 6 / fail 8`（旧代码 12-24/25 轮 ok 4/fail 10）。ok 6=^GSPC/^DJI/HSTECH（腾讯）、HG00Y（新浪）、000832（中证 2 行→12-25=412.09）、**^IXIC=Nasdaq 超时→腾讯接管（r7 C1/I3 链降级生产首验通过）**。fail 8 三票定因（协调者直读）：^TNX=FRED 窗内空返回（DGS10 止于 12-22，假日周发布滞后）→东财链尾限流；^SOX=Nasdaq 超时+链尾东财限流（链无境内中段腿）；XAUUSD=X=新浪假日无 bar（直测末日 12-24）→单源链 fail。**M1「全窗源接受」路径零触发**；推演首次触发=12-30 夜（beg=12-25 幻影尾行、FRED 回 12-28 值）。
- **X2（qlib 口径变更）**：12-26 21:00 **探测到 12-25 新包**、aria2c 对 release-assets 三发全败（errorCode=5/1）、23:00 发布探测 HTTP 000 rc=2——「上游停发、等新包自愈」已变为「包已发布、卡下载」；PATH 修复本身已生产验证（aria2c 实跑、探测到位）。day.txt 仍 12-18。
- **X3（f 项首跑预告）**：12-28 08:35 首次带 launchd 段的盘前轮，48h 窗只覆盖 12-26 08:35 之后——jsonl 4 行只点得名 2 行 qlib，12-25 两行在 I-1 修復前永不被点名。
- **X4（TIP）**：翻译层生产首验通过；序列自 12-17 起无成功落盘（限流持续）。
- 无头会话边界纪律良好：按 D5-a 未补跑、如实上报、零提交、范围外发现点名而非动手。

## 九、声明核对（主对象 a89a031 关键声明）

| 声明 | 核对 |
|---|---|
| 测试 61→65 + 既有加固四发 | ✓ 席 B 计数与 diff 双核（只加不改、全 load-bearing） |
| 变异八发全灭（最小变异口径+红名单） | ✓ 席 B 100% 复现、红名单逐字一致（A8 文件集口径注记=M-12） |
| M1 修根偏离草图、依据留痕 | ✓ 席 A 逐状态+16 夜推演成立且强于回执（M-8 一句补强）；回执/提交信息留痕齐全（席 C C6） |
| `incremental_beg` 一字未动 | ✓ 三 rev 函数体哈希一致（席 A） |
| Q-20261123-08 两发自愈用例原样全绿 | ✓ 两席各自实跑 |
| 全量 1802+11（主检出口径） | ⚠ 沙箱 1801+12，总数同、差额=已知 gitignore 环境差 |
| 12 笔提交信息↔树 | ✓ 席 C 12/12 PASS（含落点词 6 处） |

## 十、不可证 / 待验证

1. 12-28 轮 ^TNX FRED 愈合预言（视 FRED 补发节奏；12-27 直读止于 12-22——大概率顺延，顺延本身不是缺陷）。
2. M1 接受路径首次生产触发（推演 12-30 夜；到时读 `^TNX.jsonl` 尾行 source 与「接受 N 行」日志）。
3. DX-Y.NYB 12-25 `sina` 快照行（价 106.124≠12-24）写入者未实证（席 C）。
4. 无头档 reasoning 档位（r6 起不可证，日志只见 model 名）。
5. TERM 后真实 node 退出延迟量级（E7 以 stub 3s 量化窗口存在性）。
6. plist 与 app 档排程「等价性」终验（app 库不在沙箱；装态↔仓内已证一致）。
7. 入库 r7 复查报告与 /tmp 原稿一致性（原稿易失，按口径改核回执↔树=席 C C6）。

## 十一、证据索引

- 沙箱：`/tmp/maxreview-20261227-A`（`out/report.md`、`out/p1_*.log|json`、`out/p2_*.log`、`out/p3_*.log`、`harness/`）、`-B`（`out/report.md`、`out/b1_*`、`out/b2_*`、`out/mut_*.jsonl`、`out/mut_table.md`、`out/probe_*.txt`、`out/b4_*.txt`、`out/b5_*`、`out/final_check.txt`、`out/pristine_sha256.txt`）、`-C`（`out/report.md`、`out/prod-facts/`）。
- 协调者：`/tmp/.mr-private-20261227/`（`coordinator-clues.md`、`k1_prod.txt`、`k1b_ledger.txt`、`k2_prod.txt`、`k5_sina_depth.txt`、`k6_contract.txt`、`k7_zsh.txt` 及各探针脚本）。
- /tmp 易失，定稿以本报告与仓内文件为准。

## 十二、拍板项（pending，等用户）

| # | 项 | 内容 |
|---|---|---|
| D1 | I-1 盲窗修根 | f 项 `--hours 96`（或拍板其他值）+ skill `:96` 同步 + 窗语义锁 + 双登记 |
| D2 | I-2 解耦 | scan 内 DB 读局部 try、launchd 段无条件执行 + 2 测试 |
| D3 | I-3 勘注波 | 12-26 轮回填五面 + friction `:1544`/`:1579` 与复查回执预言勘注 + queue `:445` 勘正 + active-context 勘注；幻影行（^TNX/XAU 12-25）清理与否单列 |
| D4 | I-4+M-5 | 常量契约测试一发 + nasdaq 成员测试一发 |
| D5 | M-1/M-2/M-4 | trap 补 `wait`（可加超时 `kill -9`）/ health 异常面收口 / TIP 两断言 |
| D6 | 其余 Minor | M-3/M-6~M-13 全修 / 核心修 / 记录备查三档选一 |
| D7 | 报告入库+修复波拆笔 | 点名才做；修复波不必等 12-28~12-30 生产验证窗（验证窗观察项可挂 friction，互不阻塞） |

## 十三、执行与协调者自伤

- 席位运行：A 37 分钟（约 17M tokens/121 调用）、B 中断续跑合计约 47 分钟（201 万 tokens 续跑段）、C 36 分钟（826 万 tokens/88 调用）；三席 nonet 零拦截、收席树指纹=基线、生产 launchd 零触碰（包装器实验全在替身 harness）。
- 席位自伤（详见各报告 §自伤）：席 A 一次 heredoc 直喂 python（违仓规，纯文本替换无网络）+ 变异校验器手抄哈希错位首轮误报 + stub 首版两缺陷；席 B 一次变异态遗留（pristine 快照抓住还原）+ BSD grep `--exclude-dir` 误扫 .git 噪音一次 + SPEC_ERROR×5 重跑；席 C zsh 探针无 cd 致输出携带主检出 cwd（只读）+ 两条零命中 grep 首轮未带阳性对照、复跑补齐。
- 协调者自伤：①expect-list 首建 `git diff-tree` 多提交参数被当树间比较返回 0 行——`wc -l` 阳性对照抓出，改 `git log --name-only`（「零命中须自证」再添一例：多对象命令形态）；②席 B 额度中断未损失结论（现场落盘续跑），但暴露「额度断点」无预案——本场以「断点现场核读+精确续跑指令」兜底，可复用。
- 协调者直读外部源两次（FRED fredgraph、新浪 GlobalFuturesService，各 1 次 GET）与 `launchctl print` 只读快照——属协调者核现场职责先例（r7 报告 I3 直连同款），非护栏内操作。

## 十四、处置回执（2026-12-27 用户拍板「确认，全修，报告入库 + 修复波拆笔」；修复波四笔拆笔执行）

- **修复波① `e4d2eea`（daily-watch+TIP 测试面）**：M-10（`--tickers` 判空改 `is not None`，空串 fail-loud exit 2）+ M-6（接受日志补「或该源历史起点晚于窗起」，既有断言子串保留；模块头注补新浪深度实证 HG=2589 行/2016-12-27 起、XAU=5184 行/2006 起——N-M3「深度未证」收窄为证据补记）+ 测试 XC 65→67（nasdaq 全窗成员行为锁=M-5；`--tickers` 空串拒绝）+ TIP 29→30（`__cause__` isinstance TypeError=M-4/T2；本仓空 K 线守卫不被二次包裹=T3）+ M-9（sina fills 用例 today 注入，2029-01-13 单日假红消除）。变异四发全灭+还原逐字节一致。
- **修复波② `47d7847`（cron）**：M-1（TERM/INT trap `kill` 后补 `wait` 收割再 exit；替身探针新旧行为对照——new=收割窗内 B 被拒〔同 label 实例在跑 exit 9〕、old 对照=B 窗内已拿锁〔锁 pid 文件=B〕，证明 wait 承重；两形态 A 均 rc=143 stage=terminated 记账）+ M-13/M-9（新增 `tests/test_launchd_contract.py` 7 发：bash -n×4/plutil -lint×4/PLISTS 数组==目录文件集/plist ProgramArguments 引用 .sh 仓内存在/盘前 prompt `automation_runs_health.py` 锚+收盘 prompt `update_cross_asset_history` 锚/ts 格式写↔读存在性契约）。变异三发全灭+还原逐字节一致。已知限制注记：子进程无视 TERM 则 wait 悬挂（无先例，硬超时另议）。
- **修复波③ `cf2ddd0`（health 检出网）**：**I-1** 默认窗 48→96（`DEFAULT_HOURS` 常量）——**机制偏离 D1 草图（f 项 prompt 加 `--hours 96`）留痕**：病灶在扫描窗口参数而非 prompt 判据，改脚本默认窗 prompt 零改动（免 cron 行为变更双登记）、覆盖面含未来消费者，DB 侧卡死 running 行的同款周末盲窗一并闭合；**I-2** scan() 库读与 launchd 段解耦（库缺失/损坏→库侧跳过+汇总注明「库不可用」，launchd 段无条件执行）；**I-4** `DEFAULT_LAUNCHD_FAILURES` 路径+`DEFAULT_HOURS==96` 双常量锁；**M-2** JSON 非对象行归入不可解析点名+文件不可读点名不炸；**M-3** 窗边界恰在 cutoff 行+cutoff−1min 行（按剔除方向补——±1min 漂移与 `<=` 变异翻红）+缺 ts 假默认/空行/log 字段并入夹具+main 三旗透传锁（capture stdout 承重，`--launchd-failures` 失效读真实默认文件即红）。测试 9→13 发，变异 10 发全灭+还原逐字节一致。
- **修复波④（docs，本笔入库）**：M-12 zsh 条字母清单补全（`A`/`P`/`Q` 共 12 个静默变形字母，协调者 52 字母全量实测；AGENTS/CLAUDE/templates×2 四处同笔同文，契约测试绿）+ skill `daily-watch.md` f 项段补 launchd 面（LAUNCHD-FAIL 转引+jsonl 路径+默认窗 96+库不可用注记）+ r7 复查报告两处勘注（M-8 补句=推演①的解读依赖与「闸门侧是唯一不破坏自愈语义的修根位置」更强结论；Minor 9「000812」→000832 typo）+ **本报告入库（含本回执节）**。
- **M-7（观察，friction 挂项〔本地侧〕）**：腾讯族幻影 bare 行同病理潜伏（^GSPC 形态实证；放宽会重开 I3 静默截断，不改码，friction 观察项盯腾讯族 bare 行出现幻影日期即触发）。
- **M-11（friction 复发条〔本地侧〕）**：`f31415f`/`65dddea` 中态红（入口↔模板四处同源拆笔）已自报自修（`daa54f6` +4.5 分钟、CHANGELOG⑦/提交信息⑦/queue 三处如实、契约网首功）——friction 补模板↔入口单侧更新同族复发条（11-08 条同类第 3 案之后）。
- **I-3 勘注波（〔本地侧〕随本波执行）**：12-26 首个无人值守轮结果（ok 6/fail 8、^TNX 未愈合、XAU fail、M1 接受路径零触发）回填 friction/queue/报告本节；friction `:1544`「明日 18:10 生产轮自愈」与 `:1552`「f 项 prompt 零改动」、`:1579`「次晨盘前 f 项将点名」三句预言落空补勘注；queue `Q-20261225-02` 行「上游确定性无新包」勘正（12-26 21:00 探测到 12-25 包、卡 release-assets 下载）+首轮结果回填；active-context `:26` 「零东财调用」勘注。幻影行清理（^TNX 12-25 bare、XAU 12-25 假日重复行）**单列拍板**→queue `Q-20261227-03` pending（清理须 amend 两步，未点名不动已入账产物）。〔r9 M-12 勘注（2026-12-31）：原误写 `Q-20261227-01`——queue:448 实为 UBS source 卡（done），幻影行清理实为 `Q-20261227-03`（queue:450 pending）；`0ba7d96` 提交信息层同错号属已推送历史、按 r9 报告处置建议不回写〕
- **D1~D7 对账**：D1=修复波③（偏离草图已留痕）/D2=修复波③/D3=本笔勘注波+queue 单列/D4=修复波③（常量锁）+修复波①（nasdaq 成员锁）/D5=修复波②（M-1）+③（M-2）+①（M-4）/D6=M-6~M-13 全落（M-7 观察/M-9 记录性测试锁=修复波①/其余全修）/D7=本笔报告入库+四笔拆笔（逐笔 `check_commit_health --full --ruff` 见下）。
- **验证窗观察项（不改码，下一场/日常判读用）**：12-28 08:35 f 项首跑（96h 窗起=周四 08:35——jsonl 4 行全部在窗内点名，I-1 修复生效首验）；12-29/12-30 夜 M1 接受路径首次生产触发（读 `^TNX.jsonl` 尾行 source 与「接受 N 行」日志）；qlib 下载侧待网络自愈（12-25 包已发布）。
- **修复波验证记录**：逐笔 `check_commit_health --base 4d638f6 --full --ruff` 四笔全绿；全量 pytest/ruff 数字与变异红名单见各笔提交信息；`freeze_date_sweep` +748/+749 探针确认 M-9 消除（2029-01-13 HEAD 绿；01-14 既有接受类双红维持）。
