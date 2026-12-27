# AI Workspace Instructions

这个 repo 是一个 all-in-one AI 研究工作系统，包含七大能力。Claude Code 进入本目录后，先读本文件，再读 `workspace/workspace-config.md`。

本文件与 `AGENTS.md` 保持**同一套工作协议**。两者内容应当同源，改一个就同步另一个。研究对象、状态和 ID 统一遵循 `system/integrations/object-model.md`。

## 工作方式

- 默认使用中文。
- 事实、推测、待验证必须分开。
- 优先使用本地文件。
- 删除、覆盖、发布、推送前必须确认。
- conda 环境跑 Python 一律先把脚本落到文件（如 `/tmp/x.py`）再 `conda run ... python /tmp/x.py`，禁止 heredoc / 管道直喂（`python -`、`python /dev/stdin`）——conda run 缺省不透传 stdin，脚本一个字节没执行也退出 0，验证会假绿。
- 会话 shell 是 zsh：**未加引号的标量变量不分词**——把多步命令串、路径清单、参数列表塞进变量再展开，会静默变成单个命令名或只跑第一段（12-05 路径清单、12-07 整条包装命令两案同根因）。多步骤/组合命令一律落 `.sh` 文件用 `bash` 跑（或逐条直接执行）；确要展开清单用数组 + `"${list[@]}"`。（2026-12-07 评审 D4 用户拍板修根，Q-20261207-02）**单行同样中招的第 3 形态**：双引号内 `"$rev:path"` 冒号后紧跟修饰符字母即被吞——实测 `t`/`h`/`r`/`e`/`l`/`u`/`c`/`q`/`a` 与大写 `A`/`P`/`Q` 共 12 个字母开头静默变形（`git show "$rev:tests/x.py"` 展开成 `81b160cests/x.py`，管道末端计数假 0）；`s` 开头直接 bad substitution；`rev:path` 一律写 `"${rev}:path"`（修法覆盖全字母）。（2026-12-26 r7 核查首案，用户拍板补条；2026-12-27 r8 M-12 协调者 52 字母全量实测补全清单）

## 核心路由

先读 `workspace/workspace-config.md`。非简单任务按其中"三条简单规则"执行。

路径约定：本文件和各 skill 中的 `wiki/` 是默认示例。若 `workspace-config.md` 的 `wiki_root` 不是 `./wiki`，所有 wiki 读写都以配置值为根目录，不要同时写入本地 `wiki/`。

| 场景 | 先读 | 主要写入 |
|---|---|---|
| 开始工作 | `workspace/workspace-config.md` | 按任务决定 |
| 继续上下文 | `workspace/meta/active-context.md` | `workspace/meta/active-context.md` |
| 查看当前待办 | `system/skills/workspace-status.md` + `workspace/review-queue.md` | 只读汇总，不修改判断 |
| 升级工作区 | `system/skills/upgrade-workspace.md` | 先预览，确认后只更新受管文件 |
| 摄入材料 | `wiki/_schema.md` + `system/integrations/personal-wiki.md`；笔记走 `system/skills/first-ingest.md` 并自动打标签，PDF 走 `system/skills/pdf-ingest.md` | `wiki/` |
| 首次股票研究 | `system/skills/first-research.md` + `workspace/research-profile.md` | `output/research/` + 研究偏好 v0.1 |
| 后续研究 | `workspace/research-profile.md` + `system/skills/research.md` + 两个知识索引；结束走 `system/skills/research-closeout.md` | `output/research/` → 知识与假设分流 |
| 开始研究 / 扫描本地知识 | `research_preflight.py` + `system/skills/research.md` | 一次加载 Rule / Pattern / Exploration，并扫描 Entity / Concept / Source |
| 知识复盘 / 提炼 / 加载规则 | `system/skills/knowledge-lifecycle.md` + `knowledge_lifecycle.py` | exploration 验证 → pattern → rule；按场景选择性加载 |
| 快速筛选 | `system/skills/screen.md` | `output/screen/` |
| 大师面板（个股多视角评分） | `system/skills/masters.md` | `output/masters/` |
| 播客摄入 | `system/skills/podcast.md` | `wiki/sources/` + `wiki/raw/podcasts/` + `output/pod2wiki/` |
| AI 一线日报 | `system/skills/ai-signal.md`（接线见 `system/integrations/ai-signal.md`） | `output/ai-signal/` |
| 日报监控 | `system/skills/daily-watch.md`（接线细节见 `system/integrations/daily-watchlist.md`） | `output/daily-watch/` + `data/`（持久化钩子）+ `evidence/` + 假设引用 |
| 管理股票池 | `system/skills/daily-watch-import.md` | `config/daily-watchlist-watchlist.md` |
| 假设操作 | `system/skills/daily-watch-ht.md` | `hypothesis/` + `portfolio/` |
| 假设复盘 | `system/skills/hypothesis-review.md` + 相关研究和日报 | `hypothesis/` → 确认后更新 `wiki/explorations/` |
| 处理待确认项 | `workspace/review-queue.md` | 执行后更新队列状态 |
| 生成输出 | `workspace/meta/active-context.md` + 相关 wiki 文件 | `output/` |
| 遇到摩擦 | 相关文件 | `workspace/meta/friction-log.md` |

## 七大能力

| 能力 | 说明 | Skill 文件 | 需要 API? |
|---|---|---|---|
| wiki | 知识库（基座核心） | `system/integrations/personal-wiki.md` | 否 |
| research | 研究闭环 | `system/skills/research.md` | 否（websearch） |
| screen | 快速筛选 | `system/skills/screen.md` | 可选（外部 Longbridge Skill / tushare / FMP） |
| hypothesis | 假设追踪 | `system/integrations/hypothesis-tracker.md` | 否 |
| podcast | 播客/博客摄入 | `system/skills/podcast.md` | 当前 Agent 无需独立 Key；后台摘要需 Key |
| daily-watch | 日报监控 | `system/skills/daily-watch.md` | 可选（tushare / FMP） |
| masters | 大师面板（个股多视角评分） | `system/skills/masters.md` | 否（mootdx 补拉可选） |

工具代码在 `tools/` 目录下。首次使用时 agent 检查依赖，缺什么用 `python3 -m pip install ...` 安装；如果环境只有 `python`，再替换成 `python -m pip ...`。工作区根目录有 `.venv/`（一键安装脚本建的独立 Python 环境）时，所有 `python3` 命令换成 `.venv/bin/python`（Windows：`.venv\Scripts\python.exe`），依赖也装进它。

## 状态与确认

- Markdown frontmatter 是研究、假设和证据“当前状态”的唯一来源；正文只保存分析与历史。
- `config/daily-watchlist-watchlist.md` 是日报执行股票池的唯一来源；`workspace/monitoring/` 只是用户看板。
- 旧工作区如果已有 `daily-watchlist-reports/`、`monitoring/` 或 `_archive/`，继续读取原位置，不自动搬动用户文件；新工作区分别使用 `output/daily-watch/`、`workspace/monitoring/` 和 `workspace/archive/`。
- wiki 沉淀、假设状态调整、股票池新增、研究偏好固化等需要确认的动作，先追加到 `workspace/review-queue.md`，不能只留在对话里。
- **cron 行为变更双登记（Q-20261125-09 硬规则）**：`CronCreate` / `CronUpdate` 改了任务行为（prompt 判据、payload、档位语义、自检口径）→ 同一会话内补 ① CHANGELOG 条目 + ② `workspace/review-queue.md` 登记（新条目或既有条目改状态）。cron prompt 无可解析工件，`tests/test_changelog_freshness.py` 按设计只盯 tools/ 与 system/ 的非 md 改动——cron 与纯文档变更是它声明的盲区，靠本条人工兜底（首案=11-24 盘前自检 d 项改 cron+skill 零 CHANGELOG，r4 补记）。只改日程（cron 表达式/延迟）不改行为的不在此列。
- **cron 档位纪律：对账/状态汇总类一致性任务不默认堆 thinking（Q-20261209-05，2026-12-09 拍板）**：`CronCreate` / `CronUpdate` 新建或改档**对账 / ledger 复核 / 状态汇总类长上下文一致性任务**时，模型与 reasoning 档位默认选非 thinking 或低档，不默认顶配——依据 LEAPS 基准（Princeton PLI + Jane Street，2026-10，30 模型实测 thinking 版普遍劣于自家 base 版最多约 1 个标准差、生成预算 16K 后收益归零；摄入卡 `wiki/sources/2026-12-09-leaps-lclm-benchmark.md`）。边界三条：①只约束「状态一致性」型任务，读数计算/行情抓取/文本生成类档位不受此限；②依据目前为单基准证据、未在本仓真实任务复现，某任务实测 thinking 更优时可偏离本默认，但须在对应 queue 条目留痕（automation id + 实测依据）；③本条只定新建/改档默认值，不要求回头改既有档位，改既有 cron 仍走上一条双登记。
- **拆分提交后逐提交健康检查（Q-20261126-06 硬规则）**：事后按关注点拆分提交、或任何一次落多笔的批量提交后，**同一会话内必跑** `python3 system/scripts/check_commit_health.py`，逐笔确认 CHANGELOG freshness 与相关测试全绿再收工（`--full` 加跑全量、`--ruff` 加跑 lint）。背景：本仓契约要求代码与 CHANGELOG 条目同笔，事后拆分最易造成「提交声明与提交树不符」，同族第 3 次复发（2026-11-11 cf6bbf2、2026-11-12 8a6dd39、11-25 区间四笔红）后修根落此脚本。**拆笔判别法（2026-12-01 评审 ⑦b 拍板补）**：拆笔时逐笔自问「这笔 CHANGELOG 提到的每个文件改动都在这笔树上吗」——`git show --stat` 点名文件与本笔条目声明逐一对照，声明超前树/落后树=拆错笔（首案 ee68a35 条目声明超前树、卡改动实落 7 秒后的 7c343ed，同族第 4 案）。**对照到改动级、不止文件级（2026-12-01 复查 r2 补）**：条目里每条具体改动（某行 / 某句 / 某行目录树）都要在 `git show <sha> -- <file>` 的 hunk 里看得到——文件在笔内≠改动在笔内（第 5 案=0be43ad ⑥ 条目声称 README 补 `custom/.locks` 行，README 在笔内但 hunk 只有 crack 五行）。**重拆后重做改动级对照（2026-12-03 晚场评审 C-I1 拍板补）**：`reset --soft` 重拆后，提交信息须按新树重写并**重做**一遍改动级对照——首拆的对照结论随重拆作废（第 7 案=`951e43d` 信息声明「research-profile 迈威观察行同步」，该行四组内容勘误实随前一笔 `811b689` 落树；逐笔 `--full` 全绿抓不到——不被测试依赖的改动没有红绿信号，声明↔树错位不留中间态红）。族谱计数截至拆笔错笔族（第 7 案止）；共享生成产物被并行会话未提交状态污染类（2026-12-01 `a3b7afb`/`a243299`，机制确异）不入本族谱，见 friction-log 2026-12-01 条「rebuild-index 在主工作树跑会把并行会话未提交卡面吸进自己的提交」。**同波跨笔引用（2026-12-04 max 评审拍板补）**：条目可以声明落在同波另一笔的改动，但须写明落点（如「随 X 笔入库」）且该笔须在同一波内落地；没写落点、或落点笔最终没落地，仍按声明超前树计——首案=`62597d9` 条目「已在评审报告处置回填勘正」，报告实随 `8e3b5ac` 入库、条目首句写明「本波随处置回填入库」，计认可不计案。**相邻秒笔同样要写落点（2026-12-12 max 评审拍板补）**：条目引用落在同波相邻秒笔（同秒双笔的后一笔）的改动，同样须写明落点——同秒双笔无 CI/健康检查/测试信号、推送漏一笔也不报红，判别与跨秒笔同权。首案=`185ba6a` 条目「已在评审报告处置回填勘正」未写落点，其 CHANGELOG 面实随相邻秒笔 `d11ebe0` 落树（K1/C-M5，计案第 1 例；62597d9 为「写明落点」的认可示范不计案，族谱计数至此认可 1+计案 1）。**条目层落点义务不因提交信息层已写明而豁免（2026-12-25 r6 拍板补）**：本条主语是「条目」——提交信息写明落点不免除条目自身带落点词的义务。计案第 2/3 例=`1528fb2`「盘前档第零步扩两处」条（skill 第 5/6 项实随 `5c0a980`）与 `6c485df`「r5 修复波」条（①②⑤⑥⑦随 `5c0a980`、D7/D8 随 `1528fb2`），两条目落点词数 0、提交信息层落点齐全不豁免（2026-12-25 r6 I-7，勘注已随 r6 报告入库笔补记）；族谱计数至此认可 1+计案 3。**测试依赖的数据修复与代码、测试同笔（2026-12-03 晚场评审修复波补）**：真实仓冒烟类用例（读仓内活文件做断言，如 `test_real_repo_ledger_is_balanced`）所依赖的数据修复（如 profile 观察行归位）必须与代码、测试同一笔——按「代码 vs 文档」的文件类型切笔会把它拆散：代码笔树上该测试必红、最终 HEAD 却全绿（第 6 案=晚场评审修复波首拆，三笔未推送 `reset --soft` 重拆后逐笔全绿）；拆笔后**先逐笔单独跑 `--full` 再推**，别只验最终 HEAD。本条不改「改写历史须用户点名」——检查发现红笔优先在后续提交里修，不回写已成历史。
- **已入账产物修订 amend 两步+拍板包收尾机械步（2026-12-10 用户拍板；闸门=Q-20261207-02 I-10）**：凡动过运行账本已入账的产物（`output/daily-watch/**/*.md`、`evidence/**/*.md`、series 行等），改前 `python3 system/scripts/run_archive.py amend --run-id R --target P --reason …`、改后同命令加 `--done`；已推飞书的日报评估是否重推勘正版。**拍板包执行类会话（评审修复波、复盘/追认落地、closeout 等批量回填勘正类）收尾机械步：凡动过已入账产物，当场 amend + `run_archive.py verify`，`clean=False` 不收工**——同族 5 簇（11-09/11-12/11-18/12-04/12-10）后落：12-07 挂的盘前档 e 项 verify 闸门是**事后检出非当场拦截**（12-10 首个生产命中即抓出第 5 簇=联合复盘当日 07:2x 回填 7 张卡未走 amend、**同日 08:35 盘前档**抓出、当日补申报闭环，见 friction-log 12-10 条），本条把合规校验提前到改卡当场。
- **核查两条硬规则（Q-20261204-03，2026-12-04 拍板）**：① **零命中须自证**——凡结论依赖「不存在／零命中／已清零」的 grep 或扫描，命令必须带阳性对照（同一命令先命中一个已知存在的串）且不得用 `2>/dev/null` 吞报错；「全仓清零」类声明须覆盖 `data/` 等本地侧面。首案：本机 `grep` 实为 ugrep，多字节上下文 `-o` 模式报 `exceeds complexity limits`，报错被吞后空输出被当成「不存在」（2026-12-04 评审核实日报数字时踩中；与 2026-12-02 BSD grep -r 漏扫同族第 2 次，另见 friction-log「max 评审核查用 grep 静默假阴性」条）。会话里的 `grep` 是带 `--ignore-files` 的 ugrep 包装，自仓根递归时按 `.gitignore` **静默跳过 gitignored 本地侧**（`output/`、`data/`、queue、active-context 等且不报错）；`rg` 缺省同样认 `.gitignore`，`git grep` 缺省只搜已跟踪文件——**扫全仓或本地侧一律用 `/usr/bin/grep`**（或 Python 直读），阳性对照串须取已知落在本地侧的值。触发条件=递归起点在 `.gitignore` 所在目录或其上级（ugrep 只认递归途中遇到的 `.gitignore`）；以本地侧目录为起点时实测不跳过，但不得依赖。首案：2026-12-05 修复波收尾自仓根扫 R1 刚写入的「458.71」返回空，该串就在 `output/research/` 内，阳性对照串同样返回空才暴露（grep 静默漏扫族第 3 次，三案三个机制，另见 friction-log 2026-12-05「会话里的 `grep` 是带 `--ignore-files` 的 ugrep 包装」条；Q-20261205-07，2026-12-05 拍板）。② **引用按原文核对**——文档里引用条目标题、路径、SHA 一律按原文核对后再落笔（首案=拆笔判别法条曾写「见 friction-log『索引共享产物隔离提交坑』条」，该标题不存在）。
- 研究开始时必须先运行 `research_preflight.py --context ... --research-id ... --research-file ... --record`，加载命中的 `rule / pattern / exploration` 并扫描相关 `entity / concept / source`；打开命中页面全文后才联网。
- 研究报告必须记录 `preflight_id / knowledge_used / wiki_pages_loaded` 和 `Wiki check`；扫描失败可以人工降级，但不能静默跳过。
- 新建、复盘或改变知识状态后运行 `knowledge_lifecycle.py rebuild-index --apply`；三类 `_index.md` 是自动生成的加载路由，不手工堆证据。
- 用户说“看看现在该做什么”时，运行 `python system/scripts/workspace_status.py`（macOS/Linux 可用 `python3`）。

## active-context：断点续传

`workspace/meta/active-context.md` 是工作记忆，支撑"今天停、明天接"。只记最近 1-2 周仍有价值的上下文，单条一行。两条规则配套，**自动执行，不必询问用户**：

- **续接（开场自动读）**：用户开场出现"继续 / 接着 / 昨天 / 上次"等延续信号 → 第一动作就是读 `active-context.md`，顺着最新一条的「续接锚点」接上，不要让用户重新交代上下文。
- **断点（结束自动写）**：满足任一条件即在「最近对话延续」段追加一行——① 用户说"今天到此 / 先到这吧 / 明天继续 / 暂停 / 保存进度"；② 一段工作落盘、做出决策、或长对话自然收尾。

格式（一条一行）：

```markdown
- **YYYY-MM-DD：主题（状态）** -> 文件路径 + 一句话摘要 + 续接锚点
```

状态标签：`PAUSED` 半成品 / `DONE` 完成 / `决策` 决定。

**上限与自动清理（写断点时顺手做，不另外问用户）**：「最近对话延续」段有三道闸门——① **日期**：超过 14 天的条目整条剪到 `workspace/meta/active-context-archive-YYYY-MM.md`（不丢续接锚点）；② **条数**：剪完仍超 20 条时，最旧的几条一并归档；③ **行长**：单条正文超 1500 字节时，全文进归档、原地只留一行索引（标题 + 文件路径 + 存档指针）。第三道管的是前两道够不着的地方——一条写成小作文的条目既不老也不多，却能单独吃掉整个文件的预算。

写完断点跑一次脚本即可，不要手工搬运：

```bash
python3 system/scripts/prune_active_context.py           # dry-run，先看会剪什么
python3 system/scripts/prune_active_context.py --apply   # 确认后执行
```

脚本只动「最近对话延续」段；「当前关注」「待办」这类状态段需要人判断，一个字节都不碰。同日同主题用"改"不用"新增"，避免堆叠。

## 最小试跑（基座，零依赖）

用户可以直接说：

> 把 `inbox/first-note.md` 整理进 personal wiki。

Claude 应该创建一篇 `wiki/sources/YYYY-MM-DD-first-note.md`，并在 `workspace/meta/active-context.md` 记录本次试跑结果。这条链路只读写 markdown，不需要安装任何依赖。

## 数据源

配置在 `config/*.env` 中，配了才用，没配降级不报错。

| 数据源 | 市场 | env key | 费用 |
|--------|------|---------|------|
| Nasdaq | 美股基础行情 | 无 | 无 Key 自动降级源 |
| mootdx | A 股 + ETF 实时行情（主源）；财务快照（gpcw，148 期至 1988）；板块指数（880/881 段 `.TDX`，通达信自编口径）；交易所核心指数（上证指数/沪深300 等 8 个） | 无（`DISABLE_MOOTDX=1` 停用） | 无 Key，TCP 7709 直连通达信；装 `tools/daily-watch/requirements-mootdx.txt` 后自动使用 |
| 东方财富 / 腾讯 / 新浪 | A 股 + ETF 降级行情；东财/腾讯另覆盖港股个股（116 段 / hk 前缀，新浪未接）；港股指数 HSTECH keyless 双备份（腾讯 `hkHSTECH` / 新浪 `rt_hkHSTECH`，2026-11-09 实测与东财 124 收盘逐位一致；rt_hk 布局 open/昨收字段序与 A 股系列相反）；腾讯再覆盖美股个股（us 前缀，nasdaq 后的 keyless 备份；东财美股 105/106 段未实测未接）与场外基金净值（jj 前缀，`.OF` ticker 在 tushare-fund 断供时的轻量备份）；美股指数 ^GSPC/^DJI/^IXIC 备份（腾讯 `usINX`/`usDJI`/`usIXIC`，2026-11-11 接线，^GSPC/^DJI 对拍东财主源、^IXIC 对拍 Nasdaq 主源（COMP），收盘逐位一致）；A 股指数沪深300 裸码快照走东财 `1.000300` 主源（2026-11-12 接线，11-12 收盘 4043.93/-0.78% 对拍 mootdx 权威序列逐位一致；断连时腾讯/新浪 `sh000300` 双备份；裸码禁入个股解析器 _cn_quote_symbol——000001 在 SH=上证指数/SZ=平安银行歧义，指数只走显式映射表；权威时序仍走 mootdx 核心指数管道，persist 钩子停写裸码防影子序列）；中证转债 000832 指数走东财 `1.000832`（2026-12-16 接线 R20261216-02，实时映射表+cross_asset kline 回补双表同 secid；2026-12-25 起回补主源已迁中证官网 index-perf→腾讯 sh000832→东财链尾〔Q-20261225-02〕——mootdx/TDX 的 000832 是另一只指数〔12-16 实测 level ~1136 ≠ CSI 428〕禁入影子序列） | 无 | 无 Key 自动降级源，mootdx/tushare 未返回时依次尝试 |
| 集思录（jisilu webapi） | A 股转债市场估值聚合五序列（cb-price/premium/premium-band/parity/ytm-median，`update_cn_liquidity.py` cb 块，18:10 batch-liquidity 链内，2026-12-16 接线；`TLS 指纹挡 urllib/requests`，取数走 subprocess curl+退避重试） | 无（可选 `CB_JSL_COOKIE` 写 `config/jisilu.env`） | 无 Key；免登录仅前 30 条排行→防有偏闸门有效样本 <100 拒绝落盘；登录 cookie 解锁全市场中位数（2026-12-22 分诊：无效/过期 cookie 与游客逐字同响应——更新 cookie 后首落盘即验证） |
| Nasdaq 指数 API / 东财环球 / 新浪环球 / 腾讯环球 / CNBC / FRED / NY Fed markets API | 全球指数 + 宏观 + 韩股 + 外盘期货 + A股货币ETF折溢价（东财基金）（纳指 / 标普500 / 道指 / 费半 / 美十债 / 小型纳指连续 / 美元指数 / 伦敦金 / 伦铜 / WTI / 布伦特原油 / 恒生科技 / 海力士）；东财 push2his 另供跨资产历史日线回补、datacenter 另供国内 Shibor/社融时序及中国 10Y 国债收益率（RPTA_WEB_TREASURYYIELD，中债估值 EOD T+1，2026-11-13 接线） | 无 | 无 Key 映射制降级源，按 ticker 映射命中；^TNX 东财 `171.US10Y` 实时主源，断连三级降级：CNBC `US10Y`（Tradeweb 实时、美盘收盘对收盘口径，与东财水平差 <1bp）→ 新浪 `globalbd_usg10y`（只取水平不取涨跌，北京日切日变动与美盘真变动可反号）→ FRED `DGS10` T+1 官方序列（CNBC/新浪 `globalbd_` 债券族 2026-11-26 接线 Q-20261126-11，东财打桩断连实测 CNBC 接管 4.864/-3.8bp，生产首接管后补记日期）；NQ00Y 走东财 `103.NQ00Y` 主源+新浪 `hf_NQ` 备用（2026-11-26 接线，东财打桩断连实测接管，生产首接管后补记日期；腾讯无此合约映射）、HSTECH 走东财 124.HSTECH（2026-11-09 接线，断连时腾讯 `hkHSTECH` / 新浪 `rt_hkHSTECH` 备份）、^GSPC/^DJI 走东财 100.SPX/100.DJIA 主源（2026-11-11 接线，11-10 收盘对拍 AP/CNBC 逐位一致；断连时腾讯 `usINX`/`usDJI` 备份）、^IXIC 东财 `100.NDX` 备份（该码为 composite 非 NASDAQ-100）、海力士东财 `177.000660`（唯一 keyless KRX 源）、伦铜东财 `109.LCPT`（综合铜03；新浪环球 `hf_CAD` 同为 LME 3M）、COMEX 铜连续 HG00Y 东财 `101.HG00Y` 主源+新浪 `hf_HG` 备用（2026-11-12 接线，昨结 629¢/lb 对拍 COMEX 11-11 收盘一致；报价美分/磅，与伦铜联合算 COMEX-LME 价差=美国精炼铜关税交易退潮仪表）、WTI/布伦特原油东财 `102.CL00Y`/`112.B00Y` 主源+新浪 `hf_CL`/`hf_OIL` 备用+腾讯同码三重备份（2026-11-26 接线 Q-20261126-11，东财打桩断连实测新浪接管，生产首接管后补记日期；涨跌=现价−昨日结算价，周末快照回滚周五；东财 kline 历史回补同 secid，新浪期货日线因北京日切不入历史）、美元指数新浪 `DINIW`；腾讯环球 `hf_` 族代理新浪同名码（qt.gtimg 布局逐字段同位，field 1=涨跌幅不作锚、change 自算；老 nf_ 族已下线；`hf_NQ`/`DINIW` 不代理）；push2his 限流=端点级为主（2026-12-07 D5-c 勘正：12-06 批量 push2his 连续 RemoteDisconnected 的同一时段，东财快照/基金端点照常返回——非 IP 级一刀切），批量回补仍须节流（update_cross_asset_history 内置）；**票级历史主源九票链**（Q-20261225-02，2026-12-25 接线；`HISTORY_SOURCE_CHAINS` 链式路由：失败/空返回沿链降级留痕，浅返回〔首行晚于窗起〕=腾讯/中证腿弃浅降级、Nasdaq/新浪/FRED 全窗源接受写入〔2026-12-26 M1：窗起至首行间无该源数据=假日/幻影日期非截断〕，东财主源仅 5 票 NQ00Y/DX-Y.NYB/HG=F/CL=F/BZ=F、其余退各链尾兜底）：^SOX/^IXIC→Nasdaq 官方 historical（东财 251.SOX 深度受限 2026-07 起 89 行=降级路径；^IXIC 中段腾讯 usIXIC）、^GSPC/^DJI/HSTECH→腾讯 ifzq、^TNX→FRED DGS10、000832→中证官网 index-perf→腾讯 sh000832、HG00Y/XAUUSD=X→`新浪全球期货日线`（与 `hf_XAU` 快照同源族同日切口径，XAU 无东财降级；明细=DATA-SOURCES.md「票级历史主源覆盖」段）；**NY Fed ON RRP 每日用量**（`us-rrp-daily`：主源 NY Fed `markets API` 官方桌面操作一手数据、备份 FRED `RRPONTSYD`，2026-11-22 接线双源 11-20 对拍逐位一致，18:25 独立档 cron；两房 P&I 付息窗口每月 15-25 日由日报跨资产段自动标注）；**HY OAS 信用利差**（`us-hy-oas`：FRED `BAMLH0A0HYM2`，% ×100 存 bp，Q-20261123-04 接线 18:25 同档、失败降级只告警；11-19=352.0bp 与 11-22 衰退判定对拍逐位一致；科技回补三灯清单 1c 否决腿）；**达摩达兰标普500隐含 ERP**（`us-erp-monthly`：`Damodaran 官方 ERPbymonth.xlsx` 月度整本拉取（`update_damodaran_erp.py`，Q-20261123-05 接线 18:25 同档 batch-damodaran-erp 账本；他本人每月初更新、本档每日幂等拉自动捕获；日报宏观段 `{ERP_SECTION}` 自动渲染读数+历史分位；要价温度计只记读数不作灯）；**A股货币ETF场内折溢价**（`cn-money-etf-prem-511880`/`cn-money-etf-prem-511990`：511880 净值漂移型走东财基金 pingzhongdata→lsjz 净值链×mootdx 收盘、511990 华宝添益（原 511988 已换码）固定净值型 100 锚（lsjz 对固定净值型 DWJZ=万份收益非净值，禁跨基金复用解析），`update_money_etf_premium.py` 挂 18:10 批量第 4 条链内 batch-money-etf 账本（主锚 511880 失败=非零、第二腿 511990 失败只告警），Q-20261127-01 接线；盘中闸门=北京时间 <15:05（`INTRADAY_CUTOVER`，Asia/Shanghai）末根动态 bar 丢弃不落盘、误写死者 `--force` 覆盖修复（Q-20261128-03，2026-11-28 评审 I-6）；除权修复=净值回落日用前一日净值对价（F10 标签提前一日；回落 ≥0.05% 才算除权、数据下修不误标），除权标签日修复后仍超 ±30bp、错位期（标签日后读数回到 ±30bp 内之前；含价先于净值除权的前向对价形态，2026-11-30 评审 A-I2）读数、或 \|溢价\|>±200bp 的行=基准错位/口径断裂弃行但必可见（data-close missing+日报段「近期弃行」）；基线 2025-06~2026-11 P5=-0.8bp/P95=+2.8bp；触发线连续 2 日 <-5bp 且双基金同向（两行须相邻交易日，以上证指数交易日序列为准），触发时联动上证/Shibor/中国 10Y 国债（语境按读数日 asof 对齐）标注 risk-on/risk-off/方向不明（嫌疑级；risk-off 三件套含债跌=10Y 单日上行 ≥+3bp）；日报段 `{MONEY_ETF_SECTION}`，读数截至上一交易日）；**TIP 通胀金丝雀 13612U**（`us-tip-canary`：iShares TIP 日频含息动量读数（1/3/6/12 日历月等权、asof 取日），yfinance 主源（现役唯一用途见下行 yfinance 行），2026-12-09 Q-20261209-01 接线 18:25 独立档第 3 命令（automation-2b56f6a0，batch-us-tip-canary 两行账本；仪表级失败=ledger missing+恒 exit 0，连续 7 天失败才 friction-log）；月末规范信号=序列月末行自然承载、连续 2 交易日防抖（最近两行）由读数方推导；日报 `{TIP_CANARY_SECTION}` 渲染） |
| tushare | A 股 + 港股；场外基金净值（fund_nav，watchlist `.OF` ticker 主源，2026-11-08 实测 120 积分可调） | `TUSHARE_TOKEN` | 当前 120 积分档可取非复权日线（EOD）；其他接口看权限；mootdx 之后的首备用 |
| FMP | 美股 EOD/profile 起步；扩展市场看套餐 | `FMP_API_KEY` | 免费 Basic 当前 250 次/日 |
| Finnhub | 美股备用 | `FINNHUB_API_KEY` | 免费账户端点可用，额度以官方为准 |
| EODHD | HK/KR/FI 最近 EOD 备用 | `EOD_API_KEY` | 免费账户当前 20 次/日；不是实时价 |
| yfinance | **TIP 通胀金丝雀（现役唯一用途**：us-tip-canary 13612U 日频读数，2026-12-09 Q-20261209-01 接线，见上行 TIP 项）；其余多市场个人研究备用 | `ENABLE_YFINANCE=1` | 无 Key，需额外安装；非官方 Yahoo SDK |
| Longbridge Skill | 多市场 | 独立安装与授权 | 外部 Agent 扩展，不是日报脚本内置源 |

获取方式：
- 完整选择与验证：`DATA-SOURCES.md`
- mootdx：https://github.com/mootdx/mootdx
- Longbridge：https://open.longbridge.com/zh-CN/skill/
- tushare：https://tushare.pro/register
- FMP：https://site.financialmodelingprep.com/developer/docs/pricing

## friction-log：同一个坑不打第二次补丁

执行中出现绕路、重试、数据源异常、文档写的步骤和实际对不上——当场追加一条到 `workspace/meta/friction-log.md`，不等用户问。每条写清楚：场景 / 摩擦 / 原因判断 / 改法 / 范围（一次性 · 项目级 · 全局级）。

**硬规则：同一个问题第 2 次出现时，禁止再打补丁。** 第一次可以就地绕过并记录；第二次说明病灶在机制里，只有两条路——

1. **当场修根**：改脚本默认值、改 skill 的步骤、改目录约定，让这类问题不可能再犯；
2. 修根成本确实高，就把成本和方案摆出来让用户拍板，**不要自己悄悄再绕一次**。

理由：补丁的成本摊在未来每一次执行上，修根只付一次。同一个绕路走到第三回，之前所有"这次先这样"加起来早就超过修根的开销了，而且此时没人记得当初为什么要绕。

**修根覆盖面硬规则：修根方案必须覆盖同族全形态，不是只堵 finding 的字面样。** 设计修根（改 skill 步骤 / 脚本默认值 / 目录约定 / 检查清单）时先枚举目标问题的形态变体再落笔——①字面形态（finding 原样）；②无关键词形态（同一错误换了写法，如过时状态不再挂原关键词）；③换位形态（同类错误换文件 / 字段 / 通路 / gitignored 本地侧）。逐类验证方案覆盖，堵不住的形态在方案里写明限制与触发条件；验证用的 grep / 测试模式也按全形态写，不得照抄 finding 原样。首案：2026-11-19 closeout 第四查首轮只 grep「挂 Q-」，漏「Q-<id> 待拍板」无挂字形态，当日复查即二次修根扩全形态。

范围决定归宿：一次性的记进日志就够；项目级和全局级的，日志只记 why，修改要落到机制本身（脚本 / skill / 模板）。

## 系统维护（防臃肿）

- 装好上手后一次性瘦身：`system/skills/post-install-cleanup.md`（清安装脚手架 + 精简必读文件）。
- 每周结构体检、给精简建议：`system/skills/structure-health.md`。
- active-context 三道闸门：`python3 system/scripts/prune_active_context.py --apply`。
- **cron 档启停留痕（2026-12-07 评审 I-13 补）**：在册定时档=每周日 9:30 冻结墙钟时间炸弹巡检（freeze_date_sweep，automation-07819dc4；11-29 首跑一次，12-02 14:34 起 paused 无留痕，12-07 评审发现、用户在 Automations 页恢复）。任何 cron 档的创建/暂停/恢复/删除，同一会话内在 friction-log 追加一行（automation id + 日期 + 原因）——工具层无启停审计，靠登记兜底。
- **调度拓扑（2026-12-25 起，launchd 迁移试点）**：日报四档派发者=launchd `ai.workspace-hub.{premarket-report,eod-batch,us-liquidity-slot,qlib-download}`（对应 app 档 c2895bd5/1e7fca91/2b56f6a0 已于 12-24 18:31 暂停、59bdf7a0 按 r6/D6 拍板暂停）；排程真相源=`tools/cron/launchd/*.plist`，拓扑权威=`system/skills/daily-watch.md`「调度拓扑」段，包装器失败检出=`data/.state/launchd-failures.jsonl`+盘前 f 项（机制落点=本日 CHANGELOG「r6 修复波」条）。档位操作两纪律（X8 后立，2026-12-26）：暂停 app 档前须核对其替补 launchd 档已在册（`launchctl print` 有排程）、新建档反向同理；prompt 真相源=repo 文件（改 prompt=直改 `tools/cron/prompts/*.txt`+双登记；DB 副本=迁移档案、试点回退前须 CronUpdate 回同步）——落点=2026-12-26 CHANGELOG「r6 D12 处置回执」条。

<!-- 文件说明：Claude Code 入口路由和工作规则。 -->
