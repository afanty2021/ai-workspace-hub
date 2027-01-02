# 2026-12-31 max 评审 r9 定稿报告

> 评审对象：`4d638f6..a5c7395` 共 **9 笔**（r8 修复波①~④ + 新增五笔）。
> 方法：三席串行（席 A 代码正确性 / 席 B 测试质量与变异 / 席 C 契约·登记·生产运行面）+ 协调者独立线索与回源裁决。沙箱 `/tmp/maxreview-20261231-{A,B,C}/hub`，HEAD=`a5c7395`，主检出全程只读。每条 Python 经 `guarded.sh` + conda Quant-3.11，禁网护栏 nonet.log 均 0 行。
> **定稿：0 Critical / 1 Important / 12 Minor（另 8 条观察不计级）。结论：Yes（无阻断项）——但见 §〇 推送态勘正与 §七 处置建议。**
> 本报告本体落盘不提交，入库 / 修复波拆笔 / 推送等用户点名（沿 r8 先例）。

---

## 〇、协调者勘正（先于一切）：推送态——两席踩沙箱 origin 陷阱

**这是本场唯一的协调者级勘正，推翻席 B、席 C 各一处表述，先列于此。**

| 项 | 席位表述（误） | 协调者实测（正） |
|---|---|---|
| 席 C 报告 :3 / :14 / :170 | 「HEAD=`a5c7395`，已在 origin/main」「`git rev-parse HEAD origin/main` 两者同为 `a5c7395`」「9 笔全部已推送」「Ready to merge: Yes（已在 origin/main，本席为事后验证）」 | **误**。沙箱 `origin` 指向主检出路径，沙箱内 `origin/main` = 主检出**本地** main 分支 = `a5c7395`，**不是**真实 github remote。 |
| 席 B 报告 :3 / :234 | 「HEAD=`a5c7395`（=origin/main）」「作为已推送区间（HEAD=origin/main）」 | **误**（同根因）。 |

**协调者回源（主检出、SSH 直连，权威口径）**：

```
git remote get-url origin   → https://gh-proxy.com/https://github.com/afanty2021/ai-workspace-hub.git
git ls-remote origin main   → 6cf883a08ca3f6a9daa5db92d502906c65a19c3c   （真实 remote main）
git rev-parse HEAD          → a5c73954addaf79d84ceb378504f1988edefbac7
git log origin/main..HEAD   → a5c7395 / 8c16bdb / f2f1830   （3 笔未推送）
git rev-list --count origin/main..HEAD → 3
```

**正确推送态**：真实 remote `origin/main` = **`6cf883a`**；本地 HEAD=`a5c7395`；**未推送 3 笔 = `f2f1830`（模型面钉档）/ `8c16bdb`（preflight 守卫）/ `a5c7395`（wiki 复审）**。已推送 6 笔 = `e4d2eea`/`47d7847`/`cf2ddd0`/`0ba7d96`/`0dba53f`/`6cf883a`。

**连带勘正**：
- 席 C **M-2**（「末三笔 CI 覆盖待验证…但 `git rev-parse` 示三笔已在 origin/main」）——前提「已在 origin/main」为假。真相：三笔**未推送**，GitHub Actions 只在 push 后触发，故**无 CI 条目属正常态、非验证缺口**。席 C M-2 撤销，降为观察（见 §七 O-9）。
- 席 C 结论「已在 origin/main，本席为事后验证」与席 B 结论「作为已推送区间」的措辞随之作废；两席的**代码 / 契约 / 生产结论不受影响**（评审对象是提交区间的正确性，与是否推送正交），仅推送态表述勘正。

**过程观察（friction 候选，见 §十一）**：`tools/review-infra/README.md` 已明文记载此陷阱（「沙箱里的 origin/main 不能用来判断是否已推送——推送态须在主检出用 SSH 直连核」），协调者记忆库亦有专条，但 r9 两席仍在沙箱内核推送态。建议修根方向：① 席位任务书模板加「推送态一律由协调者主检出 SSH 核，席位勿在沙箱内判」硬提示；或 ② 推送态核验收归协调者独占（本场即此法）。**本场未推送任何内容，推送动作待用户点名。**

---

## 一、范围判定

`4d638f6..a5c7395` 共 9 笔，逐笔（新→旧）：

| # | sha | 主题 | 类型 |
|---|---|---|---|
| 1 | `a5c7395` | EXP-20261123-01 逾期复审补做（review_due→2027-01-31） | docs(wiki) |
| 2 | `8c16bdb` | research_preflight 回执防覆盖守卫 + `--force` 逃生门（12-31 覆盖事故修根） | fix(scripts)+测试 |
| 3 | `f2f1830` | launchd 两 LLM 档模型面钉档本机 oMLX + 盘前分档回滚 GLM-5.3-Flash/low | feat(cron)+测试 |
| 4 | `6cf883a` | launchd 契约网 `bash -n` 腿 windows 跳过（CI 52220101294 首红修正） | fix(tests) |
| 5 | `0dba53f` | 巨潮公告查询逐票单查纪律落盘前 prompt+skill（12-28 假阴性修根） | fix(daily-watch) |
| 6 | `0ba7d96` | r8 修复波④：r8 报告入库 + zsh 条四处同源 + skill f 项 launchd 面 + r7 两处勘注 | docs(protocol) |
| 7 | `cf2ddd0` | r8 修复波③：I-1 盲窗 48→96 + I-2 库↔launchd 解耦 + I-4/M-2/M-3 锁面 | fix(health)+测试 |
| 8 | `47d7847` | r8 修复波②：M-1 trap 补 wait + M-13/M-9 launchd 契约测试网 | fix(cron)+测试 |
| 9 | `e4d2eea` | r8 修复波①：M-10 空串 fail-loud + M-6 文案 + M-5/M-4/M-9 测试锁 | fix(daily-watch)+测试 |

前四笔（#6~#9）= r8 修复波，对象=r8 报告；后五笔（#1~#5）= r8 之后的新增变更。`git rev-list --count` = 9，父系已核。

**沙箱脏态注记（三席一致）**：工作树有 3 个并行在途 wiki 文件未提交（`EXP-20261104-02`、`EXP-20261111-03`、`_index.md`），即 `a5c7395` 提交信息明文「属并行波不随本笔，暂留工作树」者——**不在评审对象**，三席一律以提交态 git 对象为准。

---

## 二、方法

- **三席串行**（账号限额 1308/1302 禁并发），各席独立沙箱、独立变异、独立报告；协调者收席后回源裁决撞线、核生产、勘推送态。
- **基线**（三席一致）：全量测试 **1818 passed / 12 skipped / 70 subtests**（全绿）；`ruff check` 净；nonet.log **0 行**（阳性对照自证护栏在载）；测试计数链闭合 r8 基线 1813 → +17（XC2+TIP1+launchd7+health4+preflight1… 按席口径）= 1830 = 1818+12。
- **逐提交健康检查**（席 B，`check_commit_health.py --base 4d638f6 --full --ruff`）：**9/9 全绿、红 0 笔**，逐笔 passed 增量 +3/+7/+4/0/0/0/+2/+1/0 与声明新增测试数严丝合缝，CHANGELOG freshness 逐笔同笔（`a5c7395` 沿 463c2b0 先例免检、声明已注记）。无 r8 式「中态红 / 拆笔错笔」复发。
- **变异纪律**：每发=改沙箱→跑相关测试→`git checkout --` 还原**仅本发目标文件**→sha256 对拍逐字节一致。席 A 18 发声明 + 5 探针、席 B 19 发声明 + 15 声明外，**声明复现率 100%、红数与红名单精确一致**（唯席 B d6 初版本席变异设计错、d6r 重做吻合；d15 计数差见 §七 O-3）。
- **生产事实件**：席 C 读 `out/prod-facts/` 只读快照；协调者另在主检出只读核 launchd 装态 / run-log / 飞书账本 / CI（K1~K7，见 §九）。

---

## 三、结论

**Ready: Yes（无阻断项）。0 Critical / 1 Important / 12 Minor（另 8 条观察）。**

- **功能行为全部正确**：三席一致——席 A「0I，无修坏、无声明造假」、席 C「9/9 PASS、登记面全绿、生产 I-1/巨潮强 PASS」、席 B「28 边界形态探针全过、逐提交健康检查 9/9 全绿」。r8 四条 Important（I-1 盲窗 / I-2 吞段 / I-4 常量零锁 / I-3 回填）对应的代码面修复**全部属实且经变异验证**，生产首验闭环（§九）。
- **唯一 Important（席 B I-1）是测试锁缺口、非功能缺陷**：preflight 守卫的「顺序义务」（守卫须先于 `update_research_file`）在同输入测试下不可检出后移变异。守卫功能本身正确（席 A 已证正确顺序下拒绝路径三面零改动），风险在回归无红信号。协调者对照实验独立坐实（§八）。**不构成回退 / 阻断理由**，建议随下一波测试笔落地。
- **12 条 Minor 集中于两族**：① wrapper / 钉档**行为面零锁**族（契约网定位=静态契约，行为面无锁：M-7/M-8/M-10/M-11 + 手用风险 M-5/M-6）；② **锁薄 / 文档残留**族（M-1/M-2/M-3/M-4/M-9 + 交叉引用错号 M-12）。均不阻断，可作项目级决策批量处置（契约网文本锁族成本最低）。
- **推送态勘正（§〇）**：3 笔未推送，无 CI 属正常态；推送待用户点名。

---

## 四、席 A 报告摘要（代码正确性）——0C / 0I / 6M

- **逐提交审读 9/9 属实**：M-10 空串 fail-loud（`is not None` 先于任何网络请求）、I-1 窗算术 datetime 实算独立验证（周一 08:35 −48h=周六→漏周五四档；−96h=周四→全覆盖）、I-2 解耦逐状态推演（库读包 try/except、launchd 段在 DB 循环外无条件执行）、M-1 wait 经替身探针对拍实证承重（new 锁驻留 / old 锁立失）、pin js 8 发功能探针全过（0600 副本 / apiKey 零泄漏 / 失败零残文件）、8c16bdb 三态推演属实。
- **变异 18 发声明 100% 复现、红数精确**（cf2ddd0 十发红数 2+1+1+1+1+1+2+2+1+1=13 逐发对上）；另 5 主动探针。
- **6 Minor**：M-A1（health docstring 48h 残留）、M-A2（`or db_error` disjunct 无锁）、M-A3（save_receipt 兜底无锁）、M-A4（upper() 归一无锁）、M-A5（pin js dst==src 无守卫）、M-A6（跨 label 共享副本路径竞态）。
- **结论 Yes**：「9 笔已全部在 HEAD=`a5c7395`，本评审无阻断项」——席 A 只述 HEAD、未声明推送态，无 §〇 之误。

## 五、席 B 报告摘要（测试质量与变异）——0C / 1I / 10M

- **测试质量总判断**：五文件均无「无 mock 的 mock」、无空转断言；mock 全为「注入结构化响应 + 跑真实代码路径」，断言全落真实行为输出。
- **逐提交健康检查 9/9 全绿**（§二）。
- **变异 19 发声明 100% 复现**（d6 初版本席设计错、d6r 重做吻合）+ 15 声明外（缺口确认 8 + 阳性对照 5 + 观察 1 + 占位 1）。
- **唯一 Important I-1**：preflight 守卫顺序义务零锁（g12b 变异 13 发全绿），危害面=12-31 事故真实形态「同 ID 异 context 重跑」。修法=拒绝腿第二次重跑改用不同 context（与 --force 腿同构）断言报告逐字节不变，或加独立用例。
- **10 Minor**：M-1（trap wait 零行为锁）、M-2（save_receipt 兜底无锁）、M-3（pin js 行为面零锁）、M-4（upper() 无锁）、M-5（M-6 文案弱锁）、M-6（MODEL_FACE 日志无锁）、M-7（case 分档无锁）、M-8（条件锁 CI）、M-9（main except 死代码）、M-10（d15 计数口径差）。
- **结论 With fixes**：「0C/1I/10M…作为已推送区间（HEAD=origin/main），无阻塞性缺陷」——推送态表述见 §〇 勘正；I-1 系测试锁缺口，定稿判「不阻断、下一波落地」。

## 六、席 C 报告摘要（契约 / 登记 / 生产）——0C / 0I / 2M（M-2 撤销）

- **逐笔提交信息↔树改动级对照 9/9 PASS**：无声明超前树 / 落后树；跨笔引用（0ba7d96 引 r8 报告、0dba53f/f2f1830 引 queue）落点词均写明且落点在同一波内落地。
- **登记面全绿**：`check_queue_tables.py` RC=0（2 表 / 38 行 / 356 记录行对齐）；cron 双登记齐（0dba53f→Q-20261228-01、f2f1830→Q-20261230-01）；friction（8c16bdb 12-31 条 / r8 M-7/M-11）、queue（Q-20261231-02/-03）逐笔在案；queue/friction 均 gitignored 本地侧、与提交信息「〔本地侧〕」标注一致。
- **四处同源（0ba7d96 zsh 条）字节级一致**：AGENTS/CLAUDE/templates×2 四文件该条整行 sha256 前 16 位全等=`73bab892d485ea78`、长度全=527 字节。
- **生产面强 PASS**：I-1 96h 窗（12-28 周一报告明写「本档=扫描窗 48→96h 后首跑…12-25/12-26 四条失败首次进入扫描面」）、巨潮逐票单查（12-29 报告 60 票 + secCode 核对 + 阳性对照 300308）、12-31 08:00 首跑成功（Muse-Glimmer/medium，飞书 08:12:18 ok）。
- **2 Minor**：M-1（0ba7d96+r8 报告 :178 幻影行清理 Q- 交叉引用错号 -01↔-03，**协调者已独立坐实**）、M-2（末三笔 CI——**前提错，撤销**，见 §〇）。
- **5 观察 O-1~O-5**（生产≠提交态 / GLM case 未被 launchd 轮走过 / 12-31 巨潮覆盖轻 / 35 vs 48 分钟 / qlib·us-liq 外部网络）。
- **结论 Yes**：「已在 origin/main，本席为事后验证」——推送态表述见 §〇 勘正。

---

## 七、定稿发现清单（合并去重）

### Critical

无。

### Important（1 条）

**I-1｜research_preflight 守卫「顺序义务」零测试锁——同输入测试下守卫后移变异不可检出**
- 位置：`system/scripts/research_preflight.py:656-668`（守卫块）+ `tests/test_research_preflight.py:309-371`（测试）。
- 问题：修根声明与代码注释（:657）均明确「守卫必须先于 `update_research_file`：否则拒绝覆盖时研究报告 frontmatter 已被改写，留下部分变更状态」。但新测试第二次重跑用**同 context** → `update_research_file` 写同内容（PF-ID 确定性 hash 幂等）→「报告逐字节不变」断言不红；`record_load` 在守卫**后** → 拒绝路径不追加 usage → 「usage==1」断言也不红。把守卫块移到 `update_research_file` 之后、`record_load` 之前（席 B g12b）**13 发全绿**。「三面零改动」只锁了「拒绝发生」，没锁「拒绝发生在报告改写之前」。
- 为什么重要：12-31 事故真实形态恰是「同 ID、context 变化（复盘回填增补）重跑」——该形态下守卫后移会令报告 PF-ID 被改写为新值而回执被拒绝写入 → 报告 frontmatter 引用一个不存在的 PF-ID（部分变更态=修根明文要消灭的状态）。顺序是修根核心设计决策，回归无红信号。
- **协调者对照实验独立坐实**（§八）：席 B 判定成立；席 A RP3「红」系变异位不同，降注。
- 修法（低成本）：拒绝腿第二次重跑改用**不同 context**（如追加「碳化硅」，与 --force 腿同构），断言报告逐字节不变——守卫后移时报告被改写、断言即红；或加一发「不同 context 同 ID 无 --force → rc=2 + 报告不变」独立用例。

### Minor（12 条）

| # | 来源 | 内容 | 位置 | 修法建议 |
|---|---|---|---|---|
| M-1 | 席A M-A1 | health 模块 docstring 背景句「近 48h 运行记录」与输出示例「窗口 48h」未随默认窗 96h 更新（:22 用法块已更新，两处漏网）；docstring 是该脚本唯一操作手册，48h 残留误导窗语义（本场 I-1 病灶正是窗语义） | `system/scripts/automation_runs_health.py:7,:27` | 两处 48h→96h（示例可留 48h 字样但注明「r8 前默认」） |
| M-2 | 席A M-A2 | 返回条件 `if failed or stuck or launchd_lines or db_error:` 的 `or db_error` disjunct 无测试锁（AH11 变异 0 红）；「库不可用×launchd 无行」形态若 disjunct 被删会静默返回「全部干净」——I-4 要堵的检出网静默死亡同族，当前代码正确、只是锁薄 | `system/scripts/automation_runs_health.py:195` | +1 发测试（库损坏×空 jsonl→输出含「库不可用」且不含「全部干净」） |
| M-3 | 席A M-A3 ＝ 席B M-2 | `save_receipt` 的 `ReceiptExistsError` 兜底无直接测试（RP2/g2 变异 0 红，CLI 预检遮蔽）；兜底存在理由正是「防直调方绕过 CLI 预检」，而兜底自身未锁（CLI 层 d18/g12 有锁） | `system/scripts/research_preflight.py:554-555` | +1 发单测直调 `save_receipt`（已存在路径、force=False）断言 `ReceiptExistsError` |
| M-4 | 席A M-A4 ＝ 席B M-4 | XC `--tickers` 大小写归一（`.upper()`）无行为锁（XC5/g4 变异 0 红）：删 `.upper()` 后小写票从接受变 fail-loud 拒绝，语义静默变化无红 | `tools/daily-watch/scripts/update_cross_asset_history.py:675` | 既有白名单测试加一行小写票（`hg00y`）接受断言 |
| M-5 | 席A M-A5 | `pin_cron_model.js` 无 `dst==src` 守卫（实证 src 传两遍→宿主 config 被原地注入覆写）也无「dst 在仓内则拒」守卫（apiKey 入仓约束目前只靠 wrapper 硬编码路径约定）；仅手用风险（wrapper 路径安全） | `tools/cron/pin_cron_model.js:52-58` | 写入前一行守卫 `dst===src` 或 dst 位于 repo 内→exit 7 拒 |
| M-6 | 席A M-A6 | 跨 label 共享单一副本路径 `provider_config.cron.json`：两个不同模型档并发启动（现实触发=手动探针/补跑与生产档重叠；08:35/18:10 排程本身不重叠）时后写者胜，且 :149 日志行打的是意图（MODEL_FACE）非文件实况→可能「日志说 GLM、实跑 Muse」名实错位；「无头 CLI 一次性读 config」为未验证宿主假设 | `tools/cron/run_zcode_prompt.sh:97` | dst 加 label 后缀（`provider_config.cron.$LABEL.json`）即消竞态 |
| M-7 | 席B M-1 | r8 M-1 修根行（TERM trap `kill` 后 `wait` 收割，闭合并发重入窗）零行为锁——g1 删 wait 0 红；当前仅靠 r8 手工替身探针验证过，并发窗回归将无红信号（生产前科=12-25 install 循环） | `tools/cron/run_zcode_prompt.sh:143` | 最低=契约网加文本锁（assertIn `wait "$CHILD_PID"`）；完整=替身探针 harness 入测试 |
| M-8 | 席B M-3 | `pin_cron_model.js` 行为面零锁——g3 删 providerId 校验 0 红（node --check 只锁语法）；「钉空 provider=静默无效钉档」是 f2f1830 自述要显式拦的形态 | `tools/cron/pin_cron_model.js:48-53` | 加 js 行为测试（node subprocess + 夹具信封，成本低于 shell harness） |
| M-9 | 席B M-5 | M-6 新文案半句「或该源历史起点晚于窗起」零锁——g6 删 0 红；声明已预告「既有断言子串保留」（有意只锁旧子串），属弱锁如实记录 | `tools/daily-watch/scripts/update_cross_asset_history.py:594-596` | 如需锁：断言含新半句子串 |
| M-10 | 席B M-6 | wrapper MODEL_FACE 日志行（`model=${MODEL_FACE}`）零锁——g7 回退 0 红；该行是 f2f1830 生产首验的观测面（wrapper 日志 model=…(pin,level=…)），删除=生产验证路径静默消失 | `tools/cron/run_zcode_prompt.sh:149` | 契约网加文本锁（assertIn `MODEL_FACE`） |
| M-11 | 席B M-7 | wrapper `case "$LABEL"` 分档覆盖段（盘前档 GLM-5.3-Flash/low，12-30 用户拍板）零锁——g8 删 0 红；删/改=盘前档模型面静默回退 Muse-Glimmer，行为决策无回归保护 | `tools/cron/run_zcode_prompt.sh:86-91` | 契约网加文本锁（assertIn `premarket-0835)` 与 `GLM-5.3-Flash`） |
| M-12 | 席C M-1 | 0ba7d96 提交信息 + r8 报告 `docs/superpowers/notes/2026-12-27-max-review-r8.md:178` 把「幻影行清理（^TNX 12-25 bare、XAU 12-25 假日重复行）单列拍板」指向 `Q-20261227-01`，但 queue 实态 `Q-20261227-01`=UBS source 卡（done），幻影行清理实为 **`Q-20261227-03`**（pending）。顺报告指针去查会落空/误读。属交叉引用错号，**登记本身存在**（Q-20261227-03 在案），非登记缺失、非造假。**协调者已独立坐实**（queue:448=UBS/done、:450=幻影行/pending） | r8 报告:178 + `0ba7d96` 提交信息 | 后续 docs 触笔把 r8 报告 §十四 :178 与对应提交信息层「Q-20261227-01」勘正为「Q-20261227-03」（已推送部分宜随下次 docs 笔捎带，不必单开笔回写历史） |

### 观察（8 条，不计 C/I/M）

| # | 来源 | 内容 |
|---|---|---|
| O-1 | 席B M-8 | `test_cli_flags` 的 `assertNotIn("qlib-download")` 腿为条件锁——依赖默认文件 96h 窗内有 qlib 行；CI 干净检出（`data/.state` gitignored 不入仓）该腿退化为恒真。同测试其余 4 断言无条件有效，仅这一腿弱化。可注入「假默认文件含 qlib 行」夹具无条件化（或注记接受） |
| O-2 | 席B M-9 | health `main()` 两 except 分支（FileNotFoundError/sqlite3.Error）为死代码——scan 内已捕全部三类异常（g11 删 0 红证实不可达）；冗余防御无害，「恒 exit 0 契约」最后一道防线实际在 scan 内。保留或注记，不计缺陷 |
| O-3 | 席B M-10 | cf2ddd0 声明「scan 不透传 hours 2 红」与席 B 复现口径差（席 B 以「launchd 段 hours 固定 48」实测 1 红）。锁本身存在且有效，判为变异形态定义差异非锁缺口；留痕对账 |
| O-4 | 席C O-1 | **生产 ≠ 提交态 premarket**：生产跑在途 Q-20261230-02 态（08:00 + Muse-Glimmer/medium），提交态 HEAD 是 08:35 + GLM/low。已登记、待提交，范围外。**提醒：从提交态重装 launchd 会把盘前档打回 08:35+GLM/low** |
| O-5 | 席C O-2 | 提交态 GLM case 段（bigmodel-api/GLM-5.3-Flash/low）**从未被 launchd 触发轮走过**：12-30 08:35 launchd 轮走缺省 Muse-Glimmer/low（case 段当时未加）→卡死；09:26 手工补跑走 GLM/low（非 launchd 触发）；12-31 08:00 已在途波下走 Muse-Glimmer/medium。提交信息如实记 09:26 为验证、未谎称 launchd 轮验证，非缺陷 |
| O-6 | 席C O-3 | 12-31 报告（Muse-Glimmer/medium）巨潮覆盖比 12-29 报告（钉档前模型）轻（3 票+其余 [待验证] vs 全 60 票逐票）。prompt 纪律完好，执行 thoroughness 随模型浮动——建议持续观察 Muse-Glimmer 档是否完整执行逐票单查 |
| O-7 | 席C O-4 | Q-20261230-01 记「35 分钟未完成」vs f2f1830 提交信息「48 分钟零完成」：终止时刻 09:23:15（08:35+48min）支持 48 分钟；queue 35 分钟疑为中途观测值。记录层轻微不一致，无实质影响 |
| O-8 | 席C O-5 | qlib / us-liquidity 持续失败=外部网络/源侧故障（HTTP 000 / SSL EOF，`pages.stern.nyu.edu`），X 系列范围外；I-1 96h 窗正确把它们 surfaced 到工作日 f 项。qlib 侧「待网络自愈」（r8 §十四验证窗观察项已挂） |
| O-9 | 协调者（§〇 连带） | 席 C M-2（末三笔 CI）撤销后的正确表述：`f2f1830`/`8c16bdb`/`a5c7395` **未推送**→GitHub Actions 未触发→无 CI 条目属正常态。本地 `check_commit_health --full --ruff` 已绿（Q-20261231-02 引「三笔全绿」）；推送后 CI 结论另核（推后必查 CI 结论步纪律） |

---

## 八、A/B 矛盾裁决：preflight 守卫顺序锁（协调者对照实验）

**争议**：席 A RP3「守卫后移至 `update_research_file` 之后→新测试红（顺序锁承重）」（1 红）vs 席 B g12b「守卫块移到 `update_research_file` 之后→13 发全绿（0 红）」（计 Important I-1）。正面冲突，协调者回源裁决。

**对照实验**（沙箱 B，HEAD=`a5c7395`，实验后 `git checkout --` 还原、sha256 `d13bfe64…` 逐字节一致、git status 干净）：精确改 `research_preflight.py` main() 流程，两个变异位分别实跑 `pytest tests/test_research_preflight.py -q`（13 发）：

| 变异位 | 实测 | 机制 |
|---|---|---|
| **g12b**：守卫块移到 `update_research_file` 块之后、`record_load` 之前（=修根注释 :657「守卫必须先于 update_research_file」的**精确违例**） | **13 passed / 0 红** | 测试第二次重跑用**同 context**→`update_research_file` 写同内容（PF-ID 确定性 hash 幂等）→「报告逐字节不变」断言不红；`record_load` 在守卫**后**→拒绝路径不追加 usage→「usage==1」断言也不红。三面断言全过 |
| 守卫块移到 `record_load` 之后 | **1 failed / 12 passed** | 拒绝路径已先过 `record_load`→usage 被追加成 2 行→「usage==1」断言红（`AssertionError: 2 != 1`，test:363） |

**裁决**：
1. **两席不真矛盾，是变异位不同**。席 A 的 RP3「红」来自「守卫后移到 `record_load` 之后」位（被 usage 计数断言抓）；席 B 的 g12b 是「守卫后移到 `update_research_file` 之后、`record_load` 之前」位（测试抓不到）。席 A 报告把 RP3 描述成「后移至 `update_research_file` 之后→红」**措辞不精确**——字面的「`update_research_file` 之后」位实测是绿的。
2. **席 B 的 Important I-1 成立**（协调者实验独立坐实）：修根注释明文的顺序义务对**精确违例变异零锁**。危害面=12-31 事故真实形态「同 ID、context 变化重跑」。
3. **定稿归属**：席 B I-1 计 Important（测试锁缺口，非功能缺陷——守卫功能本身正确，席 A 已证拒绝路径三面零改动在**正确顺序**下成立）。席 A RP3「红」降注为「变异位描述不精确，实为 `record_load` 之后位被 usage 断言抓」，**不计独立发现**。

---

## 九、生产运行面（协调者 K1~K7 + 席 C 生产面，独立判断）

### K1 装态↔仓内态 gap（声明↔树的生产侧镜像）

- 生产 launchd 装态 plist（`~/Library/LaunchAgents/ai.workspace-hub.premarket-report.plist`）= **Minute 0 ×5（08:00）**，与仓内**工作树**版逐字节一致（diff IDENTICAL）。
- 仓内**提交态** HEAD=`a5c7395` 的 plist 仍为 Minute 35（08:35）——08:00 排程改动是**工作树未提交**状态。
- queue Q-20261230-02 已登记「done（当日执行；提交待点名）」+ install_launchd.sh 重装 4/4 + launchctl print 实证。
- → 评审注记：committed range 内的 plist/prompt/wrapper 在生产上已被工作树未提交改动 supersede。**非缺陷**（已登记、提交待点名），但评审对象（提交态）与生产装态存在已知错位（席 C O-4 同此）。

### K2 12-31 08:00 首跑实况（Muse-Glimmer/medium 首个生产档）

- launchd 08:00 触发 → wrapper 钉档副本 level=medium（工作树 case 生效）→ 报告 `output/daily-watch/2026-12/2026-12-31-premarket.md`（**5416 字节**）落盘 → 飞书 08:12:18 ok（via card）。
- run-log：`RUN-20261231-0812-watch` kind=watch open 08:12:11 / close 08:12:15（**4 秒归档窗**）、git_head=**f2f1830**（08:12 时 HEAD；8c16bdb/a5c7395 系其后提交）。
- 报告首行「盘前自动版（08:00 生成）」= prompt 模板措辞（工作树版已改 08:00），**非实际生成戳**；实际出稿 ~08:12。
- 观察窗判据（工作树 CHANGELOG 条）：「出稿晚于 09:30 开盘即改回 GLM case 两行或调档」→ 08:12 出稿，**未触回滚条件**。
- **篇幅佐证为负**：5416 字节 < 12-30 GLM-5.3-Flash/low 补跑 6228 < 12-29 Muse-Glimmer/low 全量 31994。「升 medium 换质量」的篇幅证据方向相反（更小）；质量须内容判读（12-31 年末 holiday-adjacent，新闻面可能本就薄——单点不可判）。
- 4 秒 open→close 归档窗：headless 会话疑似「先生成报告内容、末尾一次性 open/close 归档」，非流式 bracket——bookend 语义观察项（非缺陷判定）。

### K3 I-1 96h 窗修根生产首验通过（cf2ddd0 有效性）

- 12-31 报告 f 项点名：FAILED automation-83e92e89（12-28 18:37 host app lifecycle ended）+ LAUNCHD-FAIL close-of-day-1810（12-27 18:10）/ us-liquidity-slot（12-27 18:25）/ qlib-download（12-28 21:00、12-29 21:01、12-29 23:01、12-30 21:01）/ probe-model-pin（12-30 08:37 rc=143）/ premarket-0835（12-30 09:23 rc=143）。
- **48h 旧窗**在 12-31（周三）08:00 只覆盖 12-29 08:00 之后→会漏 12-27 两条 + 12-28 21:00 qlib；**96h 新窗**覆盖 12-27 08:00 之后→全数点名。cf2ddd0 I-1 修根生产有效（r8 I-1 首案闭合）。
- 12-28（周一）盘前报告=直接首验：line 21 明写「本档=扫描窗 48→96h 后首跑…12-25/12-26 的四条失败首次进入扫描面（旧 48h 窗下不可见）」。

### K4 CI 状态

- `6cf883a`（windows 腿修正）CI run **52221034926 = success**（3m46s，12-28 04:01）——三腿全绿，windows 腿首红修正生效。
- 前一笔 `0dba53f`（巨潮修根）CI run 52220101294 = **failure**（windows 腿红，即 6cf883a 所修对象）。
- `f2f1830`/`8c16bdb`/`a5c7395` **未推送**（§〇）→无 CI 覆盖（正常态）。推送态在主检出核（沙箱 origin 指向主检出不可信）。

### K5 wrapper 日志两行解析（launchd-premarket-report.out，mtime 12-31 08:00）

- line1 `provider=new-provider-2 model=Muse-Glimmer level=low`：12-30 08:35 launchd 触发轮——f2f1830 **早期态**（缺省钉档 Muse-Glimmer/low、分档覆盖 case 尚未加入）；该轮撞 omlx 串行队列卡死，09:23 TERM（rc=143 入 launchd-failures.jsonl）。
- line2 `provider=new-provider-2 model=Muse-Glimmer level=medium`：12-31 08:00 轮——**工作树** case 覆盖生效；成功出稿。
- 12-30 09:23 补跑（GLM-5.3-Flash/low，rc=0 2m46s）走**手动**日志，不入 launchd StandardOutPath——故 .out 无 GLM 行属预期。
- → f2f1830 提交态的 case 覆盖（GLM-5.3-Flash/low）在生产**从未由 launchd 触发轮走过**（席 C O-5 同此）；提交态 case 段是否真生效只有席 A 代码审读+变异能证（生产未独立验证该 case）。

### K6 preflight 守卫（8c16bdb）生产面

- `output/research/preflight/R20261108-01.md` / `R20261108-02.md` mtime=**12-31 11:37**——即 12-31 复盘回填重跑写下的回执（Q-20261231-02 所称 PF-R20261108-01-1b9b0789 / PF-R20261108-02-93bb1027 即此二件的内含 PF-ID），**覆盖了 11-08 原始回执**（事故本体，原件不可恢复）。
- 守卫修根 8c16bdb 提交于 12-31（08:12 之后）；11:37 的覆盖发生在守卫入库**前/同日早**——守卫的「拒绝覆盖」行为**尚未在生产被真实触发过**（无守卫后对已存在回执的 --record 生产运行）。
- → 守卫有效性目前只有席 A 的变异/行为测试背书，生产首验待下次 --record 重跑。**观察项，非缺陷。**

### K7 巨潮修根（0dba53f）生产验证

- 12-29（周二）盘前报告=首验（0dba53f 提交 12-28 11:34，prompt「次晨 08:35 即生效」→12-29 首轮）：报告 line 82「池内公告与新闻（**巨潮逐票单查 12-27~12-29**，✓=已读 PDF 原文；**48 票 A 股：12 票有公告 / 36 票无公告**）」，line 131「60 只池内 SH/SZ 代码逐票查询（**Q-20261228-01 纪律**），逐条核对 secCode；**阳性对照 300308**（12-20~12-29 命中 5 条、均为本票）」，逐票列恒瑞/甘李/东方铁塔/源杰/光线等 PDF 原文级摘要。
- 12-31 报告（line 38-43）亦见逐票（海力士/万华/龙佰）+「其余 WARM 池内标的盘前未检索到重大公告 [待验证]」。
- **判定：巨潮逐票单查纪律生产真生效，PASS。** 阳性对照+secCode 核对+逐票 PDF 阅读齐备。观察 O-6：12-31 巨潮覆盖较 12-29 轻（模型 thoroughness 浮动）。

---

## 十、声明核对 / 不可证·待验证

### 声明核对（三席一致，逐项属实）

- **r8 四条 Important 代码面修复全部属实**：I-1 窗算术实算验证 + 生产首验（K3）、I-2 解耦逐状态推演+两形态测试、I-4 常量锁、M-1 wait 探针实证承重。无修坏、无声明造假。
- **拆笔纪律**：9 笔逐笔 CHANGELOG 同笔、提交信息改动级可核（席 C 逐笔对照 9/9 PASS）；r8 修复波四笔按关注点拆分且每笔声明与树逐条对得上。
- **登记诚实**：cron 双登记（0dba53f/f2f1830）、friction（8c16bdb 12-31 条 / r8 M-7/M-11）、queue（Q-20261228-01/-20261230-01/-20261231-02/-03）逐笔在案；`a5c7395`「沿 463c2b0 先例无 CHANGELOG」属实（463c2b0 实核不触 CHANGELOG）。
- **唯一声明层错号**：M-12（0ba7d96+r8 报告 :178 幻影行清理 Q- 交叉引用 -01↔-03），登记本身存在、非造假。

### 不可证 / 待验证（如实注记）

1. **6cf883a windows 腿**：`skipIf(sys.platform=="win32")` 在 macOS 沙箱不触发，windows 判读力问题（CI 52220101294）不可沙箱复验——采信提交声明的 CI 证据（run 52221034926 success）。
2. **f2f1830 生产首验**（12-30 08:35 钉档首跑 + omlx 容量发现 + 09:23 拍板回滚）：生产事实件，超出沙箱评审面（席 C/协调者职责，见 K5）。提交态 GLM case 段未被 launchd 轮走过（O-5）。
3. **a5c7395 wiki 卡内容正确性**（滞胀失效域 / HY OAS 读数 / 黄金分段口径）：非代码面，归内容判读；本评审只核 frontmatter/索引一致与拆笔纪律。
4. **8c16bdb 守卫生产首验**：守卫「拒绝覆盖」行为尚未在生产被真实触发（K6），有效性目前靠变异/行为测试背书，待下次 --record 重跑。
5. **未推送 3 笔的 CI 结论**：`f2f1830`/`8c16bdb`/`a5c7395` 未推送→无 CI（O-9）；推送后须按「推后必查 CI 结论步」纪律另核。
6. **d15 声明「2 红」的确切变异形态**：席 B 以「launchd 段 hours 固定 48」复现得 1 红，无法确定声明所指是否为另一变异形态（O-3）——锁存在性结论不受影响。

---

## 十一、处置建议（待用户拍板，本场不执行）

按 r8 先例，**本报告本体落盘不提交；入库 / 修复波拆笔 / 推送 / queue·friction 登记均待用户点名**。以下为建议清单：

1. **Important I-1（preflight 守卫顺序锁）**：建议随下一波测试笔落地——拒绝腿第二次重跑改用不同 context 断言报告逐字节不变（一发用例成本）。非阻断，可排期。
2. **Minor 12 条**：建议作项目级决策批量处置。最低成本族=契约网文本锁（M-7/M-10/M-11，各一行 assertIn）；锁薄族（M-2/M-3/M-4/M-9）各 +1 发测试；文档残留（M-1）两处 48h→96h；交叉引用错号（M-12）随下次 docs 笔捎带勘正（已推送部分不回写历史）；pin js 手用风险（M-5/M-6/M-8）可缓议（wrapper 路径安全）。
3. **推送态（§〇）**：3 笔未推送（`f2f1830`/`8c16bdb`/`a5c7395`）。**推送待用户点名**；推送后按纪律查 CI 结论。
4. **过程修根（friction 候选）**：r9 两席踩沙箱 origin 推送态陷阱（README 已载、协调者记忆有专条）。建议二选一：① 席位任务书模板加「推送态一律由协调者主检出 SSH 核，席位勿在沙箱内判」硬提示；② 推送态核验收归协调者独占。**是否落 friction-log / 改 review-infra 任务书模板，待用户拍板。**
5. **生产≠提交态 premarket（O-4/K1）**：生产跑在途 Q-20261230-02 态（08:00+Muse-Glimmer/medium），提交态 HEAD 是 08:35+GLM/low。已登记、提交待点名。**提醒：从提交态重装 launchd 会回退盘前档**——在途波提交前勿从 HEAD 重装。

---

## 十二、处置回执（2026-12-31 用户拍板「全修，然后提交」+「先提交在途波」；在途波 1 笔+修复波四笔+docs 笔执行）

> 用户两指令：①**「先提交在途波」**——在途 cron 变更（Q-20261231-04 换 Qwen4/high+case 段退役、Q-20261230-02 排程 08:00）先单独成笔 `5a189f8`；拆笔会令 Q-20261230-02 的 CHANGELOG 声明超前树（case 段净效果即被 Q-20261231-04 删除），故合并一笔。②**「全修，然后提交」**——本报告 I-1+12 Minor 全修并逐笔提交。推送**未**执行（待用户点名）。〔2027-01-01 复查勘注：合并一笔并未消除该条目的声明↔树错位——只把它压进同一笔，条目层（CHANGELOG「盘前档排程 08:35→08:00」条）仍欠净抵消勘注，已随 2027-01-02 复查修复波③补；见 2027-01-01-max-review-r9-fixwave.md I-1〕

### 在途波 `5a189f8`（先于修复波，避免拆笔声明错位）

- Qwen4-35B-A3B-UD-Q4_K_M/high 换档（CRON_MODEL_ID/LEVEL 两常量）+ case 分档段退役删除 + plist 排程 08:35→08:00（Weekday 1-5 Minute 35→0）+ prompt 四处 8:00 措辞同步。
- **连带闭合 O-4/K1「生产≠提交态 premarket」gap**：本笔提交后 HEAD 即含 08:00 排程与 Qwen4/high，「从提交态重装 launchd 回退盘前档」提醒自本笔起失效。
- **连带作废 M-11**（见修复波D）。

### 修复波A `15663c6`（preflight 测试面：I-1 + M-3）

- **I-1（唯一 Important）**：`test_cli_record_refuses_overwrite_of_existing_receipt` 第二次重跑改**异 context**（追加「碳化硅」）——异 context 令 PF-ID 非幂等，守卫后移（g12b 位：`update_research_file` 之后、`record_load` 之前）时报告先被改写为新 PF-ID、「报告逐字节不变」断言即红。**变异 g12b → 新测试红**（`preflight_id PF-R-OVR-1019fc3f != 665770ac` 报告改写抓出）、还原 sha256 d13bfe64 逐字节一致、复跑 14 绿。
- **M-3**：新增 `test_save_receipt_exists_raises_without_force` 直调 `save_receipt`（已存在路径、force=False）断言 `ReceiptExistsError`+force=True 通道——兜底此前被 main() CLI 预检遮蔽。**变异禁兜底 → 红**（`ReceiptExistsError not raised`）、还原一致、复跑绿。

### 修复波B `1b6c188`（health 检出网：M-1 + M-2）

- **M-1**：模块 docstring 两处「近 48h 运行记录」「窗口 48h」随默认窗 96h 更新（:22 用法块 r8 已更新、这两处漏网）。
- **M-2**：新增 `test_corrupt_db_with_empty_launchd_not_clean`——库损坏×launchd 无行形态，`or db_error` disjunct 是唯一阻止误报「全部干净」的条件。**变异删 disjunct → 红**（「库不可用」断言 False、返回退化「全部干净」单行）、backup 还原〔文件带 M-1 未提交改动、不走 git checkout〕sha256 e26e656d 一致、复跑 14 绿。

### 修复波C `f2493f9`（XC 测试面：M-4 + M-9）

- **M-4**：新增 `test_main_accepts_lowercase_ticker_via_upper_normalization`（小写 cl=f 归一命中 CL=F、dispatch 东财 102.CL00Y）。定稿建议 hg00y，但 HG00Y 主源=sina 链（HISTORY_SOURCE_CHAINS=("sina","eastmoney")）mock 面重，cl=f 走东财 kline 与 crude 测试同构、锁同一 `.upper()` 归一点（等价性注记落测试注释）。**变异删 .upper() → 红**（SystemExit 2「只接受 […]（得到 'cl=f'）」）、还原 sha256 425cfea5 一致、复跑 68 绿。
- **M-9**：fred 幻影测试补断言含新文案半句「或该源历史起点晚于窗起」。**变异删半句 → 红**（not found）、还原一致、复跑绿。

### 修复波D `a76e191`（cron 钉档：M-5/M-6/M-7/M-8/M-10；M-11 作废）

- **M-5**：pin js 补 dst 守卫两道（exit 7）——dst===src 拒原地覆写宿主 config（评审实证 src 传两遍即覆写）、dst 位于仓内拒写（「副本严禁入仓」从头注硬约束+wrapper 路径约定升为脚本级硬闸）。
- **M-6**：wrapper 副本路径加 label 后缀 `provider_config.cron.$LABEL.json`（:93 pin 调用+:95 export 两处同改，头注 :26 同步勘正）——消跨 label 并发共享单一副本「后写者胜」竞态与「日志说 A 实跑 B」名实错位。
- **M-7/M-10**：契约网文本锁两发——TERM trap `kill+wait` 配对子串（r8 M-1 修根行零行为锁，g1 删 wait 曾 0 红；子串取 trap 内整段，:149 主流程单独 wait 不匹配、锁的正是 trap 内那一处）+ run banner `model=${MODEL_FACE}`（f2f1830 生产首验观测面，g7 回退曾 0 红）。
- **M-8**：pin js 行为测试 4 发（node subprocess+夹具信封）——拒 bogus provider exit 5 不落残文件/拒 dst===src exit 7/拒 dst 仓内 exit 7（候选路径 finally 清理）/合法 provider exit 0 注入验证（defaultModelSelection 落位）。
- **M-11 作废**：case 分档覆盖段已随在途波 `5a189f8`（Q-20261231-04）退役删除，锁目标不存在——不补锁。
- **变异四发全灭**（g1 删 trap wait→锁红、g7 删 MODEL_FACE→锁红、禁两道 dst 守卫→两红两绿、禁 providerId 校验→单发红）；还原 backup 字节一致〔两文件带 M-5/M-6 未提交改动、不走 git checkout〕sha256 复核；契约网 9→15 发全绿。

### M-12 勘正（随 docs 笔，沿本报告处置建议「已推送部分不回写历史」）

- r8 报告 §十四 :178「幻影行清理→queue `Q-20261227-01`」勘正为 **`Q-20261227-03`**（queue:448=UBS source 卡 done、:450=幻影行清理 pending，复核坐实）；`0ba7d96` 提交信息层同错号属已推送历史、不回写，勘注已随 r8 报告勘正落盘。

### 未处置项（如实注记）

- **观察 O-1~O-9**：不计级，维持观察（O-1 条件锁 CI 腿弱化/O-2 main except 死代码/O-3 变异口径差/O-6 巨潮覆盖浮动/O-7 记录层轻微不一致/O-8 外部网络故障/O-9 推送后 CI 另核）。**O-4 已随在途波闭合**（见上）。
- **friction 修根候选（§十一.4，沙箱 origin 推送态陷阱）**：任务书模板硬提示 vs 协调者独占二选一，**待用户拍板**，本波未动。
- **推送态**：在途波+修复波四笔+本笔共 9 笔全部未推送，推送待用户点名；推送后按「推后必查 CI 结论步」纪律另核（§〇/O-9）。
- **生产首验窗**：Qwen4/high 首个生产档=12-31 18:10 收盘档；preflight 守卫生产首验待下次 --record 重跑（K6）。

### 修复波验证记录

- 逐笔 `check_commit_health --base 4d638f6 --full --ruff`（含在途波共五笔）全绿。
- **改动级对照**（CHANGELOG 每条声明↔`git show <sha>` hunk 逐条核对）五笔全对上：`5a189f8`（Qwen4 常量/case 段删/plist Minute 35→0×5）、`15663c6`（异 context 碳化硅/save_receipt 直调锁）、`1b6c188`（docstring 96h×2/disjunct 锁）、`f2493f9`（cl=f 归一锁/半句断言）、`a76e191`（dst 守卫×2/label 后缀×2+头注/文本锁×2/js 行为 4 发）。〔2027-01-01 复查勘注：对 5a189f8 本清单漏列 prompt 五处文本改动、未揭示同笔双条目净抵消，「五笔全对上」对该笔系过强声明——见 2027-01-01-max-review-r9-fixwave.md I-1〕
- 变异验证合计 9 发全灭+还原字节一致（A：2 发、B：1 发、C：2 发、D：4 发）；契约网 9→15 发、preflight 13→14、health 13→14、XC 67→68。

---

*证据索引：席 A `/tmp/maxreview-20261231-A/out/`（变异日志/pristine 哈希/变异器/驱动/功能探针）、席 B `/tmp/maxreview-20261231-B/out/`（变异全表/探针表/逐提交健康检查）、席 C `/tmp/maxreview-20261231-C/out/`（prod-facts 只读快照/逐笔对照/登记面）、协调者 `/tmp/.mr-private-20261231/`（coordinator-clues.md K1~K7 / ab-resolution-preflight-guard.md 对照实验）。推送态主检出 SSH 直连复核（`git ls-remote origin main`=6cf883a）。三席沙箱终态 git 干净、变异涉及文件 sha256 与 pristine 逐字节一致、nonet.log 0 行。*