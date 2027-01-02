# Daily Watch（日报监控）

> 获取股票行情、检测异动、搜索新闻、生成每日结构化报告，把新信号登记为独立证据并链接到假设。
> 代码位于 `tools/daily-watch/`，原始项目 [daily-watchlist](https://github.com/Benboerba620/daily-watchlist)。

## 触发词

"今日日报" / "daily watchlist" / "盯盘日报" / "dw-today" / "生成日报"

## 前置条件

1. 安装依赖：`python3 -m pip install -r tools/daily-watch/requirements.txt`
   - A 股主源 mootdx 另装：`python3 -m pip install -r tools/daily-watch/requirements-mootdx.txt`（无 Key，TCP 7709 直连通达信；不装则 A 股直接走 tushare/东财降级链）
   - 使用 tushare 时另装：`python3 -m pip install -r tools/daily-watch/requirements-tushare.txt`
   - 需要 Python 3.10+。先运行 `python3 --version`；如果低于 3.10，改用 `python3.10` / `python3.11` / `python3.12`，或引导用户安装新版 Python
   - 如果环境只有 `python` 且版本 ≥3.10，把命令里的 `python3` 替换成 `python`
2. 配置文件（首次使用时从 `tools/daily-watch/config-examples/` 复制到 `config/`）：
   - `daily-watchlist.yaml` — 主配置
   - `daily-watchlist.env` — API key
   - `daily-watchlist-watchlist.md` — 股票池
   - `hypothesis-tracker.yaml` — 假设追踪配置
   - `hypothesis-tracker.rules.md` — 投资纪律
3. 如需 API 数据，在 `config/daily-watchlist.env` 填入对应数据源 key；没有 Key 也可以生成骨架并尝试无 Key 降级源

Agent 首次使用时检查上述条件，缺什么补什么。
免费与低成本数据源的选择、安装命令和授权边界统一读取 `DATA-SOURCES.md`，不要凭旧印象承诺额度。

> **文档同步硬规则**：改动 `tools/daily-watch/` 的代码、数据源顺序或依赖时，必须同步六处，一次不落——
> ① `tools/daily-watch/README.md`（工具自带说明：数据源表、Fallback 顺序、零 Key 矩阵、环境变量）；
> ② `DATA-SOURCES.md`；③ 本 skill 的「数据源优先级」；④ `AGENTS.md` + `CLAUDE.md` 数据源表（含 `system/templates/` 同名模板）；
> ⑤ `CHANGELOG.md` Unreleased 增量条目（2026-11-22 Q-20261122-02① 修根新增——11-16 判例后仍七笔零条目；契约测试 `tests/test_changelog_freshness.py` 机械兜底，纯文档改动用 docs( 前缀免检）；
> ⑥ `system/integrations/object-model.md` 的 `kind` 白名单与 `system/scripts/run_archive.py` `KINDS` 同步 + cron prompt 一致性（新增 batch kind / 新脚本命令 / 新序列时，核**四份 prompt——18:10 批量、8:35 盘前、18:25 美元流动性档、周日 9:30 冻结周检（freeze_date_sweep；不跑 batch kind，核其脚本命令与档位语义，2026-12-01 评审 ⑦d 拍板列入）**——命令清单与 8:35 盘前自检的 batch-* 组清单；**改这四份 prompt 的标准流程（2026-12-03 CronList 截断第 3 次复发后落机制）**：`python3 system/scripts/automation_prompt.py export --id <automation-id> --out <文件>` 取全文（CronList 输出超 32KB 被截断、靠后的档取不到，禁止凭可见片段做整体替换）→ 脚本做带计数断言的精确替换 → CronUpdate → `verify --id <automation-id> --expect <文件> --expect-title <标题>` 回读逐字节核验，四项终态（title / prompt / enabled / nextRunAt）都要看；**计数词禁用、一律列 kind 名**——2026-11-28 评审 I-4/I-5 修根，「六组/七组/十一值」型计数词三轮都没跟；2026-11-23 评审 I-1/I-2/M-4 修根新增——object-model 停计数词、README 零同步、自检组数未扩系 11-22 I-2 同族第 2 次；契约测试 `tests/test_registration_contract.py` 机械兜底 kind 枚举全等+新序列三文档登记）。
> 已两次因只改入口文档漏掉其余处返工（2026-10-31 模板、2026-11-02 工具 README），此处即 checklist。

## 核心流程（dw-today）

1. 读取 `config/daily-watchlist.yaml` + `config/daily-watchlist-watchlist.md`
2. 运行数据脚本：
   ```bash
   python3 tools/daily-watch/scripts/generate_daily_report.py
   ```
3. 持久化钩子自动落 data/，随后自动导出看板行情快照 `output/daily-watch/market-data.json`（hub-ui「市场」页读它；两步失败都不阻塞日报）；引用外链文章时 agent 顺手 `save_news_snapshot.py --input <临时md>` 存原文
4. 脚本输出报告骨架到 `output/daily-watch/YYYY-MM/YYYY-MM-DD.md`
5. Agent 用 websearch 补充新闻：异动原因、财报反应、行业动态。叙述里引用的历史价位与区间累计涨跌（「N 日前高点」「三日累计」）必须回源 `python3 tools/daily-watch/scripts/price_windows.py <ticker>`（或 series 查询）的输出，不得凭记忆或转抄旧报告（2026-12-04 max 评审 I-7：mover 行曾写序列里不存在的「12-01 高点 146.70」）。
6. Agent 扫描 `hypothesis/H*.md`。可确认的行情/财报信号先写入 `evidence/YYYY-MM/`，再把证据 ID 引用到相关假设；主题匹配仍只提示，不自动造证据。登记前判业务时点与可得时点，跨时区按当期实际偏移填 `available_at`（三时点口径见 `system/integrations/object-model.md`）。**异动票若无 entity 档案或档案 >90 天未更新，除登记证据外在报告尾注提示「开一次轻量 screen」——价格信号先行的反向通道（Q-20261109-03）**
7. 最终报告写入，更新 `workspace/meta/active-context.md`
8. 报告落盘后补运行账本 close 行（一步命令，含 `--evidence`，见「运行账本」）
9. 飞书推送（2026-12-03 接线，配置了才推）：`python3 tools/daily-watch/scripts/feishu_notify.py --file output/daily-watch/YYYY-MM/YYYY-MM-DD.md`——**必须在第 8 步 close 之后跑**（推送内容=归档内容）。读 `config/feishu.env`（或 `config/daily-watchlist.env`、环境变量）：`FEISHU_WEBHOOK_URL` 群自定义机器人优先，未配则 App Bot 三元组 `FEISHU_APP_ID`+`FEISHU_APP_SECRET`+`FEISHU_CHAT_ID`；两项都没配=exit 0 跳过（本仓「没配降级不报错」同款）。stdout 一行 JSON（ok / skipped / reason / mode / sent / chunks / via / card_version / detail）：失败重跑一次仍败则简报警告一行并原样转引 detail，不改代码、不手拼消息补发。卡片缺省=JSON 2.0（表格直排，2026-12-03 试验卡实测 Webhook 收 2.0 卡 code=0、渲染正常；超预算断表时每片重发表头；**官方限制单卡最多 5 个表格组件，v2 分片已内置单片 ≤5 表约束（v2 版式并保证表格前后有段落边界，同段表格同样计数）**），回滚设 `FEISHU_CARD_VERSION=1`（或 `--card-version 1`，表格转「列：值」行）。同一内容整单推成功后自动跳过、分片半途失败重跑从断点续推（发送账本 `data/.state/feishu-sent.jsonl`，无人值守档重跑不刷重复卡片）；手工重发加 `--force`。**核验收勿只看 `ok`：`ok` 只证送达，版式看 stdout JSON 的 `via` / 账本行 `via` 字段——`text-fallback` 表示该片卡片被拒降级文本（简报会同步警告「第 N 片已降级文本」；2026-12-03 收盘首推首片 8 表撞单卡 5 表上限降级文本、账本照记 ok，评审 A-I4 教训）**。诊断：`--check` 只读看配置（机器人开了签名/关键词而本地没配会分别回 19021 / 19024，detail 里带提示）、`--dry-run` 只做版式转换与分片不发送。8:35 盘前档同款命令，`--file` 指向 `-premarket.md`。

### 停机/隔日补做（收盘档，2026-12-16 首案沉淀）

整轮停机（run-log 零记录、非 turn failed）后的补做口径：

1. **盘中安全链随时可补**：finance / crossasset / cn_liquidity / money_etf（自带 `INTRADAY_CUTOVER` 闸门）/ us_liquidity / damodaran_erp / tip_canary——全部幂等，脚本自动记账。**例外：cn_liquidity 的 cb 转债五序列停机日行不可回补**（快照价锚=当日，错过的交易日序列永久缺行，属第 4 条「无法事后复算」截面——2026-12-21 评审 r5 A-M10 补注），补跑只对当日及此后生效。
2. **`update_market_series` 严禁盘中跑**（无盘中闸门）：盘中跑会把 mootdx 当日动态 bar 当 latest 写入全市场 series，且 round marker 写完后当晚 18:10 批量被交易日闸门整轮跳过→盘中值固化为「收盘」。**必须等 15:05 收盘确认线后跑**；A 股报告数字改为 mootdx 只读现算（已结算 bar 与随后落库序列同源同值）。
3. **报告手工组配**：`generate_daily_report.py` 无 `--date`，跨日补报告不能跑生成器（会生成当日路径+当日盘中数据）；按上一份报告结构手工组骨架，watch 账本 open/close 手动两步，飞书补发时报告头部注明补做版。
4. **无法事后复算的截面如实注记**：weak_scan（gate70）按缓存日更现算、无 as-of 参数，当日截面缺失就注记缺失，不硬凑；**cb 转债估值五序列（快照价锚=当日，停机日行永久缺失）**；价值回归/market-data.json 缺口由当晚 18:10 档自愈。

日报默认只处理上一份日报之后的新证据，使用 `dedup_key` 避免重复堆积；这仍是现有 `daily-watch`，不是新的日报类型。日报不自动改变假设确定性或状态。命中证伪条件、关键催化剂、财报或连续多条同方向证据时，追加待确认复盘项，并提示按 `system/skills/hypothesis-review.md` 启动复盘。

## 数据源优先级

| 优先级 | 数据源 | 市场 | env key | 费用 | 获取 |
|--------|--------|------|---------|------|------|
| 1 | mootdx | A 股 + ETF (.SH/.SZ) + 板块指数（880/881 段 `.TDX`） | 无（`DISABLE_MOOTDX=1` 停用） | 免费，TCP 7709 直连通达信，实时快照（板块指数走 index_bars 日线） | [项目](https://github.com/mootdx/mootdx) |
| 2 | tushare | A 股 (.SH/.SZ) + HK；场外基金净值（fund_nav，`.OF` 主源，120 积分实测可调） | `TUSHARE_TOKEN` | 120 积分非复权日线当前 0 元（EOD）；其他看权限 | [注册](https://tushare.pro/register) |
| 3 | FMP | 免费 Basic 以美股 EOD/profile 测试为主；扩展市场看套餐 | `FMP_API_KEY` | 免费 250 次/日 / 付费 | [Pricing](https://site.financialmodelingprep.com/developer/docs/pricing) |
| 4+ | Nasdaq / Finnhub / EODHD / 东财 / 腾讯 / 新浪 / 腾讯环球 hf_ / CNBC / yfinance / 东财 push2his / Nasdaq 官方 historical / 新浪全球日线 / 东财 datacenter+MOFCOM | 各自覆盖（^TNX 断连三级实时备用 CNBC→新浪 `globalbd_usg10y`→FRED、NQ00Y 新浪 `hf_NQ` 备份（腾讯无此合约映射）、WTI/布油新浪+腾讯 hf_ 备份 2026-11-26 接线；含跨资产历史日线回补——票级源链（Q-20261225-02：^SOX/^IXIC→Nasdaq 官方〔^IXIC 中段腾讯 usIXIC 兜底〕、^GSPC/^DJI/HSTECH→腾讯 ifzq、^TNX→FRED、000832→中证官网→腾讯、HG00Y/XAUUSD=X→新浪，东财主源仅 5 票+各链尾兜底），与国内 Shibor/社融时序，2026-11-09 接线） | 无 Key 或各自 key | 自动 fallback / 盘后批量脚本 | `DATA-SOURCES.md` |

mootdx 未命中或缺装 → A 股在降级链里先试 tushare（首备用），再东财/腾讯/新浪。mootdx 服务器全网不可用时记 5 分钟负缓存快速失败，不影响整份日报生成。

无任何 key 且未装 mootdx → 美股基础行情先尝试 Nasdaq（腾讯 us 前缀为其后的 keyless 备份），其余缺口在报告骨架中标 `[待补充]`，agent 用 websearch 补充。

Longbridge Skill/CLI 是独立 Agent 扩展，不是 `tools/daily-watch/` 的内置数据源。需要时可用于 Agent 的临时查询，但不要把它写成日报脚本已接入。

## 输出路径

| 输出 | 路径 |
|------|------|
| 日报 | `output/daily-watch/YYYY-MM/YYYY-MM-DD.md` |
| 盘前日报 | `output/daily-watch/YYYY-MM/YYYY-MM-DD-premarket.md`（8:35 cron 自动生成：隔夜美股/商品快照+A 股要闻+池内公告〔巨潮 hisAnnouncement/query **一律逐票单查**——stock 参数多票逗号拼接被静默忽略退化成全市场查询=假阴性，12-28 首案；执行口径落盘前 prompt 第二步第 3 块，Q-20261228-01〕；**不写 series、不建证据卡、不写 active-context、不 git 提交**，账本走 run_archive --kind watch，**严禁占用收盘日报路径**；2026-11-11 用户批准新建、11-12 首跑；账本 close 后同款飞书推送，`--file` 指向 `-premarket.md`，2026-12-03 接线） |
| 独立证据 | `evidence/YYYY-MM/E-*.md` |
| 看板行情快照 | `output/daily-watch/market-data.json`（`generate_daily_report.py` 收盘日报后自动导出〔`export_hub_market.py`：最新日快照 + 本地序列库，hub-ui「市场」页只读它〕；行情随每份收盘日报更新，页面是历史快照非实时。`export_hub_market.py` 只重投影已落盘的快照与序列、**不抓行情**——要新报价就重跑日报；口径见 `tools/daily-watch/README.md`） |
| 假设证据 | `hypothesis/H*.md`（只追加证据引用） |
| 长期结论 | `wiki/explorations/`（可选沉淀） |

## 盘前档第零步自检（盘前档内置，现为每交易日 8:35；手工补跑同走）

盘前日报生成前先跑只读自检（不写任何文件；canonical 定义在 8:35 automation prompt【第零步】，此处为同步副本；自检行同样不写计数词，列 kind 名/日期，2026-12-07 评审 C-M2）：

1. **收盘轮完整性（Q-20261116-04）**：run-log 上一自然日 batch-* open 逐组核对齐全——组清单（列 kind 名，计数词禁用，2026-11-28 评审 I-4 修根）：batch-series / batch-finance / batch-crossasset / batch-liquidity / batch-us-liquidity / batch-damodaran-erp / batch-money-etf / batch-us-tip-canary（后者 2026-12-09 Q-20261209-01 D-A 新增=TIP 金丝雀 13612U、18:25 独立档第 3 命令）（缺失=收盘轮整轮未触发；仅缺个别组=点名缺失组按单链失败处理，连续 2 日同组缺失才升级 friction-log）；A 股 series 尾行日期 D==昨天 → 当日收盘日报文件应存在（D<昨天=非交易日跳过属正常）；**文件存在时另查（Q-20261209-09，2026-12-09 拍板；背景=12-09 收盘档 turn-failed 案：骨架文件存在+watch open 行齐+verify 干净三检出联合漏抓「已生成但未完成未推送」）**：①推送对账——`data/.state/feishu-sent.jsonl` 中应有昨日两档报告的账本行（按行内 report 字段路径匹配「/昨日YYYY-MM-DD.md」与「/昨日YYYY-MM-DD-premarket.md」；账本文件不存在=推送未接线，跳过本项不算失败；缺收盘行 → 警告「昨日收盘报告未推送待补推」、缺盘前行 → 警告「昨日盘前报告未推送待补推」）②完成度——昨日收盘日报正文不应存留骨架占位串「用 WebSearch 补充新闻与原因分析」（存留=异动表摘要未补=骨架态未完成 → 警告「昨日收盘档未完成待补跑」；报告头部骨架说明行完成版也保留，不在检测面；占位串唯一来源=`generate_daily_report.py` 异动表摘要列缺省值）；③价值回归数据层（Q-20261210-06 续，12-11 拍板；首案=12-11 18:10 档第 7 环节工具进程崩死且零落盘：报告+推送齐全但数据层停更，核验脚本只在第 7 环节存活时由收盘档自己跑、崩死时无机会）——`tools/value-reversion/data/out/run.json` 的 `generated_at` 字段应以昨天日期开头（形如「YYYY-MM-DD HH:MM」；工具未装=该目录不存在，跳过本项不算失败）；不以昨天日期开头 → 警告「昨日价值回归未更新待补跑」；目录在但 run.json 文件不存在=已安装但从未生成过 → 同样警告「昨日价值回归未更新待补跑」（r4 C-M8）。
2. **盘前档自身完整性（Q-20261124-01；参照日 2026-11-25 起=上一交易日，Q-20261125-07 cron+副本同日 CronUpdate 对齐）**：参照日 P=上文第 1 项的 series 尾行日期 D（=上一交易日：周一 P=上周五、长假后首个交易日 P=节前最后一个交易日——不再以「昨天=交易日」为前提，节前最后一天的盘前档失败同样隔日检出，原口径在长假后首日与周一都直接不检查）：kind=watch open 行 trade_date=P ≥2 笔（08:3x 盘前 + 18:2x 收盘各一）且「P 日期-premarket.md」存在、mtime 日期=P（mtime>P=今天属补跑，注记即可）；缺失 → 红色警告「P 日盘前档失败/缺失待确认」。设计边界：盘前档自身 turn failed 当晨不可自见（同档位自检同样不执行），由下一交易日盘前档检出——首案 2026-11-24（08:00:13 派发 OK→08:00:19 turn failed，报告账本双零，11:00 补跑闭环）。
3. **运行账本完整性（2026-12-07 D7 用户拍板，Q-20261207-02 I-10）**：`python3 system/scripts/run_archive.py verify` 须 `clean: True`；`clean: False`（undeclared / unfinished_amends / orphan_opens / sentinel / chain_breaks 任一非空）→ 红色警告逐条点名，**不自动 amend**（已入账产物的修订走会话内 amend 两步：`amend --run-id R --target P --reason …` 改前后 `--done`），并在盘前简报首行带警告——检测器仓内自带但从未接例行闸门，「评审修复改写已 close 日报未记账」同族已 4 簇（11-09/11-12/11-18/12-04）。
4. 命中警告 → 盘前简报首行红色警告+口径说明注记；**不自动补跑、不写 data/**（补跑归用户指令或当晚 18:10 轮）。
5. **停机中间日扫描（2026-12-22 D7 修根，防御性扫描）**：另扫最近 7 个自然日（不含今天与昨日——昨日已由第 1 项查）：逐日 batch open 行全缺的自然日红色警告点名日期（18:25 独立档每日含周末都应记 open，全缺=该日机器未运行）。论据勘正：12-21 晨检出的真实缺口=12-18（周五休眠，series 尾行+收盘档缺失检出）与 12-20（周日双档 failed，a 项次日抓到）——「12-19 全天缺口盲形」系评审方周历换算错误（12-19=周六非交易日，18:25 档三组 open 在账）；本扫描针对的残余形态=孤立中间全缺日（如周五休眠+周六缺+周日恢复，周六全缺日不进昨日窗也不进 d 项交易日窗）。
6. **自动化档位健康（2026-12-22 D8 拍板，r5 X4 修根；r6 I-5/D5 扩 launchd 面、r8 I-1/M-12 同步）**：跑 `python3 system/scripts/automation_runs_health.py`（只读 `~/.zcode` 库副本 + launchd 包装器失败状态文件 `data/.state/launchd-failures.jsonl`，默认窗 96h〔r8 前为 48h——48h×Mon-Fri 曾致周五四档失败永不进任何工作日扫描窗〕，恒 exit 0）：输出含 FAILED/RUNNING-STUCK/**LAUNCHD-FAIL** 行 → 红色警告逐行点名（error=None 注记「无诊断信息」；LAUNCHD-FAIL 行=launchd 档 rc≠0 记录〔slot/rc/时间/stage/日志路径〕逐行原样转引；库不可用注记=app 库侧跳过但 launchd 段照扫）；「全部干净」→ 一行带过或省略。只读不重跑不补跑（补跑由对应档位当晚轮自愈）。

## 盘前档读数纪律（2026-12-07 max 评审 I-8/I-9 修根，硬规则）

- **读数与涨跌幅一律现算**：报告里每个价格读数、百分比涨跌（含跨日累计改单日口径的换算）当晨从 series 尾行或实时源现算并带 as-of 日期；**禁止从上一份日报（收盘版或盘前版）转抄数字**。首案（I-8）：12-07 盘前货币ETF行引用 12-03 读数却标「截至上一交易日」（序列末行 12-04，+1.86/+0.40bp 被写成 +0.31/−0.10bp，系统性 2/2）；同族（I-9）：12-07 盘前伦敦金「周五 +3.7%」实为周四+周五两日累计（真值 +1.65%，三源联网裁决）。转抄=读数错+标签假双重故障，比漏写更重。
- **口径括注同样现写（C-M1）**：来源/口径/对照说明的括注（如「美元指数 × 伦敦金对拍」句式）随当日读数现写，禁止整句复用上一份报告的括注——括注转抄会把 A 日的对照关系安到 B 日的数据上。
- **池内表行纪律（C-M3）**：池内表每行挂的假设 ID 只指向该假设在 `hypothesis/` 注册的载体（H10 只注册 688256.SH——688041 海光不挂 H10；H6 注册 2899.HK/3993.HK/603799.SH——铜陵 000630 不挂 H6）；货币ETF 折溢价温度计（511880/511990）不在 config watchlist 池内，其读数行归跨资产/温度计段，不进池内表。

## 运行账本

每次运行在 `data/.state/run-log.jsonl` 记存在证明与修订痕迹（schema 见 `system/integrations/object-model.md`「运行账本」）。**动了已入账的产物必走 amend**（2026-12-07 评审 I-10 硬规则）：`output/daily-watch/**/*.md`、`evidence/**/*.md`、series 行改前 `run_archive.py amend --run-id R --target P --reason …`、改后 `--done`；已推飞书的日报评估是否重推勘正版；收尾跑 `run_archive.py verify`，clean=False 不收工——「评审修复改写已 close 日报未记账」同族 4 簇（11-09/11-12/11-18/12-04）后落此条。**2026-12-10 同族第 5 簇（H1/H10 联合复盘当日 07:2x 回填 7 张存量卡未走 amend、**同日 08:35 盘前档** e 项 verify 首个生产命中抓出、当日补申报闭环）后升格收尾机械步（用户拍板，AGENTS/CLAUDE 协议同步）**：拍板包执行类会话（评审修复波、复盘/追认落地、closeout 等批量回填勘正类）凡动过已入账产物，**当场 amend + verify、clean=False 不收工**——不等次日盘前闸门兜底。`open` / `data-close` 由持久化钩子自动写入；**18:10 盘后批量（原 16:30，2026-11-16 改）按链开 batch kind（open kind 清单=batch-series / batch-finance / batch-crossasset / batch-liquidity / batch-money-etf，对应 update_market_series / update_finance_snapshots / update_cross_asset_history / update_cn_liquidity，第 4 条链内另跑 update_money_etf_premium——计数词禁用，2026-11-28 评审 D-I1：上一轮修根笔自己写「四个 batch kind 五脚本」即错）同样自动记账**——open（kind=batch-*）→ data-close 两行制，无 close 行（孤儿判定接受 data-close 为下文），接线见 `tools/daily-watch/scripts/batch_ledger.py`（2026-11-09 三漂移修根，批量改动 series 不再成为 verify 未申报修订）；18:25 美元流动性档 `update_us_liquidity.py`（kind=batch-us-liquidity，双序列=ON RRP+HY OAS，2026-11-22 接线独立 cron automation-2b56f6a0；11-23 Q-20261123-04 扩 HY OAS，HY 失败只告警+missing 不置非零）同两行制，同档另跑 `update_damodaran_erp.py`（kind=batch-damodaran-erp，达摩达兰隐含 ERP 月度，Q-20261123-05）与 `update_us_tip_canary.py`（kind=batch-us-tip-canary，TIP 通胀金丝雀 13612U，Q-20261209-01——**仪表级任何失败只告警+missing、恒 exit 0**，不阻塞前两条；2026-12-09 评审 r2 m6 补登：本段 18:25 档枚举此前漏登该 kind）；18:10 批量第 4 条链内另有 `update_money_etf_premium.py`（kind=batch-money-etf，货币ETF折溢价双序列 cn-money-etf-prem-511880/511990，Q-20261127-01，**主锚 511880 失败=退出码 1，第二腿 511990 失败只告警不置非零**（语义同社融降级，次日自愈）；连续 3 天失败才 friction-log——跨日数法按 data-close missing 条目的 item+reason 分三类计数：主锚失败=item=cn-money-etf-prem-511880 且 reason 不含「毒行」、第二腿失败=item=cn-money-etf-prem-511990、毒行弃用条目（reason 含「毒行」）不计失败日（2026-11-28 评审 D-I2：原数法只数 511880 会漏计第二腿连续失败、并把毒行日误计为失败日）；12 月末除权窗可能输出「静默：触发但末 2 日含除权修复行 → 除权窗静默」=设计内剔除非故障，按正常态带过；**毒行弃用（|溢价| 超 ±200bp 口径断裂，或除权修复失败族按 ±30bp 收紧弃行）≠正常态**——进 data-close missing+日报段「⚠️ 近期弃行」提示=结构性口径断裂要求人工核查价/净值口径，不补跑但无人值守简报须转引该 ⚠️ 行（2026-11-28 评审 C1 修根后不静默；D-I2 口径对齐代码））；另有手工档 `update_crack_spread.py`（kind=batch-crack-spread，美国 3-2-1 裂解价差派生序列 us-321-crack，三腿 yfinance RB=F/HO=F/CL=F 同源 ET 日切，2026-11-28 Q-20261128-04 接线；**不进任何 cron**——12-09 FOMC 三分支复盘观察清单数据源，复盘窗前手工跑，同两行制记账；**时段限制（2026-11-30 评审 A-I3/D-I2 修根）**：三腿是 CME Globex 近 23 小时连续交易，ET 18:00 结算确认线之前的 yfinance 日线末根是进行中 bar → 脚本一律丢弃不落盘并 log（盘中跑=读数止于上一 ET 场次，非故障、不补跑），**建议北京 07:00（夏令 06:00）之后跑**；盘中误写死的行用同命令加 `--force` 重跑覆盖（跳闸门+同 (series,date) 覆盖写+覆盖行逐日申报 log，与 update_market_series / update_money_etf_premium `--force` 同款语义）；**禁止与本地 CL=F.jsonl 跨源拼腿**（新浪北京日切错位一天，11-28 探针同日差 83.08 vs 85.817）；缺腿/毒行进 data-close missing 不静默，0 行可算=退出码 1）；报告落盘后 skill 一步补全 close 行：

```bash
python3 system/scripts/run_archive.py close --run-id RUN-YYYYMMDD-HHMM-watch \
    --report output/daily-watch/YYYY-MM/YYYY-MM-DD.md \
    --evidence E-20261103-mover-300476-sz-h1
```

`--evidence` 可多次传（本次 run 产出的每个独立证据文件一个 E-ID）。缺 `E-ID:sha256` 时自动按归一化口径现算注册（I4 豁免：review_status/direction/confidence 三个状态字段的合法生命周期迁移不误报，只有正文改动才算修订）。

修订纪律：任何对已 close 运行产物的修改（报告正文、series 行、evidence 文件），**先 `run_archive.py amend` 记 intent，改完 `amend --done`** 补哈希，两步都不可省，漏记会被 verify 抓出。**易漏场景点名：review-queue 收账/复盘确认时给证据正文补巡检注记也是正文改动**——I4 豁免只豁免 frontmatter 状态字段迁移，不豁免正文；E-20261105 与 2026-11-09 三份 E-20261109 证据两案皆栽在此（第 2 次出现，已按 friction-log 硬规则修根进本段）。报告里的「数据修正披露」散文段保留（给人看），amend 行是其机器可读镜像。

## 股票池格式

`config/daily-watchlist-watchlist.md` 是 markdown 表格：

```markdown
| Ticker | Name | Market | Market Cap | Category | Tier | Hypothesis | Notes |
|--------|------|--------|------------|----------|------|------------|-------|
| NVDA | NVIDIA | US | Mega | Semiconductor | HOT | H1 | AI GPU leader |
```

必需列：Ticker, Name, Market, Market Cap, Category
可选列：Tier, Hypothesis, Notes

A 股个股/ETF 用交易所后缀（`.SH`/`.SZ`）；通达信 880/881 段板块指数用 `.TDX` 后缀（如 `881075.TDX` 贵金属，Market 列填 CN，volume 为板块成分合计口径）。 场外开放式基金用 `.OF` 后缀（如 `021179.OF`，2026-11-08 接线）：走 tushare fund_nav → 腾讯 jj 专用短链返回 **T-1 官方净值**，不进证券行情链（TDX 对场外码静默返回错票，段位白名单已挡）。

## 异动阈值（可在 yaml 配置）

- 大盘股：±3%
- 小盘股：±7%

## 降级策略

| 缺少 | 行为 |
|------|------|
| 所有数据源 key | 生成骨架报告，行情数据标 `[待补充]` |
| FMP key（earnings） | A 股财报日历不受影响（东财 datacenter 预约披露无 Key）；美股 earnings 跳过 |
| websearch | 只输出数据表格，跳过新闻分析 |
| 假设文件 | 跳过假设关联段 |

## 冒烟测试

```bash
python3 tools/daily-watch/scripts/check_setup.py --init
```

**调度拓扑（2026-12-25 起，launchd 迁移试点；r6 I-8/D8 补）**：日报四档派发者已从 app automation 迁至 launchd——`ai.workspace-hub.premarket-report`（Mon-Fri 08:00〔2026-12-31 起自 08:35 前移，Q-20261230-02；文件名/label 沿 premarket-0835 历史名〕，LLM 档走 `tools/cron/run_zcode_prompt.sh` + `tools/cron/prompts/premarket-0835.txt`）、`ai.workspace-hub.eod-batch`（每日 18:10，`close-of-day-1810.txt`）、`ai.workspace-hub.us-liquidity-slot`（每日 18:25 直跑 `us_liquidity_slot.sh`）、`ai.workspace-hub.qlib-download`（21:00+23:00 直跑 `qlib_download.sh`）。对应 app 档 c2895bd5/1e7fca91/2b56f6a0 已于 12-24 18:31 暂停、59bdf7a0 按 r6/D6 拍板暂停（Automations 页，用户执行）。排程与脚本真相源=`tools/cron/launchd/*.plist` + `tools/cron/install_launchd.sh`（bootout/bootstrap 前必须确认 label 无在跑实例）。**失败检出**=包装器 rc≠0 追加一行 JSON 到 `data/.state/launchd-failures.jsonl`，盘前第零步 f 项 `automation_runs_health.py` 同扫此文件（机制落点=2026-12-25 CHANGELOG「r6 修复波」条；launchd 无头模型面=**钉档本机 oMLX Qwen4-35B-A3B-UD-Q4_K_M/high**——2026-12-30 钉档 Muse-Glimmer/low（Q-20261230-01）、12-31 换 Qwen4/high（Q-20261231-04），机制与回滚见 wrapper 头注，原「宿主缺省，未钉档」口径作废）——下文各档段落里的 `automation-xxxxxxxx` 档号保留作历史派发者档案引用，派发现状以本段为准。**cron 排程/模型面变更同源面清单（2027-01-01 复查 I-2 第 2 案后固化）**：plist+prompt+wrapper+**本段**四处——任何排程/模型面/派发机制变更须四处同笔核对，缺一面=同步缺口（首案 r8 K-M1「prompt 已改 skill 停留旧口径」、第 2 案 5a189f8 排程+模型面双改漏本段）。**档位操作两纪律（r6/X8 后立，2026-12-26）**：①暂停 app 档前必须核对其替补 launchd 档已在册（`launchctl print gui/$(id -u)/<label>` 有排程），新建档反向同理——12-24 18:31 三档暂停时 18:10 无 launchd 替补=悬空窗跨一个交易日（X8 首案）；②prompt 真相源=repo 文件（`run_zcode_prompt.sh` 每次触发现读 `tools/cron/prompts/*.txt`），改 prompt=直改文件+双登记；DB prompt 副本=迁移时档案（与 repo 文件预期漂移，`automation_prompt.py verify` 只对档案值有意义），试点回退恢复 app 档前必须 CronUpdate 回同步。

每日 18:10 ZCode 定时批量（automation-1e7fca91；2026-11-16 用户拍板由 16:30 改 18:10）跑七环节（幂等，非交易日自动零增量，**七环节严格串行**——第 1-5 条用本仓行情源（mootdx/pytdx 为主，第 3 条走东财 push2his 与新浪、第 4 条走东财 datacenter 与基金端点），第 6 条日报脚本拉行情 + WebSearch 补新闻，第 7 条拉外部 akshare，禁止并行）：update_market_series + update_finance_snapshots + update_cross_asset_history（跨资产历史增量回补，票级源链 Q-20261225-02：东财主源仅 NQ00Y/DX-Y.NYB/HG=F/CL=F/BZ=F 五票，^SOX/^IXIC→Nasdaq 官方〔^IXIC 中段腾讯 usIXIC〕、^GSPC/^DJI/HSTECH→腾讯 ifzq、^TNX→FRED、000832→中证官网→腾讯、HG00Y/XAUUSD=X→新浪，东财退各链尾兜底，节流内置；失败/空返回沿链降级留痕，浅返回〔首行晚于窗起，r7 I3〕按源分流=腾讯/中证腿降级、Nasdaq/新浪/FRED 全窗源接受写入〔12-26 r7 复查 M1：窗起至首行间无该源数据=假日/幻影日期，非故障〕；东财主源五票全断=限流中不补跑次日自愈）+ update_cn_liquidity（国内 Shibor/中国 10Y 国债/社融，社融失败降级只告警、Shibor/中国 10Y 失败=非零；2026-12-16 R20261216-02/Q-20261216-02② 起链内再跑转债估值聚合 cb 块=集思录 webapi 五序列 cb-price/premium/premium-band/parity/ytm-median 落 data/custom/，免登录仅前 30 条排行→防有偏闸门 <100 样本拒绝不落盘、需 config/jisilu.env CB_JSL_COOKIE（免费注册后复制 Cookie 请求头），该块失败降级只告警不连坐退出码，交易日 <15:05 或锚≠今日不落盘）+ update_money_etf_premium（货币ETF折溢价温度计，与 cn_liquidity 同为第 4 条链、链内第二命令；主锚 511880 失败=非零、第二腿 511990 失败只告警，Q-20261127-01）+ weak_scan（gate70 弱票反转扫描，**2026-11-11 用户批准由原 16:10 独立 cron 合并进来**，月初首个交易日加 weak_eval 读数；其 wyckoff 结构派生缓存=账外派生缓存，不入运行账本、不作权威序列，读数回源一律以 series 为准——2026-12-07 评审 C-M5 定性补记）+ **当日日报生成（dw-today，同日用户批准并入；cron 版按本 skill 核心流程执行，无人值守边界=证据卡只建官方硬事实且 direction/confidence 留 pending、不改假设状态、不写 active-context、18:10 版新闻面以已发布收评为准并注记晚间公告缺口）**——**cron prompt 已并入（2026-11-09 用户批准，Q-20261109-04；11-11 扩六环节〔当时口径，2026-12-10 起为七环节〕）**。**第 7 环节=价值回归（visual-stock）数据更新（2026-12-10 用户指令「收盘日报执行后自动更新」挂链尾，Q-20261210-03）**：前六条结束后 `cd tools/value-reversion && ./avr.sh daily`（visual-stock 项目自带 .venv + 外部 akshare 源，暖缓存后全流程实测 4-10 秒（r4 K15 勘误：原「约 5 分钟」系上游 README 保守估算）、年报季后第一次约 35 分钟（后者可能超过前台单命令时限——那种情况放后台执行，等 `data/daily.log` 出现当日新行再判定——最多等 25 分钟，前台命令非 0 退出或超时未出新行=同按失败收尾警告一行，不要没等结果就收尾），刷新其 `data/out/run.json`=hub-ui「信号」页数据源、每请求现读免重启看板；**不装它自带的固定 18:30 launchd**——机器级日程与报告链脱钩：报告没跑它也跑、报告拖晚它先跑、失败无告警面；失败只告警**不补跑不重试**、不算收盘档失败，非交易日随第 1 条闸门同跳，与日报产物互不依赖（无论第 6 条日报/推送成败）；**不要用 $PY 或 conda 包它**（`./avr.sh` 自带解释器选择）。判定：exit 0 后先跑机械核验——回工作目录执行 `$PY tools/daily-watch/scripts/check_value_reversion_run.py`（只读其 run.json，stdout 一行 JSON；2026-12-10 评审 C1 修根：外部接口改名曾致行情 / 回放层全空而 exit 0）：warnings 含 `replay_all_empty` → 简报⑤写「已更新但行情 / 回放层空」（信号清单不受影响）、`market_data_missing` → 「某市场数据整层缺失」（明细见输出 market_missing）、`not_refreshed` → 「结果未刷新」、exit 2 → 「核验没跑成」+ error 原文，只告警不算收盘档失败；核验无告警 → 简报⑤一行带更新结果（输出含数据日期/入围数则转引，读不到就「已更新」）并附通过数与 notes；exit 非 0 或报错、或输出含「跟踪清单没写成」→ 简报警告一行带错误摘要，**不补跑不重试**（外部源不受控，次日同档自愈），不影响前六条判定。硬边界：不 git pull、不升级 visual-stock 代码（外部仓库升级另听用户指令）、**不手工改它的 config/rules/tracking**（它运行时自己覆写 `tracking/_scan.md`、`reasons/_queue.md` 属正常）；失败不回滚前六条任何产物）。日报骨架自 Q-20261123-04（2026-11-23）含**三灯读数段 `{THREE_LIGHTS_SECTION}`**：`three_lights.py` 自动渲染灯1/2/3 机械读数（阈值与判定预注册见 `workspace/monitoring/tech-reentry-three-lights.md`，计算失败降级为提示行不炸报告），两处人工槽位补读程序——**FedWatch**：CME FedWatch 页面快照 12-09 会议加息概率，<50% 记灯1.5 亮；**BTC 周读**：周一读上周周线收盘，只记佐证读数不作灯。Q-20261123-05 再加**达摩达兰隐含 ERP 段 `{ERP_SECTION}`**（最新月读数+2008-09 起历史分位+陈旧 45 天标注，零网络只读本地序列，失败降级同行）。Q-20261127-01（2026-11-27）再加**货币ETF折溢价段 `{MONEY_ETF_SECTION}`**（A股资金面温度计：`update_money_etf_premium.py` 挂 18:10 批量第 4 条链内，写 `data/custom/cn-money-etf-prem-511880`（净值漂移型，pingzhongdata→lsjz 净值链，除权修复=净值回落日用前一日净值对价（回落 ≥0.05% 才算除权，数据下修不误标）——F10 除权标签比价格除权提前一交易日，三年假溢价 +174/155/115bp 实锤）+ `cn-money-etf-prem-511990`（固定净值型 100 锚，**lsjz/fundmobapi 对固定净值型货基 DWJZ=万份收益非单位净值**）；弃行规则=除权标签日修复后仍超 ±30bp、错位期（标签日后读数回到 ±30bp 内之前；含价先于净值除权的前向对价形态，2026-11-30 评审 A-I2）读数、或 |溢价|>±200bp（可见不静默）；触发线=连续 2 日 <-5bp 且双基金同向（两行须相邻交易日，以上证指数交易日序列为准；基线 P5=-0.8bp/P95=+2.8bp 样本内未出现），触发时联动上证/Shibor/中国 10Y 国债（语境按读数日 asof 对齐）标注 risk-on/risk-off/方向不明（嫌疑级不裁决；risk-off 三件套含债跌=10Y 单日上行 ≥+3bp，2016-12 三件套，Q-20261128-03 预注册）；读数截至上一交易日，失败降级同行）。另有**每日 18:25 美元流动性档**（automation-2b56f6a0，2026-11-22 接线）：跑 `update_us_liquidity.py`（双序列：ON RRP 每日用量，主源 NY Fed markets API、备份 FRED RRPONTSYD，写 `data/custom/us-rrp-daily`；**HY OAS 主源 FRED BAMLH0A0HYM2，Q-20261123-04 扩接，写 `data/custom/us-hy-oas`，失败降级只告警+missing 不置非零**；另跑 `update_damodaran_erp.py`（Q-20261123-05：达摩达兰标普500隐含 ERP 月度序列，`Damodaran 官方 ERPbymonth.xlsx` 固定文件名整本全量、每日幂等拉=他本人月初更新后数日内自动捕获，写 `data/custom/us-erp-monthly`，ERP(T12m) 主值存 %、上下文进 note；失败非零但只警告、不影响流动性主档判读，连续 7 天失败才 friction-log）；update_us_tip_canary.py（Q-20261209-01 D-A，2026-12-09 接入同档第 3 条：TIP 通胀金丝雀 13612U 日频读数——yfinance 含息复权主源（Quant-3.11 已装+ENABLE_YFINANCE=1）、腾讯 usTIP/新浪 gb_tip 仅快照级兜底、series=us-tip-canary 单值时序（月末规范信号=月末行自然存在）、D-B 连续 2 交易日防抖由日报段/简报按序列尾两行推导、batch-us-tip-canary 两行账本、**仪表级任何失败=告警+missing 恒 exit 0**、连续 7 天失败才 friction-log；日报段 {TIP_CANARY_SECTION}）；不碰 mootdx 与 18:10 批量环节，独立档因 18:10 prompt 超长不并档）；盘前自检的 batch-* open 检查随接线逐次扩组（最新组清单=「盘前档第零步自检」第 1 项的 kind 名列表；计数词禁用，2026-11-28 评审 I-4 修根——同族「六组/七组」第 3 次没跟）。以及**每交易日 8:35 盘前日报 cron**（2026-11-25 用户手改日程，原 8:00）（automation-c2895bd5，2026-11-11 用户批准新建、11-12 首跑）：隔夜美股/商品快照（8:35=ET 前夜收盘后，可信收盘口径但只进报告不写 series）+ A 股要闻 + 池内公告，落 `*-premarket.md`，无人值守边界比收盘版更紧（不建证据卡，重大事件只写「今日关注」提示；**开头带上日收盘轮完整性自检——2026-11-16 用户拍板采纳 Q-20261116-04**：查 run-log 上一自然日 batch-* open 行（非交易日也记 open）+series 尾行判交易日查收盘日报文件，缺失只红色警告+建议会话补跑、不自动补跑，18:10 轮整轮丢失盲窗 24h→~14h）。2026-11-11 曾发生 dispatch 有记录但会话未建立的空转首案（friction-log 已记），18:10（原 16:30）cron prompt 已内置「当日数据新鲜度自检」，第 2 次出现按硬规则修根进本 skill 首步。**飞书推送（2026-12-03 用户点名接线，参照 daily_stock_analysis 的 feishu_sender 接法）**：两档日报（8:35 盘前 / 18:10 收盘）落盘并 close 后各跑一次 `tools/daily-watch/scripts/feishu_notify.py --file <报告路径>`，两条 cron prompt 已内置结果判定（已推送 N 片 / already_sent 一行带过 / 失败重跑一次仍败则简报警告）；凭据在 gitignored `config/feishu.env`（示例 `tools/daily-watch/config-examples/feishu.env.example`）；卡片优先文本兜底、按序列化后请求体字节计预算分片（Webhook 官方上限 20KB）、发送账本 `data/.state/feishu-sent.jsonl` 去重+断点续推；未配置自动跳过，不影响报告落盘与账本。
