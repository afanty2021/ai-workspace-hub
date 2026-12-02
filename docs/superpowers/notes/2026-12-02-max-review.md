# 2026-12-02 max 评审：`0787e4c..b2712d3` 六笔（11-30 生命周期 r3 修复波对靶复查 + 收口两笔 + 康方 / Nomura 两笔）

- **处置状态（截至 2026-12-02 评审回收）**：两席串行回收，协调者逐条回源后定稿 **0C / 4I / 16M**——A 席（代码 + 变异 + 六笔承诺账）席上 0C/2I/5M → 回源 2I/6M（R4-M3 机制勘正、R4-M6 协调者增补）；B 席（研究文档数字重导）席上 0C/3I/9M → 回源 2I/10M（R4B-I1 降级 Minor、R4B-I3 协调者一手源坐实）。**全部 pending 待拍板**（处置范围与提交方式见「拍板包」；登记 queue Q-20261202-05）。〔2026-12-02 处置收口：用户拍板**全修 ①-⑦ + 按关注点拆笔提交、不 push**，当日执行完毕——①→`a691974` fix(daily-watch)（`table_cell`/`table_row` 17 处裸插值 + `check_table_shapes` 运行期自检 + 测试 4→23 例；变异 12 发 12 红·定向 + 对拍 harness 15 section 逐字节相同）；②⑤→`2a4f809` fix(review)（closeout 面② `output` + 三面覆盖自证句；校验器五处补强、测试 48→59 例；变异 15 发 15 红·定向，真实 queue 记录行 274/274）；③④→`5f0a83e` docs(wiki)（入库卡 dated 勘误 + #18/#21 标签 + 核心判断 1 拆句；③ 的本地侧扩散面 7 文件 + piotroski 围栏不随笔）；⑥→`6b60222` docs(profile)（康方观察行三处替换、hunk 隔离暂存；报告 6 处 + 实体页 1 处 + queue Q-02 状态格勘注落本地侧）；⑦ 本地侧卫生已落（piotroski 围栏转义、queue Q-02 口径勘注），R4B-M8 随 ③④ 笔；**R4B-M9 经协调者核实后不采纳**（源页只把深南列为国产替代载体，生益／旭创是「全球 AI 供应链标的」，两实体页 concepts 与概念卡 related 不动）。逐提交健康检查 --full --ruff（base=b2712d3）四笔全绿：1342→1353 passed + 12 skipped + 29 subtests、ruff 0 错、红 0 笔。本报告随本收口笔入库（第五笔 docs）。并行会话在途的迈威批（CHANGELOG／`research-profile.md`／EXP-08-01、09-01／`append_frontmatter.py` 等）按 hunk 隔离未卷入；push 待用户点名。〕
- **范围**：`0787e4c..b2712d3` 六笔——7dd3704 fix(daily-watch)（渲染器财报两表空态 / 关闭态行补格 + 形状测试 4 例，3 文件 +71/−2）/ d66f756 fix(review)（r3 修复波主体：`check_queue_tables.py` 全量重写 158→309 行、`workspace_status.py` 接线、48 例、closeout 三面、r3 报告入库、dashboard 勘正，8 文件 +618/−112）/ a2b36ba、0f61663 docs（CHANGELOG dated 括注，各 1 文件）/ 202e61e docs(profile)（康方生物 9926.HK 观察行·四模块第 83 次，1 文件 +2）/ b2712d3 docs(wiki)（EXP-20261111-03 并入 Nomura 行 + `_index.md`，2 文件 +19/−8）。13 文件 +710/−122；前四笔已推 origin，后两笔截至回收时未推。主检出里并行会话在途的未提交改动（迈威生物 R20261202-02 批：profile 行 / EXP-08-01、09-01 卡 / `append_frontmatter.py` / CHANGELOG）不在本轮。
- **评审方式**：两席串行（1308 配额纪律），`general-purpose` 两席——A 席 8.8M tokens / 87 次工具调用 / 30 分钟，B 席 4.5M tokens / 52 次 / 16 分钟；任务书 `/tmp/review-20261202-{code,docs}/taskbook.md`。沙箱两席各一个克隆（b2712d3）并**叠加 gitignored + 未跟踪本地侧面 727 文件**（真实 queue、历史日报、wiki 本地卡、研究报告——补 r3「克隆无本地侧面」盲区），禁网护栏 gpy 两席 4/4 自证、`nonet.log` 全程不存在（B 席另按有界规则用 exa 联网抽查 6/12 次，无东财域）。协调者派发前独立线索 24 条落盘（`/tmp/coordinator-20261202/coordinator-clues.md`），席上交稿后逐条回源 + 自跑探针（`/tmp/coordinator-20261202/probe_A.py` → `out/probe_A.txt`；R4B-I3 另做一手源检索 2 次）。干净克隆基线 1323 passed + 12 skipped + 29 subtests / ruff 净；六笔 `check_commit_health --ruff` 全绿。

## 结论先行

1. **六笔的声明—树一致性、数字、变异、基线全部亲测成立**：拆笔判别法（改动级）六笔全过（两笔 fix 条目点名的每个具体改动都在本笔 hunk；202e61e / b2712d3 点名「不随本笔」的路径 `check-ignore` 全中）；7dd3704 / d66f756 numstat 逐笔吻合；自称「变异 10 发全红·定向」10 发等价物全部复现红·定向，席上另发 9 发 7 红 2 零锁；真实 queue 记录行 273 == 独立计数 273、错列 0、体检行 OK；跟踪面 227 md / 335 表 rc=0；`rebuild-index` dry-run 三类 changed:false；康方行 60+ 可复算数字绝大多数逐位通过（Summit 持股五值互洽、持股序列 1,000 万 + ~2,150 万 + 533,617 = 32,057,147），勘误链三处一致无残留，谱系 / 首例声明坐实，观察行契约硬项全过（82→83 连续、触发器 T1-T7 引用式全覆盖、preflight 四件套一致）。
2. **r3 findings 处置账**：R3-C1 / I1 / I2c / M1 / M2 / M3 / M6 / M7 真修；**半修四处**——I2b 渲染器「写入方自检」只落财报两表（R4-I1）、I2a「三面」目录清单未覆盖 output 其余生成面（R4-I2）、M4 读失败路径冲刷零锁（R4-M5）、M5 限制段不全（R4-M2）。
3. **Important 四条**：两条修根覆盖面折损（R4-I1 / R4-I2，现行均无错误读数）+ 两条文档事实面（R4B-I2 交叉等级标签超配、**R4B-I3 旭创 H 股代码本仓记错**——协调者按港交所配发结果公告坐实，06809.HK 实为澜起科技）。
4. **判定**：六笔声明属实、可合并；修根面两处覆盖折损与旭创代码勘误建议同波处理。

## 一、Findings 总表

| 编号 | 定级 | 落点 | 一句话 | 来源 |
|---|---|---|---|---|
| R4-I1 | **Important** | `tools/daily-watch/scripts/generate_daily_report.py` L270-272 / L303-306 / L424 / L544-553 / L923-927 / L1250 | 写入方自检只锁财报两表三态；数据驱动格（股票名 / 假设标题 / 来源名）带竖线零防护，harness 实测 4 张表可产错列，生产渲染路径无运行期断言——r3 拍板包 ②b 原文是「生成的每张表」 | A 席；协调者复核 harness + ②b 原文 |
| R4-I2 | **Important** | `system/skills/research-closeout.md` 表格步面② | 目录清单六项之外还有 344 个 gitignored md 在网外（`output/research` 267 / sector-rotation 26 / masters 18 / screen 17 / wyckoff 9 / ingest 2 / 顶层 5），且未写明限制；现行错列 0；收口步自己的主产物（研究报告）恰在面外 | A 席；协调者普查复现 |
| R4B-I2 | **Important** | 源页 `wiki/sources/2026-12-02-nomura-china-ai-2027-2028.md:94`（本地侧）+ 卡 `EXP-20261111-03:98`（#18 行） | 阿里 -22% / 腾讯 -12% 分项仅雪球单源（raw:131），众力只有合计 -15%（raw:141），却与合计同格挂「双源印证（雪球+众力）」、卡行级「三源转述（分化数字获第四源独立印证）」 | B 席；协调者 raw 复核 |
| R4B-I3 | **Important** | 实体页 `wiki/entities/300308.md:6/:38`、深研 `output/research/2026-11-11-zhongji-innolight-300308-deep-research.md:20/:45`、股票池 `config/daily-watchlist-watchlist.md:57` 备注、主题暴露矩阵、Nomura 源页 :18/:40/:103/:126、10 份 preflight 回执（均本地侧）；入库卡 `EXP-20261111-03:157`（以「本仓深研」名义） | 旭创 H 股代码正确 = **03308.HK**（港交所配发结果公告 2026-07-29「股份代號 3308」+ 公司公告 2026-074 + 中期业绩公告三处一致）；本仓 11-11 深研记的 06809.HK 是**澜起科技**（2026-02-09 上市）；源页「按本仓深研口径」把默认值压在错误侧 | B 席；协调者一手源坐实 |
| R4-M1 | Minor | `system/scripts/check_queue_tables.py:69` + `tests/test_check_queue_tables.py:377` | 记录行前缀形态漏网（加粗 / 反引号 / 无首竖线 / 列表前缀）；用例「总数」正则与实现同构，「记录行 N == Q- 行总数」不是独立口径 | A 席 |
| R4-M2 | Minor | 同上 docstring「已知限制」段 | 五处语义偏差未声明：表体行省略首竖线即终止识别、`- \|` 与 `> - \|` 形态不识别、≥4 空格缩进围栏被当开关、`splitlines()` Unicode 行界宽于 GFM、「伪表不校验」措辞与实现不符 | A 席 |
| R4-M3 | Minor | 同上 `_expand` L240-247 | 不可读目录：`rglob` 吞 PermissionError → 显式目录自身不可读报「OK：0 表 / 0 行（0 文件）全部对齐」rc=0、子目录不可读静默跳过（真机 chmod 000 复现）。**席上原表述「traceback 退出 1」勘正** | A 席发现；协调者勘正机制 |
| R4-M4 | Minor | `generate_daily_report.py:580` 注释 + `tests/test_daily_report_table_shape.py:4` docstring | 「19 份日报」实为 15 份 / 15 行（提交信息与 CHANGELOG 写 15 正确；r3 报告 L69 / L140 的 19 被抄进新注释） | A 席 |
| R4-M5 | Minor | `tests/test_check_queue_tables.py` | 零锁变异两处：记录行正则否定前瞻摘除 / 读失败路径 `_flush` 摘除 | A 席 |
| R4-M6 | Minor | `check_queue_tables.py:205-210` + `_summary` | 表体内同一条坏记录行产生 RowIssue + RecordIssue 两条，汇总「红：2 行错列（1 表 / 1 行…）」、体检行「错列 2」——1 行报 2 | 协调者增补 |
| R4B-I1（降级） | Minor | 源页 :82 + 卡 :63（#21 行） | #21「三源一致 + 封面原文」实为封面一手 + sanhuba + 智通（雪球 / 众力无）——按源页 L78 自定义「或含封面 / 众力」成立，但易被读成三份转述；建议改「封面一手 + 双源转述」 | B 席；协调者降级 |
| R4B-M1 | Minor | `workspace/research-profile.md:156`（入库） | 观察行「待观察：」段混入时点项（HARMONi-3 OS 期中 = T1、非鳞 ~1,000 例 = T2）与已解决旧项（「25.0 亿 vs 15 亿差 ~10 亿待回源」已被同行勘注解决） | B 席 |
| R4B-M2 | Minor | 报告 :52 + `wiki/entities/9926.md:43`（本地侧） | 「8 款获批」表头列 7 款（曼多奇标 NDA 受理中） | B 席 |
| R4B-M3 | Minor | 报告 :40（本地侧） | 「3,2057 万股」千分位错位（字面 = 3.2 亿股） | B 席 |
| R4B-M4 | Minor | 报告 :62 / :77 + profile 行（入库） | 「12-01 Summit +92%」实为美东 11-30 会话（前收 ~$10.63 → $20.41）；报告自身 11-30→12-01 = $20.41→$22.87 = +12.05%，北京日历口径可辩护但未注明 | B 席 |
| R4B-M5 | Minor | 报告 :181（本地侧） | 「盛科 / 百济同族」不成立（EXP-20261108-01 无百济；报告自身 :32 把百济定为盈利后极） | B 席 |
| R4B-M6 | Minor | 报告 :186 + profile 行（入库） | 息差 -1.60pp 的分母（CN10Y 锚值 / as-of）未写明 | B 席 |
| R4B-M7 | Minor | 报告 :106（本地侧） | 借款利率「@ LPR-10~-32bp（1.0-3.2%）」两口径并置不自洽 | B 席 |
| R4B-M8 | Minor | 卡 :43（入库） | 核心判断 1 主句把 Nomura 打包进「2027 年 $1.2T-1.68T 仍有分歧」集合（Nomura 行只有中国 CNY 口径） | B 席；协调者派发前线索同向 |
| R4B-M9 | Minor | `wiki/entities/600183.md` / `300308.md` concepts 字段 + 概念卡 related（本地侧） | 两实体页到「国产替代」概念卡不可达（仅 002916 可达） | B 席 |

## 二、Important 明细

### R4-I1 渲染器写入方自检只锁两表三态；数据驱动格竖线零防护

- **现象**：`tests/test_daily_report_table_shape.py` 4 例只对 `render_earnings_sections` 的关闭 / 空 / 有数据三态逐行数格。渲染器其余硬编码行与全部数据驱动格（key_movers / other_movers 的 name 与 summary、跨资产 name、假设 title、新鲜度 ticker / source）都是裸插值；harness 让名称带竖线 → key_movers 8≠7、other_movers 6≠5、earnings 6≠5、假设表 6≠5、新鲜度表 5≠3。全文件 `assert` 0 处、`build_report` 无形状检查。
- **为什么重要**：r3 拍板包 ②b（r3 报告 L69 / L140）原文「渲染期自检（生成的每张表每行竖线数 == 表头，测试锁）」，实现收窄到两表；数据格带竖线的同族形态既没锁也没声明（修根覆盖面硬规则·换位形态）。提交信息与 CHANGELOG 如实写了窄口径，不是虚报，是对拍板包的半修。
- **建议修法**：数据驱动格在拼表前统一转义竖线（`str(cell).replace("|", "\\|")`）+ 形状锁扩到全部生成表（含带竖线夹具）；`build_report` 收尾对全部生成表逐行 `count_cells` 对表头，违规 stderr 点名（不建议直接 abort——日报 cron 不能因一格脏数据整份不出）。

### R4-I2「三面」之外还有 344 个 gitignored md 在网外，未写明限制

- **现象**：普查 tracked 227 / untracked 0 / ignored 628；三面（缺省 queue + `git ls-files -co --exclude-standard` + 六目录 `output/daily-watch wiki workspace/meta hypothesis evidence config`）之外 344 个全在 `output/` 其余子目录。面外实跑校验器错列 0（现行非实例）；`check_queue_tables.py output`（整目录 384 文件 / 1169 表 / 10162 行）只报 15 行已知历史空态行。
- **为什么重要**：研究报告是收口步自己的主产物、每日写入、表格密集，恰在面外；r3-I2 的 16 行实例就是同族生成面。修根覆盖面硬规则要求堵不住须写明，closeout 表格步两样都没做。
- **建议修法**：面② `output/daily-watch` → `output`（零额外成本），并把普查口径写进 closeout（「三面 = 跟踪 + 未跟踪 + gitignored 全量，面外应为 0」）。

### R4B-I2 阿里 / 腾讯分项单源挂双源标签

- **现象**：raw:131（雪球）「BAT 合计 -15%（阿里 -22%、腾讯 -12%）」；raw:141（众力）只有合计 -15%。源页 :94 把分项与合计同格标「双源印证（雪球+众力，独立转述）」；卡 #18 行级「三源转述（分化数字获第四源独立印证）」把分项一并涵盖。
- **为什么重要**：逐数字交叉等级是这张卡方法论卖点，分项恰是被引用概率最高的数字（「阿里 -22%」）。
- **建议修法**：源页 :94 拆两行（合计 = 双源；分项 = 单源·雪球）；卡 #18 分项后加「（分项单源）」。

### R4B-I3 旭创 H 股代码本仓记错（06809.HK → 03308.HK）

- **一手源（协调者检索）**：hkexnews 2026/0729《最終發售價及配發結果公告》（2026072901630_c）——中際旭創「股份代號 3308」、開始買賣 2026-07-30、發售價 980.00 港元、54,500,000 股；cninfo 公司公告 2026-074「股票代号为 3308」；中期業績公告「股份代號：3308」。**06809.HK = 瀾起科技**（etnet 上市日期 09/02/2026；新浪港股 06809 澜起科技）。
- **扩散面**：本仓 11-11 深研 R20261111-08 把日期 / 发售价 / 募资额都记对、代码记错，随后进了实体页 300308 的 ticker 字段与摘要、主题暴露矩阵、股票池备注「H 股 06809 同步观察」、Nomura 源页 frontmatter 与待验证 #1（「转述值疑为错排…按本仓深研口径」）、10 份 preflight 回执；入库卡 b2712d3 L157 以「06809.HK（本仓深研）」记录冲突（诚实挂待验证，未定取舍）。仓内反证早已存在：`output/daily-watch/2026-11/2026-11-27-premarket.md:69` 用的是 03308.HK。
- **为什么重要**：ticker 字段是 preflight / 检索的机器可读锚，错码会持续繁殖；股票池备注若被执行，「H 股同步观察」会盯到澜起科技。
- **建议修法**：实体页 ticker 06809.HK→03308.HK + 摘要勘注；深研报告 dated 勘注；股票池备注、主题暴露矩阵同改；Nomura 源页 ticker + 待验证 #1 关闭（dated）；入库卡 L157 补 dated 勘误；preflight 历史回执不改史。教训同「ticker 必先一手源核验」族（兆易 603986 后第 2 次）——「本仓深研」不是一手源。

## 三、协调者勘正与增补

- **R4-M3 机制勘正**：席上以 monkeypatch 推「PermissionError 直穿、traceback、退出 1」，并注「沙箱 root 致真机不可复现」；协调者在真机（uid 501 / Quant-3.11）chmod 000 复现——`pathlib` 3.11 的 `rglob` 吞 PermissionError，显式目录自身不可读报 OK rc=0，父目录可读而子目录不可读时静默跳过（仅文件数可察觉）。真形态是静默放行（空真），非报错。
- **R4-M6 增补**：同一条坏记录行双重计数（证据 `out/probe_A.txt` P4）。
- **R4B-I1 降级**：源页 L78 定义原文允许封面 / 众力计入三源，标签按页内自定义成立；保留为措辞建议。
- **席上「19 份日报」口径**：r3 报告 L69 / L140 的 19 系当轮误差，修复波抄进新注释（R4-M4）；历史报告不改史。

## 四、待观察与范围外

- **渲染器修复的生产验证点**：截至回收时修复后尚无收盘日报（`2026-12-02-premarket.md` 08:36 不含财报两表；最近含空态行的是修复前的 `2026-12-01.md`）。12-02 18:10 档收盘日报出稿后核「本周待披露」空态行 = 5 格。
- **本地侧卫生（非六笔 finding）**：`wiki/raw/2026-12-01-piotroski-f-score.md:1475` 有 PDF 抽取垃圾行 `~~~~~`，按 CommonMark 是真围栏开启 → 其后 495 行在 GFM 渲染里是代码块，三面扫描会持续点名。
- **范围外顺带**：queue Q-20261202-02 合计口径「三源 4 / 双源 11 / 单源 6 / 作者加工 1」与源页现行逐行标签重数（三源 3 / 双源 14 / 单源 7）不符；该行「未提交」句无句内 as-of。
- **离线无法验证**：康方涨幅排行全组 / 百济 PS-TTM 8.5x / 卖方目标价与一致预期 / 分位三值 / 沽空与南向 / OCF 与现金借款 / CN10Y 锚；归一备份（`.hub-backups/` 未入沙箱）；origin 推送状态（禁网，采信 CHANGELOG）。

## 五、拍板包（pending）

| 包 | 内容 | 对应 |
|---|---|---|
| ① | 渲染器：数据驱动格统一转义竖线 + 形状锁扩到全部生成表（带竖线夹具）+ `build_report` 收尾运行期自检（stderr 点名不 abort）；「19 份」注释改 15 | R4-I1、R4-M4 |
| ② | closeout 面② `output/daily-watch` → `output` + 写明「面外应为 0」普查口径 | R4-I2 |
| ③ | 旭创 H 股代码勘误波（实体页 / 深研 / 股票池备注 / 主题暴露矩阵 / Nomura 源页 / 入库卡 L157 dated 勘误） | R4B-I3 |
| ④ | 交叉等级标签：源页 :94 拆行、:82 改「封面一手 + 双源转述」；卡 #18 / #21 同步 | R4B-I2、R4B-I1 |
| ⑤ | 校验器 Minor：不可读目录点名、同线去重计数、限制段补全、读失败冲刷 + 三位流水号补锁、总数独立口径 | R4-M1~M3、M5、M6 |
| ⑥ | 康方文本 Minor：观察行待观察段重排 / +92% 会话口径 / 息差分母（入库行）；报告与实体页 5 条（本地侧） | R4B-M1~M7、M9 |
| ⑦ | 卡 :43 拆句（入库）+ 本地侧卫生（piotroski 围栏、queue Q-02 口径） | R4B-M8、范围外 |

提交方式与并行会话同文件处置：主检出现有并行会话未提交改动落在 CHANGELOG / `_index.md` / `research-profile.md` / `append_frontmatter.py`——本波若动前三个文件须按 hunk 隔离暂存（`git apply --cached` 过滤补丁），或等并行会话提交后再动。

**处置回执（2026-12-02，见头部收口括注）**：①-⑦ 全部执行完毕。④ 的源页 :94 拆行 / :82 措辞与 ③ 的源页 ticker / 待验证 #1 关闭同落本地侧源页 `wiki/sources/2026-12-02-nomura-china-ai-2027-2028.md`；「三面覆盖自证」普查口径已写进 closeout 表格步。hunk 隔离机制（本波两次自用）：含并行会话未提交改动的文件，index blob = `git show HEAD:<path>` 内容 + 本笔替换补丁，经 `git hash-object -w --stdin` + `git update-index --cacheinfo` 落 index，并行 hunk 保持未暂存；提交后 `git diff` 复核未卷入。

## 六、证据索引

沙箱 `/tmp/review-20261202-code/`（A 席 `report.md` + `out/` 15 份：census_coverage / gfm_probes / cli_probes / queue_verify / renderer_harness×2 / mutations×2 / m04_full / flush_probe / asof_scan / full_suite_overlay）、`/tmp/review-20261202-docs/`（B 席 `report.md` + `out/`：t2_recompute / t3_sourcepage_tally / t5_web_checks 等）；协调者 `/tmp/coordinator-20261202/`（coordinator-clues / coordinator-verification-A / coordinator-verification-B / probe_A → out/probe_A.txt / setup.log / coordinator_baseline_* / coordinator_health）。
