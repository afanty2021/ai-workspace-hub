# 2026-11-30 max 评审生命周期 r3：`d944f39..0787e4c` 三笔（r2 修复波 + Q-05 机械网 + dashboard 清单）

- **处置状态（截至 2026-12-01 r3 修复收口）**：席上 0C/1I/8M → 协调者回源后定稿 **1C/2I/8M**——**R3-C1 机械网对首要目标 queue 只覆盖 38/269 行、现行 27 行错列全在网外、把催生它的 L356 重新弄坏也 rc=0**（协调者在给 queue 加 r3 登记行时发现「行数 38 没变」，追查坐实；席上与协调者 r2 落地时都把「2 表 / 38 行 OK」当成了通过）；R3-I1 机制勘正并扩面、R3-I2 协调者增补、席上 §2「换位③④ 堵住」勘正为没堵住。**全部当日处置完毕**（回收时全部 pending → AskUserQuestion 用户拍板 ⓪①②③ 全修 +「修完即提交并 push」）：①校验器全量重写 = 记录行模式 + 格模型 + CommonMark 围栏 + EOF 告警 + 目录递归（r3-⓪①，`check_queue_tables.py` 48 例、变异 10/10 红·定向）；②渲染器两处空态行补格 + 渲染期形状自检（r3-②b，fix(daily-watch) 单独小笔）；③closeout 表格步三面 + 书写纪律第 4 形态 + `501300.md:61` 转义（r3-②a/c，本地侧）；④Minor 8 条全修（M8 不改史、记 friction-log）。**现行 27 行 queue 归一 dry-run 已过无损校验，覆写待用户确认**（备份路径 `workspace/archive/review-queue-20261201-pre-cleanup.md` 已备；确认前体检行「记录行 269 / 错列 27」为真态、真实 queue 用例红 = 网按设计工作）。本报告随 r3 修复波 fix(review) 笔入库；提交 / push 收口见 CHANGELOG 同日勘注。
- **范围**：`d944f39..0787e4c` 三笔——b682792 fix(review)（r2 修复波 + Q-20261201-05 机械网，16 文件 +605/−22）/ 06ee869 docs（push 收口勘注，2 文件）/ 0787e4c docs(monitoring)（liquidity-dashboard「12-09 三分支图谱观察清单」节，+28 行）。17 文件 +633/−22，均已推 origin/main。
- **评审方式**：单席串行（1308 配额纪律），`general-purpose` 一席 13.3M tokens / 86 次工具调用 / 21 分钟，任务书 `/tmp/review-20261201-r3/taskbook.md`（代码 / 变异 / 文档 / 数字四合一）；主检出只读、禁网（gpy 护栏自证 3/3，`nonet.log` 全程不存在）、实验只在 `/tmp/review-20261201-r3/hub` 克隆（0787e4c）；协调者独立线索 23 条派发前落盘（`/tmp/coordinator-20261130/coordinator-clues-r3.md`），席上交稿后逐条回源 + 自跑探针 7 例（`out/coord_probe.txt`）+ 忽略面全扫（`/tmp/coordinator-20261130/r3_coverage_scan.py`）。

## 结论先行

1. **三笔的声明—树一致性、数字、变异、基线全部亲测成立**：拆笔判别法（改动级）首笔自用即过（b682792 两条 CHANGELOG 条目点名的每个具体改动都在本笔 hunk）；226 md / 331 表 / 4718 行、7 表 / 35 行、-35.3%、-12.34%、9 笔 / 8 笔、22076fc 恰 3 hunk 逐位对上；自称 4 发变异复现红·定向，席上另发 12 发 11 红；克隆基线 1296 passed + 12 skipped + 29 subtests / ruff 净；三笔 `check_commit_health` 全绿。
2. **无 Critical 之外的声明全部成立，但 Q-05 机械网本体有一条 Critical + 两条 Important**——网的主语义（转义 / 反引号 / 多格少格 / BOM / CRLF）正确、当前跟踪面 0 错列；可是 **C1：它对缺省目标 queue 只识别 38 行（14%）**——queue 自 11-07 起行间都有空行、全文件只有 2 个分隔行，校验器按 GFM「表头 + 分隔行 + 连续表体」只认 L7-39 与 L234-238，其余 231 行 `| Q-` 记录行不检，而其中 **27 行格数 ≠ 7 现行存在**（6 格 9 / 8 格 6 / 9 格 11 / 15 格 1），体检行与真实 queue 用例却都报 OK；把 r2 刚修好的 L356 重新弄成双尾拼行，校验器仍 rc=0。①**识别器不按 CommonMark**：围栏字符混用 / 闭合短于开启 / 引用块内表格三种形态下真表格静默免检 rc=0（协调者探针 P-A / P-B / P-E；席上 R3-I1 原表述的机制按规范原文勘正，见 §三）；②**覆盖面只有跟踪面**：closeout 表格步 `git ls-files` 不含未跟踪与 gitignored 面，gitignored 面 652 md / 1354 表实存 16 行错列——15 行是日报渲染器同构缺陷（`generate_daily_report.py:580` 空态行 4 格对 5 列表头，11-05 起 19 份日报）、1 行是**裸竖线第 4 形态 = wikilink 别名竖线**。CHANGELOG「全库首跑…全对齐」的「全库」实为「跟踪面」。
3. **8 条 Minor**：接线渲染面零锁（M1）、BOM 锁单侧（M3）、多文件部分失败丢 issues（M4）、三形态语义偏差未声明（M5，随 I1 修根落限制段）、dashboard「约 25-45bp」实为 24-47bp（M6）、OK 消息文件数口径（M7）、提交信息行号枚举不全（M8）、`\\|` 漏计（M2，随 I1 修根）。
4. **判定**：三笔声明属实、可合并；但 Q-05「机械网」作为裸竖线家族第 3 次复发触发的修根，**对 queue 本身尚未成网**——C1 必修，I1 / I2 同波补齐。

## 一、Findings 总表

| 编号 | 定级 | 落点 | 一句话 | 来源 |
|---|---|---|---|---|
| R3-C1 | **Critical** | `system/scripts/check_queue_tables.py:90-108`（表识别）+ `tests/test_check_queue_tables.py:176-179`（真实 queue 用例空真）+ `workspace_status.py` 体检行 | 缺省目标 queue 269 行 `Q-` 记录行只识别 38 行；现行 27 行格数≠7 全在网外仍报 OK；L356 重新弄坏 rc=0 | 协调者自查（census + 复坏实验） |
| R3-I1 | Important | `system/scripts/check_queue_tables.py:43-46, 84-96` | 围栏跟踪不按 CommonMark（同字符 + 闭合长度 ≥ 开启）+ 引用块表不识别 → 真表格静默免检 rc=0；未闭合围栏后果未声明 | 席上 I1，协调者勘正机制 + 并入 M5 两形态 + P-A/B/E 实证 |
| R3-I2 | Important | `system/skills/research-closeout.md:7`（表格步）+ `tools/daily-watch/scripts/generate_daily_report.py:580` + `wiki/entities/501300.md:61` | 机械网只覆盖跟踪面；gitignored 面 652 md / 1354 表在网外，实存 16 行错列（15 日报同构 + 1 wikilink 别名竖线） | 协调者增补；席上 §2 换位④「堵住」勘正 |
| R3-M1 | Minor | `system/scripts/workspace_status.py:560-577` | collect_status 建议句（`[:4]` 截断 / 「等共 N 行」）与 render_text 行零测试锁 | 席上（M12/M13 全量绿） |
| R3-M2 | Minor | `check_queue_tables.py:43` | 竖线计数正则对「两反斜杠后接竖线」（转义反斜杠 + 真分隔符）漏计 → 真多格行放行 | 席上；协调者 P-F 实证 |
| R3-M3 | Minor | `tests/test_check_queue_tables.py:138-142` | BOM 用例只断言 `issues == []`，utf-8-sig→utf-8 后首表整张失检不红 | 席上（M8 全量绿） |
| R3-M4 | Minor | `check_queue_tables.py:131-142` | 多文件部分失败：先发现的错列未打印即 rc=2 丢弃 | 席上 P6；协调者线索 C8 同 |
| R3-M5 | Minor | docstring 规则段 | 首竖线省略表 / 缩进代码块伪表 / 分隔行列数≠表头三形态偏差未声明 | 席上；随 I1 修根落限制段 |
| R3-M6 | Minor | `workspace/monitoring/liquidity-dashboard.md:99` | 「约 25-45bp」实为 24-47bp（2.15−1.91 / 2.15−1.68）；转抄自 queue Q-20261128-04 同句 | 席上；协调者线索 C12 同 |
| R3-M7 | Minor | `check_queue_tables.py:153` | 缺省 queue 不存在时 OK 消息仍计「1 文件」 | 席上；协调者线索 C9 同 |
| R3-M8 | Minor | b682792 提交信息 | 11-30 报告行号清单写「L3/L6/L31/L337/L400+尾部」，实 8 hunk 含 L377/L391（括注「⑦a 勘正」已含，枚举不全） | 席上；协调者 `-U0` 核 8 hunk |

## 二、Critical / Important 明细

### R3-C1 机械网对首要目标 queue 只覆盖 38/269 行；现行 27 行错列全在网外仍报 OK（协调者自查）

- **queue 的真实结构（事实，`r3_queue_census.txt`）**：全文件只有 2 个分隔行（L6、L233）；自 2026-11-07 起记录行之间都有空行（L40 空 / L41 行 / L42 空……）。校验器按 GFM「表头 + 分隔行 + 连续表体」识别，只认 **L7-39（33 行）与 L234-238（5 行）= 38 行**；其余 **231 行 `| Q-` 记录行不在任何识别区内**。这些行按 GFM 不是表格，但它们是 `workspace_status.pending_queue_rows` 按 `|` 切分消费的记录、也是 AGENTS 协议里「先追加到 review-queue」的那张表的行。
- **现行 27 行格数 ≠ 7，0 行在识别区内**：
  - 6 格 9 行：L322-330（Q-20261125-01..09）「日期 + 状态」并进同一格（`2026-11-25  done；…`）→ GFM 补空、状态列空。
  - 9 格 11 行：L332-341（Q-20261126-01..10）与 L154——结构为 来源 / 日期+拍板批注 / 来源 / 日期 / done，即 **L356 同款双尾拼行**，11-26 那一波就发生了 10 次；GFM 丢弃尾部两格 = 日期与 done 都不渲染。
  - 8 格 6 行：L152 / L158 / L159 / L160 / L166 / L274——状态格写批注后另起一尾 `\| done`（书写纪律「不在行尾追加尾巴」的反模式本身），GFM 丢弃 done 格。
  - 15 格 1 行：L125（Q-20261108-26）——把池表一行（TSM / 台积电 ADR / US / Mega / …）未转义贴进内容格，其后 来源 / 日期 / done 共 8 格全部不渲染。
  - 另 3 行（L354 / L355 / L357）7 格但省略尾竖线（GFM 合法、渲染正常）；校验器按「竖线数 == 表头竖线数」口径若看见会**误报少格**——修根须按格计数，不按竖线数。
- **决定性实验（`r3_demo.txt`）**：临时副本上把 r2 刚修好的 L356（Q-20261128-03）重新追加一组 `来源 / 日期 / done` 尾巴 → `rc=0`「OK：2 表 / 38 行全部对齐」；对照组在识别区内 L30 弄坏 → `rc=1` 只报 L30；两处都坏 → 仍只报 1 行。**网抓不到催生它自己的那一行。**
- **假保证面**：`workspace_status.py` 体检行「queue 表格列数：OK（2 表 / 38 行 / 错列 0）」；`test_real_queue_tables_align` 断言 `tables > 0` 且 `issues == []`——空真（`r3_queue_census`：识别区内 0 行错列恒成立）；CHANGELOG 与提交信息「全库首跑…全对齐」。r2 落地时协调者也把「2 表 / 38 行 OK」当成通过——实施者与评审席同一盲区：克隆无 queue、席上把真实 queue 拷进沙箱跑出「2 表 / 38 行」却未对 269 行总数。
- **为什么是 Critical**：机械网是裸竖线家族第 3 次复发触发的硬规则修根，其缺省路径（queue）静默变瞎、现行 27 行实例、且对家族原形（双尾拼行）零防护；体检行与用例给出的是错误结果「OK」。
- **建议修法（三层）**：① 校验器增「记录行模式」——凡匹配 `^\|\s*Q-\d{8}-\d{2}` 的行按格模型（未转义竖线切分、首尾竖线可选）计格，≠7 即报，并返回「覆盖行数 / Q- 行总数」；缺省 queue 模式两套都跑，体检行显示「记录行 N/N、错列 M」；② 真实 queue 用例改断言 `covered == Q- 行数` 且 `issues == []`；③ 清理现行 27 行（本地侧、覆盖前确认：先备份到 `workspace/archive/`，6 格拆回两格、多尾合并进状态格保留全部批注——与 L356 修法同款，dry-run diff 先看）。可选④ 去掉行间空行使 queue 成为真 GFM 表——改变文件惯例，不建议本波做。

### R3-I1 机械网识别器不按 CommonMark：三种形态下真表格静默免检（rc=0）

- **现象（协调者探针，`out/coord_probe.txt`）**：
  - P-A 混用围栏：```` ```text ```` 开、内容含一行 `~~~`、```` ``` ```` 闭——GFM 代码块到 ```` ``` ```` 结束，其后一张「多一格」错列表**照常渲染并丢尾格**；脚本 `tables=1 issues=0`，后表整张免检。
  - P-B 闭合短于开启：````` ````text ````` 开、内容含 ```` ``` ````、````` ```` ````` 闭——同上，后表免检。
  - P-E 引用块内表格（`> | a | b |` 三行）——GFM 渲染为表；脚本 `tables=0`，不识别。
  - 对照组（裸围栏后的错列表）正常点名 `issues=1`——漏报仅发生在上述三形态。
- **规范依据（CommonMark 0.31.2 §4.5，原文）**：「The content of the code block consists of all subsequent lines, until a closing code fence **of the same type** as the code block began with (backticks or tildes), and **with at least as many** backticks or tildes as the opening code fence.」
- **根因**：`_FENCE` 命中即 `in_fence = not in_fence` 翻转，不记开启字符与长度；表头判定 `lstrip().startswith("|")` 不剥引用块前缀。
- **为什么重要**：本脚本即「裸竖线 / 错列」家族修根的网本体（Q-20261201-05），AGENTS 修根覆盖面硬规则要求「堵不住的形态在方案里写明限制与触发条件」——三种形态既没堵住也没写明；一份文档里只要有一处围栏写法不规整（Markdown 示例嵌套、长围栏包短围栏），其后所有表格都脱离检查且退出码 0，网的承诺静默失效。当前跟踪面 226 文件围栏全部规整成对（席上 `task2_fence_trace.txt`），**属潜在非现行**。
- **席上原表述勘正**：席上 R3-I1 把主形态定为「未闭合围栏到 EOF → 其后表格照常渲染 → 漏报」。按同一节规范原文「If the end of the containing block (or document) is reached and no closing code fence has been found, the code block contains all of the lines after the opening code fence until the end of the containing block (or document).」——未闭合围栏吃到文档尾，其后**没有表格**（全是代码），不构成表格漏报（探针 P-C）；它是另一族缺陷（游离围栏把后文整段变代码，脚本仍 rc=0 且 docstring 未声明），应作为「EOF 仍在围栏内 → 告警 + 限制段写明」处置，不是本条的漏报主形态。
- **建议修法**：围栏跟踪记 `(字符, 长度)`，仅同字符且长度 ≥ 开启的行才闭合；表头 / 表体判定先剥 `> ` 引用前缀；EOF 未闭合 → stderr 告警；docstring 增「已知限制」段（首竖线省略表 / 缩进代码块伪表 / 分隔行列数≠表头 / `\\|`）；每形态 ≥1 例测试 + 变异复验。顺带落 M2（`\\|` 计数：按「前一字符是反斜杠且反斜杠未自身转义」判）与 M5。

### R3-I2 机械网覆盖面只有跟踪面：gitignored 面 652 md / 1354 表在网外，实存 16 行错列（协调者增补）

- **现象（事实）**：
  - `research-closeout.md` 第五查新增表格步原文 = ``git ls-files '*.md' | xargs python3 system/scripts/check_queue_tables.py``——`git ls-files` 只列跟踪文件；同一节词表查是「①跟踪面 `git grep` + ②未跟踪面 `grep -rIn`」双面口径，表格步只有单面。探针 P-D：沙箱里放一个未跟踪的坏表 md，跑该命令 → `rc=0`「OK：331 表 / 4718 行（226 文件）」，坏文件未被点名。gitignored 面（`output/` `wiki/` `workspace/meta/` `hypothesis/` `evidence/` `config/`）更是任何通路都不覆盖——`check_queue_tables.py` 只收文件路径、不收目录。
  - 忽略面全扫（`r3_coverage_scan.py`）：tracked 226 md / 331 表 / 4718 行全对齐（与声明一致）；**ignored 652 md / 1354 表 / 11147 行，错列 16 行**：
    - **15 行 = 日报生产输出同构缺陷**：`output/daily-watch/2026-11|12/*.md`「本周待披露」空态行 ``| 暂无 | N/A | N/A | N/A |``（4 格）对 5 列表头 ``| 代码 | 名称 | 报告期 | 预约披露日 | 备注 |``——渲染器 `generate_daily_report.py:580`（`upcoming_rows.append`），eebe943e（2026-11-05）引入，19 份日报复现（11-05 起）；同函数 L577「已披露」空态行是 5 格、正确。少格 = GFM 补空（备注列空），无信息损失，但是写入方零自检的生产缺陷。
    - **1 行 = `wiki/entities/501300.md:61`**：来源格里的 wikilink 别名 `[[../output/research/R20261111-10-usd-bond-lof|R20261111-10]]` 未转义 → 6 竖线对表头 5，**多格 = GFM 丢弃尾部单元格 = 摘要格整格消失**（与 L356 丢 done 格同一损害类）。这是裸竖线**第 4 形态**——friction-log 11-28 条三形态枚举（数学绝对值 / 正则 / 双尾拼行）与 closeout 书写纪律都没列 wikilink 别名竖线；忽略面表格行内该形态命中仅此 1 处。
- **声明面**：CHANGELOG「queue 表格列数机械网」条目与 b682792 提交信息「全库首跑…226 md / 331 表 / 4718 行全对齐」——「全库」实为「跟踪面」，声明过宽（R2-I1「声明超前树」同族的弱形态，dated 勘注即可，不改史）。
- **席上勘正**：席上 §2 修根覆盖面对靶表「换位④ 未跟踪 md = 堵住（未跟踪面靠收尾手跑命令）」不成立——收尾手跑命令本身就是 `git ls-files`。席上从克隆评审、按任务书只读 queue / friction-log 两个本地侧文件，gitignored 面不在其视野，属评审基建的已知盲区而非席上疏漏。
- **为什么重要**：修根覆盖面硬规则 ③换位形态（同类错误换文件 / 通路 / gitignored 本地侧）未覆盖，且不是潜在形态——**今天就有 16 行实例、其中 15 行每天随 18:10 cron 新增一份**。
- **建议修法（三腿）**：a) closeout 表格步改三面（跟踪 + 未跟踪 + 显式声明的 gitignored 目录），CLI 增目录递归；b) 渲染器 L580 补第 5 格 + **渲染期自检**（生成的每张表每行竖线数 == 表头，测试锁）——写入方自检才是生成面的真修根，历史 19 份日报不改史；c) `501300.md:61` 改 `\|`（本地侧）+ 书写纪律补「wikilink 别名竖线」第 4 形态 + CHANGELOG「全库」dated 勘注。

## 三、协调者回源（坐实 / 勘正 / 升级 / 增补）

| 席上条目 | 协调者处置 | 依据 |
|---|---|---|
| R3-I1「未闭合围栏后表格照常渲染」 | **机制勘正**：未闭合围栏吃到文档尾、其后无表格（P-C）；真漏报主形态 = 混用 / 短闭合 / 引用块表（P-A / P-B / P-E）；EOF 未闭合降为「告警 + 限制段」子项 | CommonMark 0.31.2 §4.5 原文两段；`out/coord_probe.txt` |
| R3-M5 三形态「未声明」 | **部分升级**：引用块表与短闭合并入 I1（真漏报实例）；首竖线省略 / 缩进伪表 / 分隔行列数留 M5（限制段） | P-B / P-E |
| §2「换位④ 未跟踪面 = 堵住」 | **勘正为没堵住** + **增补 R3-I2** | P-D `rc=0` 不点名；忽略面全扫 16 行 |
| §2「换位③ gitignored 本地侧（queue）= 堵住」、§6「真实 queue 2 表 / 38 行」 | **勘正为没堵住 + 增补 R3-C1**：席上把真实 queue 拷进沙箱跑出「2 表 / 38 行」却未对 269 行总数；识别区外 231 行、现行 27 行错列 | `r3_queue_census.txt` / `r3_demo.txt` |
| **R3-C1（协调者自查）** | **增补 Critical**：发现路径 = 给 queue 加 r3 登记行后校验器仍报「38 行」→ census → 复坏实验 | 同上 |
| R3-M1 零锁 | **坐实**：测试文件 grep `collect_status` / `render_text` / `等共` / `queue 表格列数：` = 0 命中（3 例接线只锁函数层） | `tests/test_check_queue_tables.py` |
| R3-M3 BOM 单侧 | **坐实**：L142 仅 `check_file(path)[2] == []` | 读码 |
| R3-M8 行号枚举 | **坐实**：`-U0` 8 hunk = L3/6/31/337/377/391/400/405 | `git show b682792 -U0` |
| 承诺账 #16「首跑 5 行中 r2 报告两行不可复验」 | **补核**：两行当时确系未跟踪态——按 closeout 命令（`git ls-files`）本就扫不到，当日首跑用的是另一条命令；即 R3-I2 的直接证据 | P-D |
| 「pending_queue_rows 交互无新缺陷」 | **坐实**：真实 queue 3 条 pending 均裸 `pending`、计数 = 3；「pending（批注）」掉计数系既有行为 | 席上 task2 §D |
| 「协调者基线文件截断至 60%」 | 非问题：席上读取时后台全量仍在跑；终值 1296+12+29 / ruff 净与席上一致 | `out/coordinator_baseline_full.txt` |
| 席上变异事故（双实例并发致树一度处于变异态） | **坐实已复原**：hub HEAD=0787e4c、`status` 干净、脚本 sha256 == HEAD blob、`nonet.log` 不存在 | `coord_probe.py` 尾段 |

协调者线索账：派发前 23 条，席上命中 11（C1=M2、C3/C5=M5、C8=M4、C9=M7、C12=M6、C18 元钉双向、C13 / C22 / 22076fc hunk 对账）；席上独有 4（M1 渲染面零锁、M3 BOM 单侧、M6 首竖线省略变异零锁、M8 行号枚举）；协调者独有 3（**R3-C1 queue 记录行 86% 不在网内 + 27 行现行**、**R3-I2 覆盖面缺口 + 日报渲染器缺陷 + wikilink 别名第 4 形态**、围栏混用 / 短闭合真漏报的机制勘正）。协调者 C7（pending 精确匹配）席上实测为既有行为非本波引入；协调者自查两次口径错误已自纠：首版 awk 取空末格误判「无 pending 行」、首版拆格脚本默认行尾有竖线把省略尾竖线的 3 行误算 6 格。

## 四、修根覆盖面对靶表（协调者定稿版；同族 = 错列 / 裸竖线表格行）

| 形态 | 判定 | 证据 |
|---|---|---|
| 字面：行内裸竖线（数学绝对值 / 正则） | 堵住（跟踪面） | M1 / M3 红；全库 0 错列 |
| 换位①：行尾追加第二组尾巴（L356） | 堵住 | test_double_tail_row |
| 换位②：code span 内竖线 | 堵住 | test_pipe_inside_backticks |
| 换位③：gitignored queue 文件 | **没堵住（R3-C1）**：只识别 38/269 行，现行 27 行错列在网外 | `r3_queue_census.txt` / `r3_demo.txt` |
| **换位③b：queue 记录行间空行 / 单表头多块（11-07 起惯例）** | **没堵住，现行 27 行** | 同上 |
| **换位③c：记录行省略尾竖线（GFM 合法）** | 校验器口径会**误报**少格 | L354 / L355 / L357 |
| **换位④：未跟踪 md（新报告未 add）** | **没堵住** | P-D：closeout 命令 rc=0 不点名 |
| **换位⑤：gitignored 生成面（output/daily-watch）** | **没堵住，现行 15 行** | 渲染器 L580 空态行 |
| **换位⑥：gitignored 知识卡面（wiki/entities 等）** | **没堵住，现行 1 行** | 501300.md:61 wikilink 别名竖线 |
| **换位⑦：围栏混用 / 短闭合后的表** | **没堵住** | P-A / P-B |
| **换位⑧：引用块内表格** | **没堵住** | P-E |
| 换位⑨：列表项内表格 | 堵住 | lstrip 识别 |
| 换位⑩：未闭合围栏到 EOF | 不构成表格漏报；游离围栏本身静默 | P-C + §4.5 原文 |
| 两反斜杠后接竖线（转义反斜杠 + 分隔符） | 没堵住（现行 0 实例） | P-F |
| 首竖线省略表 / 缩进伪表 / 分隔行列数≠表头 | 堵不住、未声明 | 席上 task2 §C |
| pending_queue_rows 交互 | 无新缺陷 | task2 §D |

## 五、变异表（席上 16 发，`out/task4_mutations.txt`；协调者探针 7 例）

席上：M1-M4 自称四发全部复现红·定向；M5 等价发（表头计数改用分隔行，良表恒等）；M6 首竖线省略变异零锁、M8 utf-8-sig→utf-8 零锁（R3-M3）、M12 建议句截断零锁、M13 render_text 漂移零锁（R3-M1）——四发全量复判均绿（1296+12+29）；M7 / M9 / M10 / M11 / M14 红·定向；M15 / M16 元钉双向红·定向且 token 测试不误红。每发 sha256 拷回一致。

协调者探针：P-A 混用围栏漏报、P-B 短闭合漏报、P-C 未闭合免检（语义上与渲染一致）、P-D 未跟踪面不覆盖、P-E 引用块表不识别、P-F `\\|` 多格行放行、对照组正常点名。

## 六、承诺账（仅非真修 / 补核行；全表 23 行见席上 `report.md` §1）

| # | 声明 | 状态 | 说明 |
|---|---|---|---|
| 16 | 「全库首跑抓出 5 行」 | 部分实证 → **声明过宽** | 可入库面 3 行旧树复现；r2 报告两行当时未跟踪（当日用另一命令扫出）；「全库」= 跟踪面，gitignored 面 16 行未扫（R3-I2） |
| 19 | 「终验 1297+11+29」 | 坐实 | 克隆 1296+12（真实 queue 用例 skip），拷入真实 queue 复现 1297+11 |

其余 21 行真修。拆笔判别法（改动级）：b682792 16 文件 +605/−22，两条 CHANGELOG 条目点名的 README L403、四文件 L64 / L113、closeout 词表、EXP L99 / L127、11-30 报告 8 hunk、11-22 r3 L11、DATA-SOURCES 15:05 句全部在本笔 hunk；06ee869 两文件各 1 hunk；0787e4c 单文件 +28。

## 七、Strengths（席上逐条亲测，协调者对账一致）

1. 数字全对上：226 / 331 / 4718（0787e4c 树）、旧树 3 行复现、dashboard 7 表 / 35 行、-35.3% / -12.34% 复算、9 笔 / 8 笔 / 六笔、22076fc 恰 3 hunk、registration 11→12 collect = 12。
2. 自称 4 发变异全部复现红·定向；另 12 发 11 红；每发 sha256 拷回一致、树干净。
3. 拆笔判别法（改动级）首笔自用即过。
4. 五文档 15:05 句逐字一致（sha256 同一）；元钉双向锁实证（文档侧 / 常量侧各自单点红、token 测试不误红 = 分层正确）。
5. FFFD 三笔 19 blob 全 0；README `.locks` 行与 `_series_lock` 逐项吻合；第五查两命令 12 词一致含新三词，「停等」无 live 残留复核成立。
6. as-of 自查兑现：本波自己引入的 bare 状态句 6 分钟后在 06ee869 自我抓出并 dated 追记。
7. 基线：克隆 1296 + 12 + 29 / ruff 净；`check_commit_health --base d944f39 --ruff` 三笔全绿。

## 八、拍板包（2026-12-01 用户已拍板：⓪①②③ 全修 + 修完即提交并 push，当日执行；⓪③ 的 27 行覆写待确认）

- **r3-⓪（R3-C1 修根，必修，推荐三层全做）**：① `check_queue_tables.py` 增「记录行模式」——匹配 `^\|\s*Q-\d{8}-\d{2}` 的行按格模型（未转义竖线切分、首尾竖线可选）计格，≠7 即报，返回「覆盖行数 / Q- 行总数」；缺省 queue 两套都跑；`workspace_status.check_queue_table_columns` 接线显示「记录行 N/N、错列 M」；② `test_real_queue_tables_align` 改断言 `covered == Q- 行数` 且 `issues == []`（加夹具用例：行间空行的记录行被弄坏必红——即本次复坏实验的测试版）；③ 清理现行 27 行（本地侧 queue，覆盖前确认：先备份 `workspace/archive/review-queue-20261201-pre-cleanup.md`，dry-run diff 先看后执行；6 格拆回两格、多尾合并进状态格保留全部批注，与 L356 修法同款）；CHANGELOG「全库首跑…全对齐」与 r2 报告「queue L352/L356 四行…」口径 dated 勘注为「跟踪面 + 识别区内」。可选④ 去掉行间空行使 queue 成真 GFM 表（改惯例，不建议本波）。
- **r3-①（R3-I1 修根，推荐）**：围栏跟踪记 `(字符, 长度)`、同字符且长度 ≥ 开启才闭合；表头 / 表体判定剥 `> ` 前缀；EOF 未闭合围栏 stderr 告警；docstring 增「已知限制」段（首竖线省略表 / 缩进代码块伪表 / 分隔行列数≠表头）；`\\|` 计数修正（M2）；每形态 ≥1 例测试 + 变异复验（≥6 发）。
- **r3-②（R3-I2 修根三腿，推荐全做）**：a) `check_queue_tables.py` 增目录递归，closeout 表格步改三面（跟踪 + 未跟踪 + 显式声明的 gitignored 目录：`output/daily-watch/ wiki/ workspace/meta/ hypothesis/ evidence/ config/`），命令实跑一次清零现行 16 行；b) `generate_daily_report.py:580` 空态行补第 5 格 + 渲染期自检（每张表每行竖线数 == 表头）测试锁——fix(daily-watch) 单独小笔，CHANGELOG 条目同笔，历史 19 份日报不改史；c) `501300.md:61` 改 `\|`（本地侧）+ closeout 书写纪律补「wikilink 别名竖线」第 4 形态 + CHANGELOG「全库」dated 勘注。
- **r3-③（Minor 8 条，推荐全修）**：M1 补 collect_status 截断 / render_text 2 例；M3 BOM 用例加 `tables == 1`；M4 失败前先冲刷已累计 issues；M5 / M2 随 ①；M6 dashboard「约 25-45bp」→「约 24-47bp」（入库面，随收口小笔）+ queue Q-20261128-04 同句勘注（本地侧）；M7 OK 消息跳过文件不计入；M8 不改历史，记 friction-log「提交信息行号清单列 hunk 数」。
- **提交 / push**：落工作树等点名（推荐）；b) 渲染器修复含代码，按本仓契约 fix(daily-watch) 与 CHANGELOG 同笔，提交后跑逐提交健康检查。

## 九、收尾验证（报告落盘时）

- 本报告全部表格过 `check_queue_tables.py`（单元格内竖线一律 `\|`）；U+FFFD 扫描 0；席上沙箱 hub 还原 0787e4c（HEAD 一致 / status 干净 / 脚本 == HEAD blob / 零外联）。
- 协调者证据：`/tmp/coordinator-20261130/r3_queue_census.{py,txt}`（269 行 / 38 识别 / 27 真错列 / 3 省略尾竖线）、`r3_demo.{py,txt}`（L356 复坏 rc=0 对照 L30 rc=1）、`r3_coverage_scan.py`（忽略面 652 md / 16 行）、`r3_queue_cells.py`（L152 / L125 逐格）；评审沙箱 `out/coord_probe.txt`（P-A…P-F + P-D）。
- 被评文件本轮零改动；r3 登记行 Q-20261201-06 已入 queue（pending）；`workspace/monitoring/liquidity-dashboard.md` 已随 0787e4c 入库，M6 勘正待拍板。
