---
id: EXP-20261209-01
title: 外置状态=常数内存——LLM 状态追踪能力边界与本仓外置状态设计互证
type: exploration
status: tentative
summary: LEAPS（arXiv 2610.25919，Princeton PLI+Jane Street，2026-10，30 模型 8K–512K）实测：in-context state tracking 随长度严重退化（8K→128K 最多 -80%），非交换变换（swap 占比 10%→90% 消融）是模型最弱项（短上下文掉最多 90%、128K 比瞎猜基线差 60%），正逆序同分=模型并非顺序处理状态；而该类任务的高效实现只需常数大小内存（§2.1/A.3）——本仓「frontmatter 唯一状态源/run-log ledger/active-context 断点/config 单一来源/每次操作重读当前态文件」＝论文意义下的外置状态设计，双源互证。本地对照（Q-20261209-05 ②，2026-12-09 跑毕）补出规模读数：真实账本 150 事件窗口（≈5-7K tokens）两档 reasoning 近天花板（33/36），崩坏区在 64K+，与本仓账本 580 事件总量现状一致=设计无需改动，但给出「长账本 in-context 汇总」的规模红线与复跑触发器。引申纪律候选：状态迁移显式写「old→new」对（queue 现行实践）。
created_at: 2026-12-09
updated_at: 2026-12-09
last_reviewed_at: 2026-12-09
review_due: 2027-03-31
based_on:
- wiki/sources/2026-12-09-leaps-lclm-benchmark.md
- data/research/Q-20261209-05-thinking-vs-base/README.md
linked_hypotheses: []
promoted_to:
supersedes:
superseded_by:
domain: [投资方法论, agent 工程]
ticker: []
concepts: [lclm-three-capabilities]
tags: [agent工程, 状态追踪, 外置状态, 长上下文]
recall_signals: ["用户问「为什么要 frontmatter 唯一状态源/ledger/active-context」这类设计依据时", "设计新的状态文件、追踪机制或账本结构时", "决定长账本/长会话任务是 in-context 汇总还是外置脚本处理时"]
decision_scenarios: ["判断某个状态迁移机制是否需要显式 old→new 留痕", "账本/事件序列增长后决定汇总任务走脚本还是直接塞给模型", "给执行 agent 选长上下文任务类型时避开纯 in-context 状态追踪"]
tagging: {status: completed, schema_version: 1, provider: current_agent}
---

# Exploration：外置状态=常数内存——LLM 状态追踪能力边界与本仓外置状态设计互证

> 底稿：`wiki/sources/2026-12-09-leaps-lclm-benchmark.md`（LEAPS 论文摄入卡）+ `data/research/Q-20261209-05-thinking-vs-base/README.md`（本地预注册对照，gitignored 本地侧）。论文只测模型能力、不谈工作区设计——「外置状态=常数内存」的对应关系全部是**本仓推断 [推测]**。

## 核心判断

**（tentative）**LLM 在上下文内做长程状态追踪是已实测的能力短板：长度上去就崩、非交换变换最弱、还不是顺序处理——而这类任务本只需常数大小内存。本仓体系把状态放在模型上下文之外（文件即状态、每次操作重读当前态），恰好落在论文意义下的高效实现一侧，双源互证。**但本地对照给出反向校准：本仓真实账本规模（单窗 150 事件）远未进入崩坏区，in-context roll-up 现阶段无分辨力地全对——设计正确 ≠ 眼前有风险，风险挂在规模红线上。**

## 已验证事实

**论文侧（单源，未独立复算；读数模型代际特定=2026-10 模型池）：**

- state tracking 六数据集（Cups/Coins/Orderbook/ML Dev/Commit Re-ordering/Code Tracking）：8K→128K 最多退化 80%；非交换操作最弱。
- Coins 消融：非交换操作（swap）占比 10%→90%，短上下文性能掉最多 90%、128K 比瞎猜基线还差 60%。
- 正序与逆序性能几乎相同 → 模型并非顺序处理状态。
- 论文自己的高效实现参照：常数大小内存即可精确完成（§2.1/A.3）——模型在上下文内做，是能力问题不是问题本身无解。

**本仓侧（仓内可核验的现状）：**

- frontmatter 是研究/假设/证据「当前状态」的唯一来源（AGENTS.md 协议行）。
- `data/.state/run-log.jsonl` 账本 + close/data-close/abort 终态 + amend→amend-done 两步配对修改已入账产物。
- `workspace/meta/active-context.md` 断点续传（开场读续接锚）、`workspace/review-queue.md` 状态行、config 单一来源（watchlist 唯一股票池）。
- queue/假设状态调整一律「改 frontmatter/状态行」而非靠对话记忆——每次会话冷启动重读。

**本地对照侧（Q-20261209-05 ②，2026-12-09 跑毕，可重算）：**

- 真实账本冻结快照 580 事件，3 窗×2 档 6 席预注册对照：单窗 150 事件（≈5-7K tokens）roll-up 任务两档合计 33/36 近天花板，thinking($max) 1/18 vs base($low) 2/18，判读 #2 弱信号不可判定。
- 该读数与论文「崩坏主要出现在 64K+」一致：本仓账本规模**尚未进入**分化区。

## 推测

- **「状态迁移显式写 old→new 对」候选升协议一句**：queue 现行状态行已如此实践（如「pending→done」）；升协议须用户拍板，本卡只挂候选。
- 长上下文一致性任务的**规模红线≈64K tokens**：账本/状态汇总接近该量级时优先外置（脚本 roll-up、索引、数据库）而非 in-context 追踪。
- amend→amend-done 两步配对=非交换操作的显式化样本；非交换密集型工作流（改账、冲正）比追加型工作流更需要外置状态。

## 反方证据

- 合成基准失败模式 ≠ 真实任务必然失败：本仓 150 事件窗口实测无分辨力（33/36 近天花板），「崩坏」在本仓尚未复现过。
- 论文读数是模型代际特定的（2026-10 池）；乐观线索=Gemma-4/Kimi-Linear 在 128K 已追平部分差距，新一代可能整体缓解。
- 论文消融的 swap 占比拉到 90% 是极端构造；本仓账本 amend 是低频操作（580 事件中占比 ~4%），与最弱项场景相似度有限。
- 本仓账本总量 580 事件仍小；「64K 红线」目前是从论文外推的推算值，不是本仓实测值。

## 待验证问题

- ~~Q-20261209-05 ③ 立项与否~~：**12-09 用户拍板暂不立项**；复评触发器=账本 ×2（≈1200 事件）或单窗 >64K tokens（先到者），触发时再议立项（届时窗口按 64K+ 量级设计才有分辨力）。
- 账本长到多大时 in-context roll-up 开始出错——复跑触发器：事件数 ×2（≈1200）或单窗 >64K tokens，先到者。
- 新一代模型在 LEAPS 类 state tracking 上是否不再退化（复审触发，引用前核对论文版本日期与当前模型代差）。

## 可迁移结构

**外置状态审计三问**（设计/评审任何状态机制时过一遍）：

1. **当前值唯一来源在哪**：状态有没有且只有一个 frontmatter/账本字段承载？对话记忆、截图、口头状态不算。
2. **迁移怎么留痕**：状态变更是否显式「old→new」对（queue 行、amend 两步）？隐式覆盖=下次对不上账。
3. **是否已到规模红线**：这个任务如果让模型 in-context 做追踪，输入量级离 ~64K 多远？接近就改外置（脚本/索引），别赌模型。

## 复审记录

- 2026-12-09：依 Q-20261209-06 拍板 a（两卡分立）建档，双源=LEAPS 论文×本仓外置状态实践，本地对照（Q-05 ②）补规模读数；同日 ③ mini-eval 拍板暂不立项、并入本卡复评触发器。下次复审：账本 ×2（≈1200 事件）或单窗 >64K / 新一代模型读数，先到者。
