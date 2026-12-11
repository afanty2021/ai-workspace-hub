# 2026-12-10 max 评审 r3：近期变更（`057220c..8e3ff72` 五笔 + 当日未提交三摊）

> 三席串行 + 协调者逐条回源。评审期间主检出只读（封存 HEAD=`8e3ff72`，工作树 5 个跟踪文件未提交，diff 指纹 `b240b46c…`）；修复、提交、推送均等用户口令，本报告落盘时未提交。
> 评审期间主检出被并行会话改动三次（11:05 / 11:55 / 14:48，见第一节「范围漂移」）——**结论一律按封存快照出**，每条 finding 另列「现行状态」（18:2x 复核，HEAD=`232e0d6`）。
> 并行场：同日另一会话对「当日未提交修复」做了一场 max 评审（Q-20261210-04，定稿 0C/3I/6M），与本场对象有重叠，交叉印证见第八节。
> **处置回填（19:4x）见第十三节**：修复波已落工作树（按未答先行惯例、待追认，未提交未推送）；D1 预备就绪、两项边界动作待放行；收尾回归另发现 D6。
> **20:0x 更新**：用户放行 18:10 prompt 改动——D1〔b〕+ D3 已执行并回读核验（见 13.6，已生效）；外部仓改名（D1〔a〕）仍未放行。
> **12-11 05:5x 更新**：用户放行外部仓改动——D1〔a〕已执行（见 13.7）；同条消息另指方向：不用 akshare 改用本仓数据源、工具纳入本仓一起管理（方案待拍板）。
> **12-11 晚更新**：用户拍板「保持独立 + fork 管理」并批准方案——fork 分支与三笔本地提交、港股年报兼容（参数名 + 列名）、核验脚本补 `market_data_missing`、D6 均已落（见 13.8）；CronUpdate 新键转引（18:17，prompt 6414→6473 字符 verify 过）与建 fork 推送（afanty2021/visual-stock，main=`ff764a1`+hub=`c19919a` 已上 fork）已点名执行；提 PR / 本仓提交推送待点名。

## 一、范围判定

- **被评审对象**：`057220c..8e3ff72` 共 5 笔 + 工作树未提交三摊。

| 组 | 笔 / 摊 | 内容 |
|---|---|---|
| 知识追认 | `e0a533f`、`83e60dc` | 12-09 评审 r2 D2/D5 追认落账（各 2 文件 2 行） |
| 护栏与 CI | `6fae09a`、`c2ab113` | sitecustomize `AF_UNIX` 容缺 + automation_prompt newline；护栏豁免只作豁免 + selftest 缺席模拟三面 |
| 行情导出器 | `8e3ff72` | hub-ui 市场页行情适配器 `export_hub_market.py`（+38 发测试；未推送） |
| 未提交① | `check_commit_health.py` + 测试 + CHANGELOG | 解释器自认 + 跳过数守卫 |
| 未提交② | CHANGELOG + `daily-watch.md` 末行 | 18:10 收盘档 cron 追加第 7 环节（价值回归数据更新；prompt 本身不在 git） |
| 未提交③ | EXP-20261123-01 | 复审记录新增一行 |

- **范围漂移（事实，三次）**：
  1. **11:05** 协议升格包（`AGENTS.md`/`CLAUDE.md` 各 +1 行、CHANGELOG `### 修复` 顶部插条、`daily-watch.md:95` 运行账本段升格）。协调者逐文件 sha256 对拍：三席评审对象零漂移，通告落各席收件箱（`drift.md`）。
  2. **11:55** 席位在跑期间：`check_commit_health.py` 的 I3 修根（红笔优先提前）+ 混跑测试；`daily-watch.md:142` 加「〔当时口径，2026-12-10 起为七环节〕」注记。
  3. **14:48** 三包提交：`fc6d27e`（= 未提交① + I3 修复）、`76fed2c`（= 未提交②）、`232e0d6`（协议升格）。定稿时工作树只剩未提交③（EXP 卡 1 行，sha256 `80902b60…` 与封存一致）；main 领先 origin/main 4 笔（`8e3ff72`/`fc6d27e`/`76fed2c`/`232e0d6`），CI 均未跑。
- **本地侧面（评审快照）**：三档 cron prompt（`automation_prompt.py export` 回读；18:10 档 5774 字符，定稿前复核未变）、queue、friction-log、`data/custom/us-hy-oas.jsonl`、外部工具 `tools/value-reversion/`（gitignored 独立仓库，HEAD `ff764a1`）的源码与 `data/out/`。
- **不在范围**：网络实测（禁网，且东财域 IP 封禁在身）；GitHub CI 实跑（`8e3ff72` 及其后 3 笔从未推送）；外部工具的任何执行（只读读码）；平台侧 turn / 命令超时行为；automation 库历史版本。

## 二、方法

- 三席串行（A→B→C；账号级配额窗，并行只加速烧穿），各占独立沙箱（`tools/review-infra/build_sandbox.sh`，HEAD=`8e3ff72` + gitignored 本地侧叠加 + 5 个未提交跟踪文件，密钥文件不叠加）：

| 席 | 范围 | 沙箱 | 实验面 | 报告 |
|---|---|---|---|---|
| A | `8e3ff72` 导出器：代码、测试锁、变异、生产现场、提交声明↔树 | `/tmp/maxreview-20261210-r3-A` | 独立变异 29 发 + 600 发 fuzz；237 读数复算 | `report.md` 164 行 |
| B | 护栏两笔 + `check_commit_health` + 全区间提交卫生 | `/tmp/maxreview-20261210-r3-B` | 变异 26 发（check_commit_health 16：11 杀 / 5 存活；护栏 10：3 杀 / 7 存活）；逐笔 `check_commit_health --full --ruff`；退出码六情形 | `report.md` 29818B |
| C | 第 7 环节 + EXP 卡复审行 + 两笔追认落账 | `/tmp/maxreview-20261210-r3-C` | 外部工具读码（含装机 akshare 源码逐接口定位）+ `run.json` 与 27 份 detail 复算；失败面 10 形态 × 次晨检出性；三方一致改动级对照 | `report.md` 218 行 |

- 席位纪律：主检出只读、不派子代理、Quant-3.11 + 禁网护栏、脚本落文件、变异逐发 sha256 还原、零命中带阳性对照、边做边写 `report.md`。护栏日志：A、C 沙箱 `nonet.log` 不存在=零拦截（`guard/sitecustomize.py:51-54` 惰性写，零违规不落文件）；B 沙箱 187 行全部为 selftest 自带探针主机（七主机去重），真实外联 0 行。收席核：三沙箱 HEAD 仍 `8e3ff72`、恰 5 个 ` M`、diff 指纹仍 `b240b46c…`。
- 协调者：①派发前攒独立线索（`coordinator-clues.md` A1–A12 / B1–B8 / C1–C10，不透露给席位，交稿后交叉比对）；②每席交稿后逐条回源（`verify-notes-{A,B,C}.md`），关键 finding 换打法独立复现；③漂移逐文件定性；④定稿前把 HEAD 导出成干净副本重测现行状态（不碰主检出工作树）。

## 三、结论

**1 Critical / 10 Important / 25 Minor —— With fixes（三席均判 With fixes）。**

- **5 笔逐笔健康检查全绿**（每笔全量 pytest + ruff，ruff 全 0 错）：`e0a533f`/`83e60dc`/`6fae09a`/`c2ab113` 各 1636 passed / 12 skipped；`8e3ff72` **1674 / 12**（与 CHANGELOG 声明逐位一致，+38=导出器新测试，账目闭合）。提交声明↔树：`8e3ff72` 23 条中 22 成立、1 部分过度概括、1 不符（见 I2）、3 不可证；两笔追认各恰好 2 文件 2 行，无超范围 hunk。
- **两处代码的核心实现无需返工**：导出器口径与 `price_windows` 权威工具逐位对齐、量级守卫真实拦截、密钥零泄漏、日报接线失败隔离；护栏 c2ab113 修根达成（G0 回灌变异本地可红、缺席模拟三面是回灌的唯一本地锁）。
- **Critical 一条（C1）在第 7 环节**：外部工具装机的 akshare 1.20.76 已把两个日线接口改名，工具仍调旧名——入围股的行情 / 网格回放 / 交易计划层**当晚 10:19 那次运行就已经全空**，而工具退出码为 0、日志写「完成：350 只 → 27 只通过」。18:10 档第 7 条只看退出码，今晚首跑（18:25:43）已实测证实：日志写「完成」、退出成功，回放与行情层仍全空（第十二节）。信号清单本身（排名 / 评分 / 推荐）不受影响——评分不经过行情层。
- **Important 十条分四层**：
  1. **检测缺口（C1 的对策面、I5）**——第 7 条的成功判据对整层失效零分辨；skill 副本比 canonical prompt 少 4 条行为约束。
  2. **健康检查脚本的测试锁（I3、I4）**——跨笔红笔被 exit 3 掩掉（并行场已修）；解释器转发链零锁（定稿时仍在，HEAD 副本变异实测 16 发全绿）。
  3. **导出器（I1、I2）**——legacy 工作区导出落点与 reader 读取点分叉；「合法相邻比上界 1.25」的守卫依据与事实不符（实测 1.5797），窗内断裂置空无留痕。
  4. **文档与知识卡（I6–I10）**——EXP 卡新行变量错配 / 读数滞后 / 引用失真三处；安装文档与信号页 UI 仍教已被否决的 `daily --schedule`（照做=双跑）。
- **定稿时现行状态**：I3 已修（`fc6d27e`）；m11 半修（render 侧已补锁，报告头一侧仍无锁）；其余全部未修。

## 四、Critical

| 编号 | 席 | 位置 | 现象 | 根因与证据 | 修法 | 现行状态 |
|---|---|---|---|---|---|---|
| C1 | C（协调者核实后维持定级、修正影响面） | `tools/value-reversion/avr/sources/akshare_source.py:233,237`（外部仓，只读）；本仓侧=`automation-1e7fca91` 第 7 条判据 + `daily-watch.md:142` | 第 7 环节的核心交付物（价值回归数据每晚自动更新）带着「**退出码 0 但行情 / 回放 / 计划层全空**」的形态进入首跑，且本仓无任何检出面：当晚简报报成功、次晨 8:35 第零步 a–e 不看 `run.json`、工具不写 run-log | **根因**：`requirements.txt:1` 是 `akshare>=1.17`（无上界），今日装机拉到 **1.20.76**；akshare 自 1.20.46 起 `stock_zh_a_daily`→`stock_zh_a_hist_sina`、`stock_hk_daily`→`stock_hk_hist_sina`，旧名无别名；上游 HEAD 仍 `ff764a1`，未修。**为何静默**：`ak.stock_zh_a_daily` 是 `_call(...)` 的实参（重试包装之外）→ AttributeError 直接冒出 → `SourceChain.get` 捕获 → `ctx.fetch` 返 None → `pipeline._detail` 走「取不到行情」分支（:116-117，不抛）→ `run(cfg)` 正常返回 → `daily.run_daily` 记「完成」+ exit 0。**现场**：`data/out/run.json`（10:19）mode=live、350 只→27 过，漏斗 350→136→107→36→27（price 不在四步漏斗内）；passed 行 `replay`=None **27/27**、`holding`=False **27/27**；`data/out/stocks/*.json` 27 份全部 `price: []` + `replay.note`「取不到行情：…AttributeError: stock_zh_a_daily 已在 1.20.46 更名为…」；估值层完好。**影响面（协调者实测）**：hub-ui 信号页只读 `run.json`（`hub-ui/lib/value-reversion.ts:8,78`），消费的 rank / score / percentile / pe / pb / roic / recommend / reason 全在；`_score`（`pipeline.py:86-96`）只用估值分位、`fcf_to_profit`、原因卡裁决，**不经过行情层**——信号清单正常。死的是逐股详情层：价格序列、网格回放、目标价 / 仓位计划、持仓标记（点「看详情」进 8765 看板才可见） | 三层，前两层需你放行：**(a) 外部仓两处调用改新名**（`ak.stock_hk_daily`→`ak.stock_hk_hist_sina`、`ak.stock_zh_a_daily`→`ak.stock_zh_a_hist_sina`）——协调者读码核过：新签名参数兼容（港股 `symbol`/`adjust`；A 股 `symbol`/`start_date`/`end_date`/`adjust`），qfq 分支输出含 `date`/`open`/`high`/`low`/`close`，满足 `parse_daily`（`akshare_source.py:83-90`）列契约；失败取数不进缓存（`avr/sources/__init__.py:174` 只在成功时 `cache.put`），改完下一次运行即重取。真实取数未验证（禁网），以修后首跑为准。本地 patch 撞硬边界「不升级 visual-stock 代码」，且上游修好后本地补丁应丢弃。**(b) 18:10 prompt 第 7 条加机械核验**：exit 0 后读 `run.json`，status=passed 的行 `replay` 全为 null → 简报⑤按「已更新但行情 / 回放层空」告警（不算档失败）；skill 同步 + 双登记（CronUpdate）。(a)(b) 都做才是修根：(a) 修当前这一处，(b) 挡下一次外部接口变动。**(c) 备选**：工具 `.venv` 内钉 `akshare<1.20.46`——改环境不改代码，但重装依赖即被冲掉，且旧版与其余接口的兼容未核，不推荐 | 未修。**首跑已证实**（18:25:43）：`daily.log` 首行「完成：350 只 → 27 只通过」，passed 行 `replay` None 27/27、27 份详情 `price` 全空——预测逐项命中。处置窗口=现在到明晚 18:10 之前。实测见第十二节 |

## 五、Important（10）

| 编号 | 席 | 位置 | 现象 | 修法 | 现行状态（18:2x） |
|---|---|---|---|---|---|
| I1 | A | `tools/daily-watch/scripts/workspace_paths.py:139-145`；`hub-ui/lib/market-reader.ts:40`；`tests/test_export_hub_market.py:436-439` | legacy 工作区导出落点与 reader 读取点分叉：`resolve_reports_dir` 见 `daily-watchlist-reports/` 即优先写 legacy 目录，hub-ui reader 硬编码读 `output/daily-watch/market-data.json`；测试 :436-439 反把 legacy 落点锁成预期。写成功、页面永远空、无告警。本工作区无 legacy 目录=现行不引爆，换工作区 / 迁移时炸 | 导出落点与 reader 读取点收敛到同一常量，或在落点≠reader 路径时告警；测试改锁「legacy 工作区下导出位置=reader 读取位置」或显式标注不支持 | 未修（相关文件自 `8e3ff72` 未动） |
| I2 | A（协调者独立复算） | `export_hub_market.py:62-64`、`:119-126`（声明）；`:190-193`（留痕）；`tests/test_export_hub_market.py:195-200` | 守卫依据声明与事实不符 + 窗内断裂置空无留痕：两处写「本池合法相邻比值上界 20% 涨跌停 ≈ 1.25」；实测最大合法相邻比 **1.5797**（688256.SH 2026-05-07 1868.0 → 05-08 1182.53，除权步 −36.7%）。近窗合法最大 ≤1.20，守卫 2.5 零误伤属余量侥幸。留痕只做接缝对，窗内断裂置空无任何说明（test:195-200 恰好锁死该形态） | 注释 / docstring 改成事实（「池内实测合法最大 1.58，阈值 2.5 是经验余量」）并补一条池内最大比回归测试；窗内断裂也写 `SCALE_NOTE` 进来源列，test:195-200 改锁 | 未修 |
| I3 | B（= 并行场 I-1） | `system/scripts/check_commit_health.py` main 末段（封存版 :250-257） | 跨笔情形「红笔 exit 1 优先」不成立：suspects 块先 `return 3`，绿嫌疑笔 + 异笔红笔同区间 → exit 3 掩掉 exit 1，与 docstring「任一笔红则 exit 1」冲突。单测只钉「红 + 跳同笔」形态（suspects 只收 ok 行，红笔永不在 suspects），席 B 变异 15 发全绿=跨笔零锁 | `if red: return 1` 提前到 suspects 块之前 + 混跑测试 | **已修**（并行场，`fc6d27e`）。协调者在 HEAD 干净导出副本实测：16 passed（含新增 `test_mixed_range_red_precedence_over_suspicious_skips`） |
| I4 | B | `check_commit_health.py:243`（转发）→ `:163`（`python or sys.executable`）；测试桩 `tests/test_check_commit_health.py:47,129,294,332` | 解释器转发链零锁：删 `python=pytest_python` 后逐笔 pytest 静默落回调用方解释器，报告头仍宣称解析结果——本变更的核心契约（「跑在哪个解释器下」）可无声脱钩。四处测试桩都收 `python` 形参而不看 | 桩记录收到的 `python` 并断言等于解析结果；补一发「转发被删即红」 | 未修。HEAD 副本变异实测：删转发后 **16 passed**（还原 sha 一致） |
| I5 | C | `system/skills/daily-watch.md:142` vs `automation-1e7fca91` 第 7 条（L26-30） | skill 末行比 canonical prompt 少 4 条行为约束：①「不要用 $PY 或 conda 包它」；②exit-0 简报口径；③硬边界「不改它的 config/rules/tracking」（同一句硬边界只留了「不 git pull」一半）；④「失败不回滚前六条任何产物」。同族判例=11-11 评审 M-2「skill 比 cron prompt 少记三处」 | 四处补进第 7 环节括注（一行内可容）；与 D1 的 prompt 改动同笔 | 未修（四串在 skill 零命中，阳性对照「价值回归」1 命中） |
| I6 | C | `wiki/explorations/EXP-20261123-01-…md:119`（卡 :11、:83） | 卡新行「黄金✓/美元✗=双确认序列满足一半」变量错配：预注册的双确认序列=「黄金止跌企稳 + 12-09 skip 定价」（queue Q-20261121-01；三灯清单 :3「政策确认指标=skip 非黄金」），第二要素是 skip 不是美元；卡 summary 自己写明分歧在「作者押美元、对方押政策确认」。结论方向正确（同行已正确写「政策确认指标（skip）未出现」），归因变量写错会误导 12-15 联读 | 改「黄金✓/政策确认（skip）✗=双确认序列满足一半；本卡反弹双读数（美元回落+真实利率回落）亦满足一半（美元半确认）」 | 未修（卡未提交） |
| I7 | C | 同卡 `:119`「HY OAS 355bp（12-04）」；`data/custom/us-hy-oas.jsonl` 尾行 | 读数滞后且方向未提：写卡时点本地最新=**12-07 363.0**（12-09 18:25 档已落账），12-02→12-04→12-07 = 348→355→363 连续走阔，距 380 否决线 17bp。「未否决」仍真，「信用端未启动」掩盖了方向；上游 R20261210-01:103 本身引的就是滞后值 | 卡行补「最新 12-07=363，348→355→363 走阔中，距 380 否决线 17bp」，12-15 复审列为第一读数；上游报告加勘注 | 未修 |
| I8 | C | `INSTALL-FOR-AI.md:327`、`:352` | 安装文档与新决策冲突，照做即双跑：:327 仍教「或 `./avr.sh daily --schedule` 设成每个工作日 18:30 自动更新」；:352「需要用户自己运行 `./avr.sh run` 或设定时更新」。本变更恰恰拍板「不装它自带的固定 18:30 launchd」；无人值守 agent 被 INSTALL 指引是最现实的误装路径 | Step 6.5 补「本工作区更新已挂 18:10 收盘档第 7 环节（Q-20261210-03），勿再设 `--schedule`（会双跑）」；:352 同步 | 未修 |
| I9 | C | 同卡 `:119`；上游 `output/research/R20261210-01-h1-h10-joint-review.md:37-38`、`output/daily-watch/2026-12/2026-12-10-premarket.md:23` | 引用保真两条：①「美元 9 月加息以来升 5%+」——本地全部上游零出处（R:37 只有「美元升值自压通胀」，无数字无时间锚）；②「SEP 上修 2027 通胀、回 2% 看至 2028」——两份本地上游矛盾（R:37/:67 说 2028，盘前日报 :23 说「2029 年才回 2%」），卡取报告口径未标冲突 | ①删或标 [待验证]；②加冲突注记并标 [待验证]（禁网下无法裁决谁真） | 未修 |
| I10 | 协调者补（席位残留扫描的换位形态漏网） | `hub-ui/app/page.tsx:539`（另 :328、:408） | 信号页顶部「结果」行的 UI 教学串仍写「在价值回归文件夹运行 ./avr.sh run 更新，**或 ./avr.sh daily --schedule 每个工作日自动更新**」——与 I8 同根（决策前的更新路径），且是用户每天在信号页上看得到的那一句，比安装文档更醒目；:328、:408 的手工 `./avr.sh run` 教学与每晚链尾更新重复。席 C 的 A6-2 扫了 INSTALL / README / hub-ui README，结论「hub-ui 侧只描述读取面」，漏了 UI 源码 | :539 改为「本工作区每个交易日 18:10 自动更新；需要手动更新时在它的文件夹运行 ./avr.sh run」并删 `--schedule` 一句；:328、:408 加「（工作区已挂自动更新，手动仅补跑用）」。修 I8 时按三形态一并扫（`git grep -n 'avr.sh'` 已跟踪面共 8 处，其余 5 处已逐条看过无冲突） | 未修 |

**声明判读附注（席 C 表 4，不单列 finding）**：prompt 硬边界「不改它的 config/rules/tracking」按字面为假——每夜 `run` 自身会覆写 `tracking/_scan.md` 与 `reasons/_queue.md`，宜改「不手工修改…（运行自身的 `_scan.md`/`_queue.md` 覆写除外）」；「约 5 分钟」丢了冷缓存 / 年报季首跑约 35 分钟的 caveat（`avr/daily.py` docstring），超过本 harness 前台单命令 10 分钟上限，prompt 无后台运行指引。两处随 D3 的 CronUpdate 一并改。

## 六、Minor（25）

| 编号 | 席 | 位置 | 现象 | 修法 | 现行状态 |
|---|---|---|---|---|---|
| m1 | A | `export_hub_market.py:215` | as_of 全缺但价格有效时 `generated_at` 兜底成导出时刻，页面顶把导出日当行情日 | 全缺时置空或标「导出时刻」 | 未修 |
| m2 | A | `parse_trade_date` | 不认 ISO 带时刻、epoch→`1969-12-31`（复用件现状，fail-safe） | 登记，或在复用件处统一 | 未修 |
| m3 | A | 导出器 CLI | 对损坏快照裸 ValueError 堆栈（不捕获） | 捕获后输出一行可读错误 + 非零退出 | 未修 |
| m4 | A | `export_hub_market.py:76-79` | 模块级 `sys.stdout/stderr.reconfigure` 的 import 侧效（同 mootdx 先例） | 登记不改 | 未修 |
| m5 | A | `tests/test_export_hub_market.py`（TS 契约测试） | 源码字符串顺序断言 + TS 正则抽字段=实现细节锁（脆而响，有阳性对照兜底） | 登记 | 未修 |
| m6 | A | `market-data.json` 顶层字段 | `quotes_state`/`fetched_at`/`snapshot`/`exported_at`/`caliber` 与行内 `market`/`category` reader 不消费（留痕，无契约锁） | 登记 | 未修 |
| m7 | A | XAUUSD=X 等 24h 品种 | 导出读数与 `price_windows` 同日差 0.1–0.2pp（快照价 vs bar 收盘，口径内） | 登记 | 未修 |
| m8 | B | `check_commit_health.py:93-99` | `--python /usr/bin/true` 过校验（只看存在 + import pytest 的返回码）→ 全绿 exit 0，pytest 从未执行（显式指定 + 报告头如实，故 Minor） | 校验加 `--version` 或最小 sanity 调用 | 未修 |
| m9 | B | 同上 | 显式解释器不验版本兼容（`/usr/bin/python3` 过校验 → 收集错误红 exit 1，诚实失败） | docstring 补一句 | 未修 |
| m10 | B | `check_commit_health.py:164-165` | 跳过数取 stdout+stderr 拼接后的最后一个非空行；pytest 若在摘要行后往 stderr 落尾行 → 守卫静默失效（现行 `-q` 面 stderr 为空，未构造出真实形态） | 只解析 stdout 摘要行 | 未修 |
| m11 | B | 报告头 print（:240）与 render `⚠跳` 边界（:184-185） | 两处均无锁（席 B 变异 M14/M16 存活） | 各补一发断言 | **半修**：render 侧已补锁（并行场，`tests/test_check_commit_health.py:309` 断言 `⚠跳20`）；报告头一侧仍无锁 |
| m12 | B | `guard_selftest` 缺席模拟 | 模拟「真实性」脆弱且无锁：`_exempt_unix` 默认参数在 def 时绑死（G7）后模拟照常 PASS=静默空转 | 模拟后断言 `_AF_UNIX is None` 确被消费方读到 | 未修 |
| m13 | B | `guard_selftest` finally 还原 | 还原无消费方（G6 存活）——卫生代码正确 | 登记 | 未修 |
| m14 | B | `_conda_env_candidates` | 候选顺序与「CONDA_EXE 优先」语义无锁（单候选机不可区分） | 构造多候选夹具补一发 | 未修 |
| m15 | B | `tools/review-infra/README.md` | 「护栏覆盖面」「已知坑」未登记 Windows 容缺与缺席模拟（修根覆盖面的换位形缺口）；README:13「6 例测试」实 9 例 | 补两段 + 改计数 | 未修 |
| m16 | B | `CHANGELOG.md` 12-09 条目 | 两笔 fix（`6fae09a`/`c2ab113`）条目落在 `### 新增`（当时通行做法，freshness 不分区位） | 后续归位到 `### 修复` | 未修 |
| m17 | B | `CHANGELOG.md` `6fae09a` 条目 | 「约 70 发依赖型被跳过」vs 实测 47 | 改「47 skipped（12-10 实测）」 | 未修 |
| m18 | C | `docs/superpowers/notes/2026-12-09-max-review-r2.md:191` | 叙述句残留「标待追认」；同节表行（:196/:199）已解除，叙述句未加指针 | 补半句「已追认见下表」 | 未修 |
| m19 | C | EXP-20261123-01 frontmatter | `last_reviewed_at`/`updated_at` 仍 2026-11-23，未随 12-10 复审更新（同族 EXP-20261111-01 惯例=复审随 bump） | 两字段 bump（`append_frontmatter.py`） | 未修 |
| m20 | C | `tools/daily-watch/README.md:481` | 注释「定时任务每日 18:10 自动跑四条」——上下文自洽，但批量已是七环节 | 补一句指向（含第 7 环节归属） | 未修 |
| m21 | C | `automation-1e7fca91` L22 | 第 6 条 d 项「不影响前五环节简报」是旧计数措辞；加第 7 条后第 6 条失败时对简报⑤的保护不闭环 | 改「不影响其余环节简报」 | 未修（prompt 自导出后未变） |
| m22 | C | `automation-1e7fca91` L1 | 「1-5 都拉 mootdx/pytdx」不精确（第 3 条=东财 push2his + 新浪、第 4 条=东财 datacenter / 基金），第 6 条仍无归属 | 既有瑕疵，顺手改准确 | 未修 |
| m23 | C | EXP-20261123-01 `:119` | 黄金读数压缩失真：上游 R:38「+1.7~2%」且 :135 区分期货 $3,861–3,865 与现货 $3,840–3,847「不做跨源精确定位」，卡压成「+2% 三周新高 $3,840–3,865」 | 还原两口径 | 未修 |
| m24 | C | 同卡 | 术语三处未预注册：「三态归读=『紧缩已定价』段」（卡内三态=反弹 / 美元荒 / 滞胀失效域）、「黄金体温计第二段确认」（只预注册过「第一读数」）、「半确认 / 确认 / 未否决」档位词 | 12-15 复审一次性预注册 | 未修 |
| m25 | C | `avr/daily.py:34-60`（外部仓） | `run_daily` 退出码不含 tracking 腿（`scan_for` 失败只追加「跟踪清单没写成」）；prompt「exit 0=成功」对跟踪腿失效，好在 stdout 行内带该句 | prompt 判定加「输出含『没写成』也告警」 | 未修 |

## 七、通过项（核过且成立的声明）

- **`8e3ff72` 导出器**：237 个多周期读数对拍 `price_windows`，231 一致；6 个不符=3 个守卫有意置空（562800.SH）+3 个 XAUUSD=X 口径内差（m7）。562800 量级守卫真实拦截（快照 6.72 vs 序列 0.682=9.85，独立重算 +866.91% 吻合）。600 发 fuzz 密钥零泄漏；日报接线失败隔离不伤 stdout JSON 契约；席 A 独立 29 发变异全灭。真实仓落盘件与 12-09 快照重投影逐行相等。
- **护栏两笔**：两平台真值表——posix 三版等价；Windows 上 `057220c`=AttributeError（CI `[WRONG-EXC]`×3）→ `6fae09a`=恒假不过闸=LEAK（CI 实证真外联 10060 + 双 LEAK）→ `c2ab113`=恒过闸正常拦。G8 复合变异（删模拟 + 回灌）rc=0 零 LEAK，证明缺席模拟是回灌的唯一本地锁。CI run 48429858468 三腿全绿（协调者从 GitHub 读回的事实件）。
- **`check_commit_health`（封存版）**：CHANGELOG 端到端声明逐位复现——`--python /opt/homebrew/bin/python3` → 1602 passed / 47 skipped → 绿⚠跳47 + `[跳过异常]` + exit 3。叠加树全量 1681 passed / 11 skipped，+6=新增 6 发全过；12→11 的 1 例 skip=`tests/test_check_queue_tables.py:537`（queue 本地侧存在性环境差），非叠加面引起。
- **第 7 环节**：双登记三面互证——CHANGELOG ↔ queue Q-20261210-03 ↔ prompt 导出件（5774 字符，三方逐字节）；标题 / enabled / cron `10 18 * * *` 四项未动。链尾保序成立（「前六条结束后执行」）；升级排除面已在仓（`system/scripts/upgrade_workspace.py:25` 含 `tools/value-reversion`，`tests/test_upgrade_excludes.py` 锁）；本机无 `com.ah-value-reversion.daily` launchd 条目。稳态对东财流量≈0（主力=百度股市通 ~700 请求/晚；东财面只在年报季激活且端点 `emweb` 不在本仓依赖面）。
- **EXP 卡新行**：主线判读方向与预注册判据一致（skip 未出现→2018 剧本维持不采纳；1c 阈值 380×2 日未破；H5/H7 `next_review_at: 2026-12-15` 属实）。`rebuild-index` dry-run 三索引 changed=false；`tests/test_knowledge_index_consistency.py` 1 passed；`tests/test_repository_contract.py` 12 passed。
- **两笔追认**：`e0a533f`/`83e60dc` 各恰好 2 文件 2 行；「卡面 `bec54f1` 已按此落地」属实；「待追认」三形态扫描（字面 / 无关键词 / 变体写法，含 gitignored 本地侧）在本轮范围内仅余 m18 一处。

## 八、协调者核实与勘正

1. **C1 影响面修正**（见第四节）：席位「replay summary 非空 = 0/350」按全池计是空真——failed 行本就不带 replay；有意义的是 passed 行 27/27。「hub-ui 信号页照常渲染——但…整体为空」易读成信号页坏了：实测信号清单的字段全在，`_score` 不经过行情层；死的是逐股详情层。定级维持 Critical 的依据=一整层静默失效 + 假成功 + 零检出 + 每晚复现，且正是 CHANGELOG 否决 launchd 时点名的「失败无告警面」在新设计里的复现。
2. **守卫依据事实**（I2）：协调者独立脚本扫 68 票池 × 近 250 根 bar，最大合法相邻比 1.5797（688256.SH 05-07→05-08）；席 A 算的 1.5797 与协调者算的 0.6330 是同一对 bar 的两个方向。近窗合法最大 ≤1.20。
3. **退出码优先级**（I3）：代码直读（suspects 先 `return 3`）+ 席 B 真链路情形表逐格核对。定稿时已在 HEAD 副本确认修复落地。
4. **解释器转发**（I4）：`python or sys.executable`（:163）+ 四处测试桩直读；定稿时在 HEAD 副本重做变异（删转发 → 16 passed → 还原 sha 一致）。
5. **护栏惰性日志语义**：`guard/sitecustomize.py:51-54` `if not _LOG: return` + 逐事件 `open(...,"a")`——`nonet.log` 不存在=零拦截，不是护栏失效。
6. **换位形态补漏**（I10）：席位的文档残留扫描按「文档位」枚举，UI 源码里的教学串不在枚举面内——修根覆盖面三形态里的第③类，协调者补扫 `git grep 'avr.sh'` 抓出。
7. **并行场交叉印证**（Q-20261210-04，0C/3I/6M）：两场重叠面只有 I3（= 其 I-1，已修）与 m11 的 render 半边（= 其 Minor A 之一，已补）；其 Minor「显式>自动发现优先级」是本场席位未报的测试缺口，也已补（test:210-217）。**本场独有、并行场未立**：C1、I4、I5、I8、I9、I10，以及席 A 与席 C 卡面全部 findings——并行场把「今晚首跑」记为「待验证」，本场席 C 读装机 akshare 源码 + 复算 10:19 的 `run.json`，证明问题在评审时点已发生。并行场的 I-2（盘前 tally）/ I-3（第 5 簇判例时序）不在本场对象内，不重复立案。
8. **协调者自身勘正**：早先把 `run.json` 的 `stocks[0]`（failed 行）当成「行里没有 replay 键」，复核 passed 行后改正；I10 的三处行号以 `git grep -n` 现查为准。

## 九、拍板项

| 编号 | 事项 | 推荐 |
|---|---|---|
| D1 | **C1 处置**（时间敏感：明晚 18:10 前定） | **(a) 外部仓两处调用改新名 + (b) 18:10 prompt 第 7 条加机械核验**。(a) 是两行改名，签名与列契约已读码核过，修后下一次运行即重取；(b) 挡下一次外部接口变动，skill 同步 + 双登记。(a) 撞硬边界，须你明示放行。只做 (b)=如实告警但详情层继续空；钉 `akshare<1.20.46`=重装即冲掉，不推荐。无论选哪个，friction-log 记一条（外部依赖改名族）。**执行状态**：(b)+D3 于 12-10 执行（13.6）；(a) 于 12-11 05:5x 用户放行后打上（13.7），真实取数待 12-11 18:10 首跑验证；12-11 午后改走 fork 分支并补港股年报第二处断点（13.8） |
| D2 | 其余 9 条 Important + 25 Minor 的处置范围 | **全修，提交 / 推送前修完**。拆笔建议：①导出器代码笔（I1、I2、m1、m3）；②健康检查测试笔（I4、m8、m10、m11 报告头、m12、m14）；③第 7 环节文档笔（I5、I8、I10、m20 + 声明判读附注两处）；④EXP 卡勘正笔（I6、I7、I9、m19、m23 + `rebuild-index --apply`，卡仍未提交可并入）；⑤评审基建与 CHANGELOG 笔（m15、m16、m17）；⑥r2 报告勘注（m18）+ 本报告入库。m2/m4/m5/m6/m7/m9/m13/m24 登记不改 |
| D3 | 18:10 prompt 措辞三处（m21「前五环节」、m22「1-5 都拉 mootdx/pytdx」、附注「不改 config/rules/tracking」与「约 5 分钟」） | **一并改**，与 D1 的机械核验合并成同一次 export → 带计数断言替换 → CronUpdate → verify 回读，避免互相覆盖；同会话双登记 |
| D4 | EXP 卡三处勘正口径（I6 双确认序列改写、I7 补 363 与走阔、I9 两处 [待验证]） | **按第六节修法全改**，与 D2 ④ 同笔；m24 的术语预注册留 12-15 复审。改的是未提交的一行，不涉 amend |
| D5 | 提交与推送 | main 领先 origin 4 笔（`8e3ff72`/`fc6d27e`/`76fed2c`/`232e0d6`），CI 均未跑；工作树剩 EXP 卡 1 行未提交。推荐：修复波落地后一并点名提交，逐笔 `check_commit_health --full --ruff` 全绿再推送；**推送后回看 CI 三腿**（windows 腿尤甚——`6fae09a` 的取反只有 CI 能红） |
| D6 | **外部仓落在 `tools/` 下的两个坑**（收尾回归新发现，见 13.5） | 加根级 `pytest.ini`（`testpaths = tests` + `norecursedirs` 排除该目录）与根级 `ruff.toml`（`extend-exclude`）。两件都是新配置件、动全仓工具行为，提案件已备、未落仓，待拍板。**执行状态**：12-11 方案经批准后已落（13.8；`norecursedirs` 未采用） |

## 十、不可证 / 待验证清单

- `8e3ff72` 及其后 3 笔从未推送，CI 从未跑过；修复波同样未经 CI。
- `8e3ff72` 声明的端到端起 hub-ui + 无头截图：仅原会话可证；「26/26 变异全灭」清单未随提交留痕（席 A 独立 29 发全灭作旁证）；「与上游 market-quotes 分支同位」需联网核对。
- C1 修法 (a) 的真实取数（禁网未验证）；平台侧 18:10 档单命令 / turn 的超时上限（决定「年报季冷跑 35 分钟」的真实风险）。
- 东财 `datacenter.eastmoney.com` 与 `datacenter-web.eastmoney.com` 是否共享限流池（年报季第 7 条激活时的相关性），等 2027 年报季实证。
- 18:10 prompt 旧版 5067 字符无本地快照；export → CronUpdate → verify 的过程不可回放。
- I9 的 SEP「回 2%」年份（2028 vs 2029）本地两源矛盾，禁网无法裁决。
- `e0a533f`/`83e60dc` 提交信息所称「记忆同步」在本地记忆面，不可证。

## 十一、证据索引

- 协调者：`/tmp/coordinator-20261210-r3/`——`coordinator-clues.md`、`coordinator-facts.md`、`task-{A,B,C}.md`、`drift.md`、`dirty.diff`、`verify-notes-{A,B,C}.md`、`verify_a_i2.py`（守卫依据全扫）、`verify_c_c1*.py`（C1 四脚本）、`observe_first_run.py`（首跑观察）、`verify_head_b.sh` + `mut_ib2.py` + `head-verify.log`（HEAD 副本现行状态实测）、`prompt-{1e7fca91,c2895bd5,2b56f6a0}.txt`、`runs_status.py`（automation 库副本只读）。
- 席位：`/tmp/maxreview-20261210-r3-{A,B,C}/report.md`（sha256 前缀 `1f50019e` / `42ea2f50` / `e7a4aef5`）及各沙箱 `scripts/`、`out/`、`nonet.log`。
- 以上 `/tmp` 现场易失，结论以本报告为准。
- 生产现场：`tools/value-reversion/data/out/run.json` 与 `data/out/stocks/*.json`（10:19）、`akshare/data/renames.json`（装机 1.20.76）、`data/custom/us-hy-oas.jsonl` 尾四行、`~/.zcode/v2/tasks-index.sqlite` 副本的 `automation_runs` 表。
- 本评审处置登记：`workspace/review-queue.md` 的 **Q-20261210-06**（`-05` 在登记前几分钟被 18:10 日报档的两张 mover 证据行占用；与并行场 Q-20261210-04 互引，不重复立案）。

## 十二、首跑观察（18:10 档第 7 环节）

- 18:10 档 `automation-1e7fca91` 于 **18:10:09 派发**（`automation_runs` 表 outcome=running；库副本只读）。前一日（12-09）同档 18:10:18 派发、18:27:33 记 failed（turn 晚死：数据完成、新闻 / close / 推送缺），即席 C 失败面表 #1 的真实判例。
- **首跑实测（协调者 18:28 只读复核，`observe_first_run.py`）——C1 预测逐项命中**：

| 读数 | 首跑前（10:19 版） | 首跑后（18:25:43） | 判读 |
|---|---|---|---|
| `data/daily.log` | 不存在 | 1 行：`2026-12-10 18:25 用时 4 秒，完成：350 只 → 27 只通过，数据源 {'akshare': 1402}；今天要扫描 0 份跟踪` | 「完成」+ 退出成功 → 简报⑤按 prompt 判据报成功 |
| `run.json` `generated_at` | 2026-12-10 10:19 | 2026-12-10 18:25 | 已刷新，`as_of`=当日 |
| passed 行 `replay` | None 27/27 | **None 27/27** | 回放层仍全空 |
| passed 行 `holding` | False 27/27 | False 27/27 | 同上 |
| `data/out/stocks/*.json` 的 `price` | 空 27/27 | **空 27/27**；`replay.note` 含「取不到行情」27/27 | 行情层仍全空 |
| 入围数 / `recommend` | 27 / 10 | 27 / 10 | 信号清单不变（与「评分不经过行情层」一致） |

- 两点旁证：①stdout 行不带数据日期（只有运行时刻），prompt 简报⑤「已更新至输出所示数据日期」在这一形态下读不到日期——印证协调者派发前线索 C3；②暖缓存下「用时 4 秒」（上午全量 75 秒），估值缓存 20 小时 TTL 明晚才过期，明晚才是第一次真·全量重取。
- 18:10 档本轮 outcome 于 18:33 复核已记 **succeeded**（18:25 档同为 succeeded）。简报⑤原文在 cron 会话内，本会话不可读——按 prompt 判据（exit 0 → 「已更新」）推断报成功，属推测层；平台侧与工具侧两层「成功」是实测。
- 留痕：friction-log 已记一条（首案；改法=D1 待拍板）；queue 登记 Q-20261210-06。

## 十三、拍板与执行回填（2026-12-10 19:4x）

**拍板状态**：第九节 D1–D5 经提问未获回答（不是拒绝）。按本仓惯例执行——未答≠拒绝：不撞边界的按推荐先行并标**待追认**，撞边界的原地不动。**13.1–13.5 的改动只落工作树，未提交、未推送；13.6 的 cron prompt 变更已生效（生产）。**

| 拍板项 | 状态 | 说明 |
|---|---|---|
| D1 C1 处置 | **〔b〕已执行；〔a〕未执行** | 两项边界里用户先放行了 cron prompt（20:0x，见 13.6）；外部仓改动仍待放行；见 13.3 |
| D2 处置范围 | 已修，待追认 | Important 十条全修（I3 由并行场修）；Minor 15 条修、7 条登记不改、3 条属 prompt 面（m21 / m22 / m25，替换稿已备、随 D1 落） |
| D3 prompt 措辞 | **已执行** | 与 D1〔b〕合并成同一次 CronUpdate；见 13.6 |
| D4 EXP 卡勘正 | 已改，待追认 | 卡仍未提交，原地改，不涉 amend |
| D5 提交与推送 | 未动 | 点名才提交；main 仍领先 origin 4 笔 |
| D6 外部仓落在 `tools/` 下 | **未处置，待拍板** | 收尾回归新发现，见 13.5；提案件已备 |

### 13.1 修复波（五组，每组带变异验证）

| 组 | 文件 | 改动 | 验证 |
|---|---|---|---|
| A 护栏自检 | `tools/review-infra/guard_selftest.py`、`tests/test_review_infra.py`、`tools/review-infra/README.md` | 探针地址改保留段（IP 取 RFC 5737 TEST-NET、域名取 RFC 2606 `.invalid`，直连探针 2 秒超时）；m12 缺席模拟真实性探针，另补阳性一发（UNIX 域 connect 交给内核）；m15 README；探针保留段源码锁 | 变异 2 发全灭，对照 PASS（八类拦截面全留痕）；源码锁对 HEAD 版自检实跑即红、变异 3 发全灭 |
| B EXP 卡 | `wiki/explorations/EXP-20261123-01-…md` | I6 双确认序列改写（第二要素=skip 定价）；I7 补 12-07=363.0bp 与走阔方向；I9 两处标 [待验证]（含年份冲突注记）；m23 黄金读数还原两口径；m19 frontmatter bump | `rebuild-index` 三索引 changed=false |
| C 健康检查 | `system/scripts/check_commit_health.py`、`tests/test_check_commit_health.py` | I4 解释器转发链补锁（桩记录 + 真链路包装脚本）；m8 校验改看 stdout 标记（`/usr/bin/true` 不再算合格）；m10 摘要只取 stdout 尾行；m11 报告头锁；m14 候选顺序锁；m9 docstring | 测试 16→21；变异 6 发全灭；真实仓缺省档 `--base HEAD~1` 绿 |
| D 导出器 | `tools/daily-watch/scripts/export_hub_market.py`、`tests/test_export_hub_market.py` | I1 导出落点固定为 reader 读取点（旧工作区打一行 Note）；I2 注释改事实（池内最大合法相邻比 1.5797，2.5 是经验余量）+ 新增 `SERIES_BREAK_NOTE`；m1 `generated_at` 兜底链「最大行情日 > 快照抓取时刻 > 导出时刻」；m3 CLI 坏快照一行可读错误 + exit 1 | 测试 38→41；变异 4 发全灭；真实仓对拍 79 行逐字段零差异 |
| E 文档与 CHANGELOG | `system/skills/daily-watch.md`、`INSTALL-FOR-AI.md`、`hub-ui/app/page.tsx`、`tools/daily-watch/README.md`、`CHANGELOG.md`、r2 报告 | I5 skill 补四条行为约束；I8 安装文档按「有没有挂收盘档」分两种；I10 信号页 UI 串改条件式表述（`dist` 已重建）；m20 / m16 / m17 / m18；8e3ff72 条目勘注 | `page.tsx` 新串在 `dist` 命中、旧串 0 命中（阳性对照=新串命中） |

- **全量回归**：`pytest tests` **1705 passed / 11 skipped**（定稿基线 1682 + 修复波 8 + D1〔b〕预备件 14 + 源码锁 1）；ruff 对本仓文件全净；hub-ui `tsc --noEmit` / `lint` / `build` 全绿。
- **hub-ui 集成测试 16 发里 15 过、1 未跑**：Vite 命令锁被在跑的预览服务（PID 23599，占 3000 端口）持有，属环境原因；没有去杀这个进程。
- **登记不改的 7 条**：m2（epoch→1969 兜底）、m4（模块级 reconfigure）、m5（TS 契约测试的源码正则）、m6（reader 不消费的顶层留痕字段）、m7（XAUUSD=X 快照价 vs bar 收盘）、m13（finally 还原无消费方）、m24（术语三处，留 12-15 复审预注册）。

### 13.2 协调者外联事故与修根

**事实**：A 组做变异验证时，清单里有一发「恒豁免」（把 `_exempt_unix` 改成恒 True，护栏 connect / connect_ex / sendto 三面整体不再检查）。当时自检的直连探针是真实公网地址——`connect 93.184.216.34:80`（无超时）、`connect_ex 223.5.5.5:53`、`sendto 223.5.5.5:53 (UDP)`。自检发起了真实 TCP 连接尝试，跑到 120 秒超时被我中止。**确定**：首个直连探针必然执行；其后两发是否走到无留存输出可证（被中止进程的 stdout 未落盘）。事后核查无残留进程。

**影响面（代码直读核对，`guard/sitecustomize.py`）**：解析器五面不经 `_exempt_unix`、照常先拦后发——探针里的生产域名 `push2.eastmoney.com` 的 DNS 查询没有发出，东财域封禁面未被触碰。被连的两个地址是 example.com 与公共 DNS，不在本仓数据源面。

**与第二节的关系**：第二节「B 沙箱 187 行全部为 selftest 自带探针主机、真实外联 0 行」说的是席位 B 的沙箱（护栏完好、全部被拦），仍成立；这起事故出在协调者自己的变异沙箱，护栏已被变异放倒、豁免路径不写 `nonet.log`，不在这 187 行里。

**根因**：①探针选了真实主机，只想「护栏正常时会被拦」，没想「护栏坏了时会真连」——而后者恰是自检要抓的形态；②变异清单没有排除「让护栏整体失效」这一类，拿护栏保护的对象（禁网）去验证护栏本身；③探针常量无机械约束。

**修根**：①探针改保留段 + 2 秒超时（护栏失守时也打不到真实主机，且快速失败）；②补源码锁（代码串里的 IP 须在 RFC 5737 段、`HOST_*` 须 `.invalid`、不含生产域名；对 HEAD 版自检实跑即红）；③变异清单剔除该类，README 已知坑写明不跑。friction-log 已留痕。**保留一句**：保留段探针在护栏失守时仍会「尝试」外发（打到不可路由地址），「不跑让护栏整体失效的变异」这条纪律不因探针改保留段而放松。

### 13.3 D1 预备件（只备未执行）

处置窗口=明晚 18:10 前。预备件目录 `/tmp/coordinator-20261210-r3/d1-materials/`（易失；`README.md` 即执行手册，每步带验证与回退）。

| 件 | 内容 | 已验证 |
|---|---|---|
| 核验脚本（已落本仓工作树，CHANGELOG 与 README 脚本表已登记） | `tools/daily-watch/scripts/check_value_reversion_run.py`：只读 `run.json`，stdout 一行 JSON。告警（exit 1）=`not_refreshed`（`generated_at` 非当日）、`replay_all_empty`（通过行 replay 全 null）；记数（exit 0）=`replay_part_empty`、`no_finalists`；exit 2=核验不了 | 测试 14 发；变异 13 发全灭；真实 18:25 那份结果判 `replay_all_empty`（27/27，exit 1），副本填上 replay 即放行、改 `generated_at` 为昨日只多 `not_refreshed` |
| 外部仓补丁 | `external_patch.py`：代码 `:233` / `:237` 改新名 + docstring `:6` 自洽；缺省只演算，`--apply` 才写；基线钉 HEAD `ff764a1` / 文件 sha `fa9fd148…` | dry-run 五项基线 OK、diff 恰 3 行；外部仓文件未动 |
| prompt 替换稿 | `d1_prompt_replace.py`：六处替换（E1 m22、E2 m21、E3 长跑 caveat、E4 机械核验 + m25、E5 硬边界措辞、E6 简报⑤），各须恰命中 1 次 | 5774 → 6316 字符、换行数不变、diff 恰 6 行；逆替换逐字节对回原文；对已替换稿再跑=中止不写 |
| skill 行同步稿 | `system/skills/daily-watch.md:142` 四处（S1–S4），与 prompt 同一次落 | 四个旧串在现行文件各恰 1 命中（行号 142） |

**看不住的两处（已写进脚本 docstring，由 prompt 兜）**：跟踪清单腿失败只在工具 stdout（`run_daily` 退出码不含这条腿）→ E4「输出含『跟踪清单没写成』也告警」；外部源已坏但缓存未过期时读到旧价 → 要等缓存过期才显形。**工具自己已有的兜底不重复**：全股票池第一步一只数据都没取到 → `run()` 抛错 → exit 1（`avr/pipeline.py:258-260`）。

**未验证**：修法 (a) 的真实取数（禁网）——以修后首跑为准。

### 13.4 收尾核对

- **残留扫描**全部带阳性对照、零命中：`daily --schedule` 只剩禁止 / 条件式表述（安装文档、skill、README、UI 与 `dist`）；量级守卫上界「1.25」、跳过数「约 70 发」、自检探针真实地址均已清（后者有源码锁）。
- **账本**：`run_archive.py verify` 全部干净——修复波没有动已入账产物，无需 amend。
- **协调者的一处手滑（已当场改回）**：给 `tests/test_review_infra.py` 插新用例时把下一个用例的 `def` 行吞掉了（两个用例被嫁接成一个）；回读发现后补回，10 发全过。

### 13.5 收尾回归新发现：外部仓落在 `tools/` 下（D6，未处置）

**事实一（确定性）**：仓内没有任何 pytest 配置件（只有 `tests/conftest.py`），不带路径的 `pytest` 会递归进 gitignored 的 `tools/value-reversion/tests/`（12 个测试文件）。我收尾时跑了一次不带路径的全量回归，**执行了外部仓的 171 发测试**——违反了「外部工具只读、不执行其任何代码」的约束，是我的失误。事后核对：外部仓工作树干净、目标文件 sha 未变（`fa9fd148…`）、运行开始后无任何文件被改动、`data/out` 仍是 18:25 那份；全程在禁网护栏下（零联网）；无 launchd 残留。上一轮（带 `tests` 路径）1690，这一轮 1876=1705+171。

**事实二（间歇）**：主检出里 `ruff check system tools tests` 会把外部仓的 47 个 python 文件算进来并报它自己的 5 处错（F841 / E741 / E731 / F401×2），且不稳定——同一命令 48 次实测：`--no-cache -n 1` 十次全绿，其余 38 次 31 报错 7 绿；期间外部仓无文件变动。机制未证（疑为并行遍历下嵌套 git 仓的 gitignore 判定竞态），现象是实测。

**不受影响的路径**：CI（`python -m pytest tests -v`、干净检出的 `ruff check system tools tests`）与逐提交健康检查（独立工作树）都用显式路径、看不到这个目录。受影响的是任何人在主检出或叠了这个目录的评审沙箱里直接跑裸命令。

**为何评审阶段没抓到**：三席与健康检查跑的都是显式路径 / 独立工作树；席位任务书的禁令写的是「不执行其代码」，没有覆盖「裸 pytest 会替你执行」这一形态。同族=护栏覆盖面限制类（工具拦不到的要靠任务书另行禁止，2026-12-07 评审 A-I4）。

**建议（提案件已备，未落仓）**：根级 `pytest.ini`（`testpaths = tests` + `norecursedirs` 排除该目录）+ 根级 `ruff.toml`（`extend-exclude`）。两件都是新配置件、动的是全仓工具行为，留你拍板；`ruff.toml` 落仓前须验证与 `tools/daily-watch`、`tools/podcast` 两处既有分层配置的交互（验证步骤写在提案件头注释里，`d1-materials/d6/`）。在此之前：全量回归一律 `pytest tests`，ruff 一律带 `--exclude tools/value-reversion` 或显式文件清单。

### 13.6 D1〔b〕+ D3 执行回填（20:0x，用户放行）

用户原话：「18:10 prompt 的 CronUpdate（生产 cron 变更，且每晚 18:10 才跑，等得起）。修改」——**只放行 cron prompt 这一项**；外部仓改名（D1〔a〕）不在其中，继续未动（外部仓工作树干净、目标文件 sha 仍 `fa9fd148…`）。

| 步 | 结果 |
|---|---|
| 执行前核对 | 当前 prompt 与 12-10 10:42 导出件逐字节一致（sha `db96a75d…`，期间无人改过）；替换稿六处各恰命中 1 次、逆替换逐字节对回原文；新旧稿同为 34 行、无尾换行、无 CR / 异常行分隔符，有差异的行恰为 1 / 22 / 27 / 28 / 30 / 34 |
| 写入前收紧两处 | ①E3「放后台执行」原稿没有限定条件——改成仅年报季后长跑那种情况放后台，并加「不要没等结果就收尾」（防会话把 5 分钟的常规跑也放后台、或没等结果就收尾）；②E1 第 6 条归属由「WebSearch 补新闻」补全为「日报脚本拉行情 + WebSearch 补新闻」（日报骨架脚本本身要拉行情） |
| CronUpdate | `automation-1e7fca91-567c-4e93-ad06-7a96a591b72d`，只换 prompt；5774 → 6414 字符 |
| 回读核验 | `automation_prompt.py verify` rc 0（逐字节一致、标题一致）；再导出一件与替换稿 `cmp` 一致（sha `044a7f83…`）；标题 / cron `10 18 * * *` / enabled / recurring / 运行计数 38 均未动；下次运行=12-11 18:10 |
| skill 同步 | `system/skills/daily-watch.md:142` 四处（S1–S4）与 prompt 同波落，逆替换逐字节对回原文；已跟踪面里镜像这些措辞的只有这一行（`git grep`） |
| 双登记 | CHANGELOG：D1(b) 条目重写为「核验 + 接线」并显式记 cron 行为变更，另两条既有条目与白天那条接线记录补勘注；queue：Q-20261210-06 行追加进展；friction-log：首案条补「进展」一行；README 脚本表「待放行」→ 已接线 |
| 回归 | `pytest tests` 1705 passed / 11 skipped；ruff（排除外部仓）净；旧表述残留扫描零命中（阳性对照有命中） |

**生效后的行为**：自 12-11 起，第 7 条 exit 0 后先跑核验脚本。外部仓未修前，每晚简报⑤会写「已更新但行情 / 回放层空」——**这是如实告警，不是新故障**；告警消失=外部仓改名已放行并修好，或上游修好。D1〔a〕未放行前，详情层继续空。

**未验证**：新 prompt 的首次真跑（12-11 18:10）——核验脚本在 cron 会话里的输出能否如预期转引进简报⑤，以首跑简报为准。


### 13.7 D1〔a〕执行回填（2026-12-11 05:5x，用户放行）

用户原话：「D1 的外部仓两行改名，可以根据实际需要修改。另外我们已经有数据源，可以不使用akshare吧？价值回归工具可以纳入到本项目来一起管理」——放行外部仓改名；同条消息另指两项方向（本节末）。

| 步 | 结果 |
|---|---|
| 执行前核对 | 工作树与外部仓状态同 12-10 收尾时一致（外部仓 HEAD `ff764a1`、工作树干净、目标文件 sha `fa9fd148…`）；`external_patch.py` dry-run 基线五项全 OK、diff 恰 3 行 |
| 落笔 | `--apply`：`avr/sources/akshare_source.py` 代码 `:233` / `:237` + docstring `:6` 改新名；sha `fa9fd148…` → `68f1fd40…`；`git diff --stat` = 1 file changed, 3 insertions(+), 3 deletions(-)；外部仓不提交，上游修好后 `git -C tools/value-reversion checkout -- avr/sources/akshare_source.py` 丢弃 |
| 核验 | 重跑补丁被幂等护栏拦下（「基线不符……未写入任何文件」，rc 3）；旧名 `stock_zh_a_daily` / `stock_hk_daily` 零命中（阳性对照：新名 `_hist_sina` 3 处）；全程护栏下执行，`nonet.log` 不存在 |
| 一处小磕绊 | 预备件脚本把 `--apply` 写成了带值参数（`action="store"`）——首次调用是 argparse 用法报错（rc 2、未写入，sha 复核未变），带值重跑成功。预备件自身的瑕疵，不影响落笔结果 |
| 登记 | CHANGELOG（D1(b) 条末 + 另两条勘注）、queue Q-20261210-06、friction-log、active-context、记忆 |

**未验证**：真实取数（评审会话禁网）——以 12-11 18:10 档首跑为准：`check_value_reversion_run.py` 应 `replay_empty: 0`、无 `replay_all_empty`。

**同条消息的两项新方向（方案另出、待拍板）**：①不用 akshare、改用本仓数据源；②价值回归工具纳入本仓一起管理。初查事实：

- akshare 在该工具里只出现在 `avr/sources/akshare_source.py` 一个文件（267 行），且只是 HTTP 客户端壳——五类数据各对应一个网站：股票池=中证指数官网成分股表（沪深300 + 港股通50 = 350 只）；估值历史=百度股市通 PB / PE-TTM（约 10 年、约每周一个点，用于「自身历史分位 ≤ 10%」）；日线=新浪前复权（A 股 11 年 / 港股）；年报=东财 datacenter（A 股三张年报 / 港股）；行业=巨潮（A）/ 东财（港股），周期股与排除行业靠行业名关键词匹配。
- 工具有数据源插件链：`avr/sources/TEMPLATE.py` + `config/settings.yaml` 的 `sources` 顺序（现为 `[csv, akshare]`），逐个能力「取不到自动换下一个」，`run.json` 的 `sources_used` 记各源命中数；另带 `tushare_source.py`（A 股逐日估值与行情、要 token、默认不启用）与 `csv_source.py`。
- 本仓上游 v1.0.0 的设计是「代码不复制进 Hub」：`install.sh` 克隆独立仓到 `tools/value-reversion/`、`.gitignore` 忽略、`upgrade_workspace.py` 排除；纳入本仓=对上游设计的有意分叉（需处理嵌套仓、它自带的 AGENTS / CLAUDE / CI / 安装脚本、独立 venv）。许可证：工具 MIT（Benboerba620）、本仓 MIT（Yibo），无障碍。


### 13.8 fork 管理 + 两处修复 + 检测补刀 + D6 执行回填（2026-12-11 午后，用户拍板并批准方案）

用户两条原话：「价值回归工具暂时按上游设计独立纳入tools，如何进行管理？fork？」「价值回归工具保持独立+fork管理，去akshare插件意义大不大？」——工具保持独立、改 fork 管理；去 akshare 插件经评估本轮不做（akshare 在该工具里只是五类数据的 HTTP 壳，港股估值 / A 股行业两类本仓没有等价源，做完也删不掉）；方案（fork 分支 + 两处修复 + 核验补「某市场整层没数据」+ D6）经计划批准。远程改名 / 建分支 / 本地提交已放行；**建 fork 与推送、CronUpdate、提 PR、本仓提交推送均未放行，待点名**。

| 项 | 结果 |
|---|---|
| ① 核实「港股年报整层失败」 | **现行未坏、潜伏断层**。12-10 那份 run.json 里港股 3 只入围带回了回放数据、被挡下的港股行摘要里是真数字；年报缓存 350 份的 `saved_at` 全是 2026-12-06（上游快照带进来的），且工具对年报缓存的有效期是「存到下一份年报该出为止」——重装或明年 4 月底年报季后才显形。**读码推断只对了一半**：除列名改中文外，装机 akshare 1.20.76 的 `stock_financial_hk_report_em` 参数名也换了一套（`stock / symbol / indicator` → `symbol / indicator / period`），工具的旧调用在参数绑定处就 `TypeError`（friction-log 12-11 条） |
| akshare 接口离线审计 | 工具用到 11 个函数 / 7 类，逐个核签名绑定与解析读取的列名（读装机源码，不联网）：对不上的只有日线改名与港股年报两类；股票池 / 估值（A、港）/ A 股年报三张表 / 港股公司资料 / 巨潮行业 5 类对得上。改名后的两个新浪日线接口输出列仍是英文 `date / open / high / low / close` |
| ② 工具仓（fork 管理） | 远程 `origin` 改名 `upstream`（推送地址置 `DISABLED`）、新增 `origin` = `afanty2021/visual-stock`（只加地址）；`main` 保持 = 上游 `ff764a1`；新建并检出 `hub`，三笔本地提交：`8e9971e` 日线改名（上午的三行原样成笔）/ `3681650` 港股年报兼容（`_hk_report()` 按签名参数名认新旧两套调用、`_hk_items()` 中文列名改回英文；测试 +1，新旧两套各取一遍）/ `c19919a` akshare 钉 `==1.20.76`。工作树干净，`git log main..hub` 恰三笔 |
| 工具仓验证 | 自带测试 171 → 172 发全绿、`./avr.sh check` 过、变异 7 发全灭，全程护栏下零联网。`.venv` 里没装 pytest（`requirements-dev.txt` 列了没装）：不联网装包，写了个启动器用工具 `.venv` 的解释器、把 conda 环境的 pytest 追加到搜索路径末尾借用（pandas 3.1.2 / akshare 1.20.76 仍取自工具 `.venv`，启动器内断言） |
| ③ 本仓核验脚本 | 新告警键 `market_data_missing`，三处判定：被某一步成片挡下（标记 + 只数门槛）、单市场入围股回放全空、股票池层整市场缺席——后两处是读工具源码时发现并补的同族形态（`build_universe` 对某个指数取不到只记一行日志照常跑完）。测试 14 → 38 发；变异 47 发全灭（存活 1 发 = 函数内冗余排序，已删）。真实 12-10 那份实测：只报 `replay_all_empty`，明细三格与真实漏斗逐数对上。细节见 CHANGELOG「价值回归运行结果核验补『某个市场整层没数据』」条 |
| ④ D6 | 根级 `pytest.ini`（只设 `testpaths = tests`）+ `ruff.toml`（只设 `extend-exclude`）。A/B：`pytest tests` 前后同为 1740 收集 / 1729 passed / 11 skipped；裸 `pytest` 1911 → 1740；ruff 20 次里 15 红 → 全绿；两个子项目仍走各自 `pyproject.toml`。两处对 13.5 的更正：ruff 算进外部仓是常态不是间歇（ruff 0.15.11 复测）；`norecursedirs` 未采用 |
| 文档与登记 | `INSTALL-FOR-AI.md` Step 6.5（本工作区 = fork 的 `hub` 分支、升级 = fetch upstream + merge、点名才做）、`.gitignore` 注释、`tools/daily-watch/README.md` 脚本行、CHANGELOG 三条 + 一条勘注、queue、friction-log（三条）、active-context、记忆 |
| 量具小坑（一次性） | D6 验证子目录行为时，护栏带的 `--cwd 仓根` 把子目录里的 `cd` 覆盖回了仓根，三个子目录都打印出仓根的测试名——量具问题不是配置问题，改成按子目录传 `--cwd` 后重测。另：启动器路径手滑少写 `lib/python3.11/`、几处断言手误，均落笔后回读 / 首跑即抓出 |

**未验证**：①~~两处修复的真实取数~~——**已解除（12-11 18:47 手动补跑验证）**：`replay_empty: 0`、核验 `ok=true` 无告警、26 只入围全带回放、港股恢复入围。过程有插曲：18:10 档第 7 环节与两次手动补跑均崩死于 mini_racer（akshare 新浪接口每次新建 V8 实例、高内存水位下 macOS 地址池预留失败，详见 friction-log 同日条），修=`606ef38`（fork hub 第 4 笔：MiniRacer 惰性单例）后全流程通过。②港股年报走的是新版东财接口，科目名与金额单位是否与旧接口一致，离线无法确认——需要联网探测一只（等点名；今年缓存未过期，明年 4 月年报季前做）。③~~`market_data_missing` 在 18:10 简报里的转引~~——**已解除（12-11 18:17 用户点名 CronUpdate）**：prompt 判定段插「含 market_data_missing → 写『某市场数据整层缺失』」（6414→6473 字符 verify 过），skill 行同波同步；下一交易日 18:10 起生效（当日档跑的是触发时旧 prompt）。

**仍待点名**：~~CronUpdate~~（已执行 18:17）/ ~~`gh repo fork` + `git push -u origin main hub`~~（已执行 18:2x：afanty2021/visual-stock 建成、main+hub 已推、ls-remote 对拍一致）/ 两处修复是否提 PR 给上游 / 本仓提交与推送（D5）。
