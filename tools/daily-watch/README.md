# Daily Watch Tool

日报监控 + 假设追踪 + 交易记录工具。获取股票行情，生成每日报告，管理投资假设。

原始项目：[daily-watchlist](https://github.com/Benboerba620/daily-watchlist)

## 快速使用

以下命令默认使用 `python3`，且需要 Python 3.10+。先运行 `python3 --version`；如果版本低于 3.10，请改用 `python3.10` / `python3.11` / `python3.12`，或安装新版 Python。如果你的环境只有 `python` 且版本 >=3.10，把命令里的 `python3` 替换成 `python` 即可。

```bash
# 1. 安装依赖
python3 -m pip install -r tools/daily-watch/requirements.txt

# 2. 初始化配置（复制示例文件到 config/）
python3 tools/daily-watch/scripts/check_setup.py --init

# 3. 编辑 config/daily-watchlist.env，填入你的 API key（可选）

# 4. 生成日报
python3 tools/daily-watch/scripts/generate_daily_report.py

# 5. 查询指定股票 profile
python3 tools/daily-watch/scripts/fetch_market_data.py --profile NVDA,AAPL

# 6. 查看假设状态
python3 tools/daily-watch/scripts/sync_hypothesis.py
```

`check_setup.py --init` 会把 `config-examples/` 下的示例文件复制到 `config/`，已有的文件不会被覆盖。之后修改 `config/` 下的文件即可。

## 依赖

核心依赖：

```bash
python3 -m pip install -r tools/daily-watch/requirements.txt
```

包含 `requests`、`python-dotenv`、`pyyaml`。

A 股主源 mootdx（通达信 TCP，无 Key，覆盖股票 + ETF）需要额外安装：

```bash
python3 -m pip install -r tools/daily-watch/requirements-mootdx.txt
```

可选备用源 tushare（EOD 权威昨收，港股日线依赖它）：

```bash
python3 -m pip install -r tools/daily-watch/requirements-tushare.txt
```

## 目录结构

```
tools/daily-watch/
├── config-examples/          # 示例配置，--init 时复制到 config/
│   ├── daily-watchlist.example.yaml
│   ├── daily-watchlist.env.example
│   ├── feishu.env.example
│   ├── daily-watchlist.watchlist.example.md
│   ├── hypothesis-tracker.example.yaml
│   └── hypothesis-tracker.rules.example.md
├── scripts/                  # 所有可执行脚本
│   ├── check_setup.py        # 环境检查 + 初始化
│   ├── generate_daily_report.py  # 生成日报（主入口）
│   ├── fetch_market_data.py  # 行情拉取 + 股票 profile
│   ├── mootdx_source.py      # A 股主源（mootdx 客户端管理，被 fetch_market_data 引用）
│   ├── fetch_macro_data.py   # 宏观数据（VIX/SPY/QQQ/GLD/WTI/BTC）
│   ├── sync_hypothesis.py    # 假设状态同步
│   ├── trade_stats.py        # 交易统计
│   ├── price_windows.py     # 区间涨跌/年内峰谷回源读数（screen 与日报叙述的取数入口）
│   ├── valuation_percentile.py  # 估值 N 年窗分位读数（读端；缓存 data/market/valuation/<ticker>.csv）
│   ├── build_valuation_cache.py  # 估值缓存生产/回补（在册唯一写端；tushare daily_basic 全史/增量）
│   ├── feishu_notify.py      # 日报飞书推送（Webhook / App Bot，见「飞书推送」节）
│   └── workspace_paths.py    # 路径解析（被其他脚本引用）
└── templates/                # 报告模板
    ├── daily-watchlist-report-template.md
    ├── hypothesis-tracker-hypothesis-template.md
    ├── hypothesis-tracker-journal-template.md
    └── hypothesis-tracker-report-template.md
```

运行后在 workspace 根目录下生成：

```
config/                       # 实际配置文件（从 config-examples/ 复制）
output/daily-watch/           # 生成的日报
  └── 2026-06/
      └── 2026-06-24.md
hypothesis/                   # 假设文件（H1.md, H2.md, ...）
evidence/                     # 独立证据账本（按月分目录）
portfolio/                    # 交易和持仓
  ├── trades.csv
  ├── holdings.csv
  └── journal/
```

## 配置

示例文件在 `tools/daily-watch/config-examples/`，运行 `check_setup.py --init` 复制到 `config/` 后使用：

| 文件 | 用途 |
|------|------|
| `daily-watchlist.yaml` | 主配置（模块开关、阈值、关注主题） |
| `daily-watchlist.env` | API key |
| `feishu.env` | 飞书推送凭据（可选，见「飞书推送」节） |
| `daily-watchlist-watchlist.md` | 股票池 |
| `hypothesis-tracker.yaml` | 假设追踪配置（确定性阈值、交易规则、风控） |
| `hypothesis-tracker.rules.md` | 投资纪律（文本，供假设决策参考） |

## 配置文件格式

主配置文件 `config/daily-watchlist.yaml`，所有字段均有默认值，可以只写需要改的部分。

### 最小配置

只需指定市场类型即可运行：

```yaml
market: us
```

### 完整配置

```yaml
# 市场类型：us / cn / hk / mixed
market: mixed

# 模块开关：关闭后对应章节不会拉取数据
modules:
  macro: true          # 宏观数据（VIX/SPY/QQQ/GLD/WTI/BTC）
  earnings: true       # 财报日历（A 股东财预约披露无 Key；美股 FMP 要 key）
  focus_areas: true    # 重点主题
  wiki: auto           # wiki 联动

# 报告生成参数
reporting:
  model_profile: domestic    # default / domestic（选择 LLM profile）
  secondary_verify: true     # 国内模型时建议开启二次验证
  theme_min_score: 3         # 主题命中最低分
  theme_min_hits: 2          # 主题命中最低次数

# 异动阈值（涨跌幅超过此值的股票会进入"重点异动"）
thresholds:
  large_cap_move: 3    # 大盘股异动阈值 %
  small_cap_move: 7    # 中小盘股异动阈值 %

# 假设追踪
hypothesis_tracking:
  enabled: true
  directory: hypothesis        # 假设文件存放目录
  max_matches: 8               # 日报中最多展示的信号数
  auto_writeback: true         # 自动登记证据，并在假设时间线追加引用
  suggest_new_hypothesis_threshold: 2  # 重复主题超过此数建议建立新假设

# 重点关注领域（最多 3 个）
focus_areas:
  - name: "AI 与数据中心"
    keywords: ["AI", "data center", "GPU", "inference", "LLM", "算力", "大模型"]
    required_any: ["AI", "data center", "GPU", "inference"]  # 至少命中一个才算
    exclude: ["airline", "ceasefire"]  # 排除关键词
```

**字段说明**：

- `thresholds`：用于自动识别异动股。大盘股（Market Cap = Large）用 `large_cap_move`，其余用 `small_cap_move`。
- `focus_areas.required_any`：假设必须命中其中至少一个关键词才会被归入该主题。不设则只看 `keywords`。
- `hypothesis_tracking.auto_writeback`：开启后，脚本把当日触发的异动/财报信号写入 `evidence/`，再把证据 ID 引用追加到对应假设。不会自动改变假设确定性或状态。

## 股票池格式

股票池文件 `config/daily-watchlist-watchlist.md` 是标准 Markdown 表格。按行业分组，每组一个二级标题 + 一张表。

### 格式要求

- 前五列（Ticker / Name / Market / Market Cap / Category）**必填**
- 后三列（Tier / Hypothesis / Notes）可选
- 每个行业分组用 `## 行业名` 作为二级标题，下面跟一张表
- 表头行和分隔行（`|---|---|`）必须有

### 示例

```markdown
## Technology
| Ticker | Name | Market | Market Cap | Category | Tier | Hypothesis | Notes |
|------|------|------|----------|------|------|------------|-------|
| NVDA | NVIDIA | US | Large | Technology | HOT | H1 | GPU supply chain bellwether |
| MSFT | Microsoft | US | Large | Technology | HOT | H1 | Cloud + AI infrastructure |
| AAPL | Apple | US | Large | Technology | WARM | H1 | AI device cycle / services |

## Energy
| Ticker | Name | Market | Market Cap | Category | Tier | Hypothesis | Notes |
|------|------|------|----------|------|------|------------|-------|
| XOM | Exxon Mobil | US | Large | Energy | WARM | H3 | Oil cycle monitor |
```

### 字段说明

| 字段 | 说明 | 取值 |
|------|------|------|
| Ticker | 股票代码 | 美股直接写 `NVDA`；A 股写 `601857.SH` / `000001.SZ`；港股写 `0700.HK` |
| Market | 市场 | `US` / `CN` / `HK` / `KR` / `FI` 等 |
| Market Cap | 市值分类 | `Large` / `Mid` / `Small`（影响异动阈值） |
| Category | 行业 | 任意文本，用于报告分组 |
| Tier | 监控热度 | `HOT`（重点）/ `WARM`（跟踪）/ `COLD`（基准） |
| Hypothesis | 关联假设 | 对应 `hypothesis/` 下的假设 ID，如 `H1`、`H2` |

**Ticker 后缀规则**：脚本用后缀判断数据源。`.SH`/`.SZ` 走 mootdx（A 股主源，未命中时 tushare → 东财 → 腾讯 → 新浪），`.HK` 走 tushare（港股），无后缀默认走 FMP/Nasdaq（美股）。`.TDX` 走 mootdx 板块指数日线（880/881 段通达信自编口径，如 `881075.TDX` 贵金属；volume 为板块成分合计）。`.OF` 是场外开放式基金（如 `021179.OF`）：不进证券行情链，走 tushare fund_nav（官方净值主源）→ 腾讯 jj 前缀（轻量备份）专用短链，返回 **T-1 净值**（当日净值约 20:00 后更新，日报 18:10 显示前一交易日属口径属性非缺数）。后缀必须大写。

## 输出示例

运行 `generate_daily_report.py` 后在 `output/daily-watch/YYYY-MM/YYYY-MM-DD.md` 生成一份 Markdown 日报。旧工作区若已有 `daily-watchlist-reports/`，会继续写入旧位置，避免拆分历史记录。

### 报告结构

```
# 每日监控简报 - 2026-06-24（星期二）

## 市场概览
VIX / SPY / QQQ / GLD / WTI / BTC 的当前价和涨跌幅表格
市场情绪摘要

## 个股异动
### 重点异动         ← 超过阈值的股票，附分类和摘要占位
### 其他异动         ← 涨跌幅排序的其他股票（前 5）

## 财报跟踪
### 已披露           ← 本周已出财报的 watchlist 股票
### 本周待披露       ← 本周即将出财报的 watchlist 股票

## 重点主题           ← 按 focus_areas 配置生成的主题区块

## 假设联动
### 已追踪假设概览   ← hypothesis/ 下所有假设的状态表
### 今日触发信号     ← 异动/财报/主题与假设的交叉命中
### 操作建议

## 信息来源           ← 本次拉取的数据源清单
```

报告由脚本生成数据骨架。新闻检索和原因分析部分是占位符，设计上由 Claude Code 通过 WebSearch 补充。

### 证据登记与假设联动

开启 `auto_writeback` 后，如果当日有股票异动或财报事件命中了某条假设的关联标的，脚本会先创建 `evidence/YYYY-MM/E-*.md`，再在对应 `hypothesis/H*.md` 的“证据时间线”追加引用，格式如：

```
### 2026-06-24

- 🟡 **[DW-2026-06-24-mover-nvda-h1] E-20260624-mover-nvda-h1** - NVDA 今日涨跌幅 +4.52%，分类 Technology
  - 证据：evidence/2026-06/E-20260624-mover-nvda-h1.md
  - 来源：output/daily-watch/2026-06/2026-06-24.md
  - 影响：待复盘；本条引用不改变 frontmatter 中的确定性或状态。
```

同一天同一信号不会重复写入（用 `dedup_key` 和 marker 去重）。

## 零 Key 运行

没有配置任何 API key 时（`daily-watchlist.env` 保持默认的 `your_*` 占位符），工具仍然可以运行：

- **美股**：自动 fallback 到 Nasdaq 无 Key 源，能拿到基础行情（最新价、涨跌幅）；Nasdaq 不可用时腾讯 us 前缀为其后的 keyless 备份
- **宏观数据**：需要 FMP key，没有则宏观表格全部显示 `N/A`
- **A 股 + ETF**：mootdx 无 Key 实时覆盖（需装 `requirements-mootdx.txt`）；未装或缺装时按 tushare（需 token）→ 东财/腾讯/新浪（无 Key）降级
- **港股**：东财/腾讯 keyless 链路为主（116 段 / hk 前缀个股，HSTECH 指数腾讯/新浪双备份）——无 token 照常出数；tushare 为备用（2026-12-09 评审 r2 m27 勘正：原「需要 tushare token，没有则对应股票无数据」与同文件 :266 的 A 股无 Key 降级行同款过时表述）
- **财报日历**：A 股走东财 datacenter 预约披露（无 Key，按池内代码过滤，窗口 -40/+35 天）；美股走 FMP `earnings-calendar`（要 key）。tushare `disclosure_date` 120 积分档实测不可用
- **报告骨架**：无论有没有 key，报告文件都会生成，缺失的数据位显示 `N/A` 或 `[待补充]`

所以最低成本的试跑路径是：只放几只美股到 watchlist，不配任何 key，直接跑。

## 数据源

| 数据源 | 市场 | 费用 | 必要性 | env key |
|--------|------|------|--------|---------|
| mootdx | A 股 + ETF（.SH/.SZ）+ 板块指数（880/881 段 `.TDX`） | 无 Key；TCP 7709 直连通达信 | **A 股主源**（实时快照；板块指数走 index_bars 日线；需装 `requirements-mootdx.txt`，`DISABLE_MOOTDX=1` 停用） | 无 |
| FMP | 免费 Basic 以美股 EOD/profile 测试为主；扩展市场看套餐 | 免费 250 次/日 / 付费 | 可选（财报、宏观等功能需要） | `FMP_API_KEY` |
| tushare | A 股（.SH/.SZ）、港股（.HK）、场外基金净值（fund_nav，`.OF` 主源，120 积分实测可调） | 120 积分非复权日线当前 0 元；其他看权限 | A 股首备用（EOD）；港股备用（主源=东财/腾讯 keyless）；场外基金唯一官方口径源 | `TUSHARE_TOKEN` |
| Nasdaq | 美股基础行情 | 无 Key | 自动 fallback（FMP 未返回时） | 无 |
| Finnhub | 美股 | 免费账户 / 付费 | 可选 fallback | `FINNHUB_API_KEY` |
| EODHD | 港股、韩国、芬兰等最近 EOD | 免费 20 次/日 / 付费 | 可选 fallback；不是实时价 | `EOD_API_KEY` |
| 东方财富 | A 股 + ETF（.SH/.SZ）；港股个股（116 段） | 无 Key | 自动 fallback（mootdx/tushare 未返回时） | 无 |
| 腾讯 | A 股 + ETF（.SH/.SZ）；港股个股（hk 前缀）；港股指数（`hkHSTECH`，HSTECH 在东财 124 断连后的 keyless 备份，2026-11-09）；美股个股（us 前缀，nasdaq 后的 keyless 备份）；场外基金净值（jj 前缀，`.OF` 在 tushare-fund 之后） | 无 Key | 自动 fallback（东财之后） | 无 |
| 新浪 | A 股 + ETF（.SH/.SZ）；港股指数（`rt_hkHSTECH`，HSTECH 第三备份；注意 rt_hk 布局 open/昨收字段序与 A 股系列相反，2026-11-09 实测） | 无 Key | 自动 fallback（腾讯之后） | 无 |
| Nasdaq 指数 API | 全球指数：纳指（^IXIC）、费半（^SOX） | 无 Key | 自动 fallback（映射制，官方交易所口径） | 无 |
| FRED | 美十债收益率（^TNX → DGS10）；ON RRP 备份（RRPONTSYD，NY Fed 断连时降级位，2026-11-22 双源对拍逐位一致）；HY OAS 信用利差（BAMLH0A0HYM2 → us-hy-oas，% ×100 存 bp，单源无降级链，2026-11-23 Q-20261123-04② 接线） | 无 Key | 降级备用（^TNX 实时链 = 东财 171.US10Y 主源 → CNBC `US10Y` → 新浪 `globalbd_usg10y` → 本源，2026-11-26 接线）；官方 H.15 序列，T+1；HY OAS 走 `update_us_liquidity.py` 双系列（失败只告警不阻塞 RRP） | 无 |
| NY Fed markets API | 美元 ON RRP 每日用量（us-rrp-daily，桌面操作一手数据；**日期参数须带连字符——紧凑格式 HTTP 400**） | 无 Key | `update_us_liquidity.py`（每日 18:25 独立档 cron，batch-us-liquidity 两行账本；写 `data/custom/`，断连自动降级 FRED） | 无 |
| Damodaran（NYU Stern） | 标普500 隐含 ERP 月度（`ERPbymonth.xlsx` 整本全量拉取 → us-erp-monthly；他本人每月初更新、本档每日幂等拉自动捕获新月读数） | 无 Key | `update_damodaran_erp.py`（18:25 档第二命令，batch-damodaran-erp 两行账本，2026-11-23 Q-20261123-05 接线；表头名定位列防 schema 漂移，缺表/缺主列拒绝解析；失败只警告非零退出仅代表本序列） | 无 |
| Yahoo Finance（yfinance） | TIP 通胀保值国债 ETF 金丝雀：13612U 日频动量读数（含息复权 → us-tip-canary；月末规范信号=月末行、D-B 连续 2 交易日防抖由日报段按尾两行推导） | 无 Key（非官方 Yahoo 接口，个人研究用途） | `update_us_tip_canary.py`（18:25 档第 3 命令，batch-us-tip-canary 两行账本，2026-12-09 Q-20261209-01 D-A 接线；append-only 幂等、仪表级失败=告警+missing 恒 exit 0） | 无 |
| 东财基金 F10 | A股货币ETF场内溢价率（511880→cn-money-etf-prem-511880 净值漂移型：pingzhongdata `Data_netWorthTrend` 主源 + lsjz 分页备份，双源对拍一致；511990→cn-money-etf-prem-511990 固定净值型走 mootdx 收盘÷100 锚——**lsjz/fundmobapi 对固定净值型货基 DWJZ=万份收益非单位净值，禁止跨基金复用解析**） | 无 Key | `update_money_etf_premium.py`（18:10 批量第 4 条链内，batch-money-etf 两行账本，Q-20261127-01 接线；除权修复=F10 除权标签比价格除权提前一交易日→净值回落日用前一日净值对价（回落 ≥0.05% 才算除权，数据下修不误标），修复后 \|bp\|>200 口径断裂毒行弃用但必可见（missing+日报段提示，2026-11-28 评审 C1 修根）；读数截至上一交易日，净值 T+1 披露） | 无 |
| 东财环球 | 美十债实时（^TNX → 171.US10Y，实时链首位见 FRED 行）、小型纳指连续（NQ00Y → 103.NQ00Y 主源）、韩股（000660.KS → 177.000660）、LME 伦铜（HG=F → 109.LCPT）、COMEX 铜（HG00Y → 101.HG00Y）、WTI/布伦特原油（CL=F → 102.CL00Y / BZ=F → 112.B00Y，2026-11-26 接线）、纳指/费半备源（100.NDX / 251.SOX）、恒生科技（HSTECH → 124.HSTECH，2026-11-09 接线） | 无 Key | 自动 fallback（映射制；反爬间歇断连时落到新浪环球 / 腾讯环球 / CNBC / yfinance——11-17/11-20 盘前实测断连备用链当日接住；11-26 系东财打桩断连实测接管（^TNX→CNBC 4.864/-3.8bp、NQ00Y→新浪 hf_NQ、CL/BZ→新浪 hf_CL/hf_OIL），当日生产盘前三类缺口并未接住，生产首接管后补记日期） | 无 |
| CNBC | 美十债收益率实时（^TNX → `US10Y`，Tradeweb 口径、美盘收盘对收盘，与东财水平差 <1bp；2026-11-26 接线 Q-20261126-11） | 无 Key | 自动 fallback（东财环球之后、新浪 globalbd 与 FRED 之前；quote.cnbc.com 无浏览器 UA 时 http=000，fetcher 恒带 UA） | 无 |
| 东财 push2his | 跨资产历史日线回补链尾兜底位（票级源链 Q-20261225-02：东财主源仅 5 票 NQ00Y/DX-Y.NYB→100.UDI/HG=F/CL=F→102.CL00Y/BZ=F→112.B00Y，2026-11-26 接线；其余八票东财退链尾——^IXIC→100.NDX、^GSPC→100.SPX、^DJI→100.DJIA、^TNX→171.US10Y、HSTECH→124.HSTECH、000832→1.000832、HG00Y→101.HG00Y〔降级行 ×100 只动 eastmoney-kline 指纹〕、^SOX→251.SOX；另有 XAUUSD=X 票级走新浪无东财降级=全 roster 14） | 无 Key | `update_cross_asset_history.py`（batch 档权威覆盖快照行；增量起点回撤自愈——尾部回看窗 15 行内残留快照源行则 beg 回撤到最早一处重拉官方收盘，2026-11-23 Q-20261123-08 修根：限流夜整批失败后尾行被次日快照行顶替、孤儿日期原永不重拉；失败/空返回沿链降级留痕，浅返回〔首行晚于窗起，r7 I3〕按源分流=腾讯/中证腿降级、Nasdaq/新浪/FRED 全窗源接受写入〔12-26 r7 复查 M1：假日/幻影日期非截断〕；票间 3s 节流+重试——限流=端点级为主（2026-12-07 D5-c 勘正：push2his 封禁期间 push2 快照与东财基金端点照常返回，不同池；11-09「14 连发小时级封禁」仍为 push2his 端点内判例）） | 无 |
| Nasdaq 官方 historical | ^SOX/^IXIC 历史日线主源（exchange 官方，2024-09 起 548 行全窗；东财 251.SOX/100.NDX 深度受限为降级位） | 无 Key | 同上脚本票级分发（`NASDAQ_HISTORY_SYMBOLS`）；失败/空返回自动降级东财，^IXIC 另有腾讯 usIXIC 中段兜底；腾讯 ifzq usSOX 日线 K 线为空数组不接入 | 无 |
| 东财 datacenter 宏观 / MOFCOM | 国内 Shibor（隔夜/1W，RPT_IMP_INTRESTRATEN）+ 中国 10Y 国债收益率（RPTA_WEB_TREASURYYIELD，中债估值 EOD T+1，Q-20261113-04）+ 社融增量（MOFCOM shrzgmQuery，月度） | 无 Key | `update_cn_liquidity.py`（写 data/custom/；社融失败只告警不阻塞、Shibor/中国 10Y 失败=非零；DR007 严格口径未接——Shibor-1W 为信用拆借口径，与质押回购有口径差；中国 10Y 与 ^TNX 不同源不同步不互为备份） | 无 |
| 新浪环球 | 美元指数（DX-Y.NYB → DINIW）、伦敦金（XAUUSD=X，实时 hf_XAU + 历史 GlobalFuturesService 日线）、伦铜备用（hf_CAD = LME 三月铜）、COMEX 铜备用（HG00Y → hf_HG）、WTI/布油备用（CL=F → hf_CL / BZ=F → hf_OIL）、NQ 连续备用（NQ00Y → hf_NQ）、美十债水平（^TNX → globalbd_usg10y，**只取水平不取涨跌**——北京日切口径日变动与美盘真变动可反号，2026-11-26 接线） | 无 Key | 自动 fallback（映射制）；涨跌一律相对昨日结算价自算、周末快照回滚周五；XAUUSD=X 历史为主源（2024-09 起 565 行，11-06 行全 OHLC 与快照逐位一致） | 无 |
| 腾讯环球 | 新浪同名 hf_ 码代理（qt.gtimg.cn 逐字段同位：hf_XAU/hf_CAD/hf_HG/hf_CL/hf_OIL 五码，新浪环球之后第三备份，2026-11-26 接线；老 nf_ 族已下线，hf_NQ/DINIW 不代理） | 无 Key | 自动 fallback（新浪环球之后；腾讯 2 位小数、新浪 3 位） | 无 |
| yfinance | 多市场；**美国 3-2-1 裂解价差三腿**（RB=F/HO=F/CL=F 前月连续，ET 日切同源同滚派生 `us-321-crack`，2026-11-28 接线——**禁止与本地 `CL=F.jsonl`（新浪北京日切+东财 kline 混装）跨源拼腿**，11-28 探针同日对拍 yahoo 83.08 vs 本地 sina 行 85.817） | 无 Key；个人研究/教育用途 | 可选 fallback（需额外安装） | `ENABLE_YFINANCE=true` |

完整接入步骤、官方入口和使用边界见工作区根目录的 [`DATA-SOURCES.md`](../../DATA-SOURCES.md)。

**取数顺序**：A 股主源是 mootdx（批量实时快照，服务器逐台真实取数验证，全网不可用时记 5 分钟负缓存快速失败）。单只票主源未返回时按链降级：Nasdaq → Finnhub → EOD → Nasdaq 指数 / 东财环球 / 新浪环球 / 腾讯环球 / CNBC / 新浪 globalbd / FRED（映射制；2026-11-05 起东财环球排在 FRED 之前——^TNX 实时快照优先于 T+1 官方序列；2026-11-26 起腾讯 hf_/CNBC/新浪 globalbd 三个实时备用环插在 FRED 前，WTI/布油随新浪环球进实时链）→ mootdx（按票重试）→ tushare → 东方财富 → 腾讯 → 新浪 → yfinance。无 Key 源（mootdx / Nasdaq / 指数与环球映射 / 东财 / 腾讯 / 新浪）自动尝试，其余按 env key 是否配置决定。`.OF` 场外基金不走上述长链，专用短链 = tushare-fund → tencent-fund（2026-11-08 接线；TDX 对场外码静默返回错票，已用段位白名单挡在 mootdx 门外）。

**海外与宏观 ticker 口径**：watchlist 统一写 Yahoo 风格逻辑 ticker（`^IXIC`、`^TNX`、`DX-Y.NYB`、`XAUUSD=X`、`HG=F`、`CL=F`、`BZ=F`、`000660.KS`），脚本内映射表转换为各源的代码（如 COMP/SOX、DGS10、US10Y、DINIW、hf_XAU、hf_CAD、hf_CL、hf_OIL、东财 `177.000660`/`102.CL00Y`/`112.B00Y`）；yfinance 恢复可用时同一 ticker 直接复用。

**韩股与同码防碰撞**：东财市场号 177 覆盖韩股行情（Kospi/Kosdaq），`000660.KS`（海力士）由此接通——这是当前唯一无 Key 的 KRX 通路；东财反爬间歇断连时降级 yfinance / EOD（`EOD_API_KEY` 走 `000660.KO`）。注意 KR `000660` 与 A 股 `000660.SZ`（铜陵有色）同码不同市，东财环球映射按**完整 ticker**（含后缀）匹配，不做后缀剥离，测试已守住该边界。

**yfinance 后缀映射**：Yahoo 对上交所使用 `.SS` 后缀，脚本会自动把 watchlist 里的 `601857.SH` 映射为 `601857.SS` 再查询；`.SZ` / `.HK` 与 Yahoo 一致，无需转换。watchlist 中仍然统一写 tushare 风格的 `.SH`。

Longbridge Skill/CLI 是独立 Agent 扩展，不是本脚本的内置数据源。需要时按[官方说明](https://open.longbridge.com/zh-CN/skill/)另行安装和授权。

## 飞书推送（可选）

日报 / 盘前日报落盘并补完运行账本 close 行后，推送到飞书。接法参照 daily_stock_analysis（MIT）的 `feishu_sender`：配了群自定义机器人 Webhook 就优先走 Webhook，没配则走应用机器人（App Bot）三元组；两项都没配时脚本 exit 0 跳过，不影响报告落盘。

凭据放 `config/feishu.env`（也认 `config/daily-watchlist.env` 与环境变量，优先级：环境变量 > `feishu.env` > `daily-watchlist.env`），示例见 `config-examples/feishu.env.example`：

| 变量 | 说明 |
|------|------|
| `FEISHU_WEBHOOK_URL` | 群自定义机器人 Webhook；消息发到机器人所在群 |
| `FEISHU_WEBHOOK_SECRET` | 机器人开了「签名校验」才填；没配会回 19021。旧名 `FEISHU_SECRET` 也认 |
| `FEISHU_WEBHOOK_KEYWORD` | 机器人开了「自定义关键词」才填，自动加在每条消息开头；没配会回 19024。旧名 `FEISHU_KEYWORDS` 也认 |
| `FEISHU_APP_ID` / `FEISHU_APP_SECRET` / `FEISHU_CHAT_ID` | App Bot 三元组（三项须齐，缺项 exit 1 并点名）；需 `im:message` 或 `im:message:send_as_bot` 权限 |
| `FEISHU_RECEIVE_ID_TYPE` | `chat_id`（缺省）/ `open_id` / `union_id` / `user_id` / `email` |
| `FEISHU_DOMAIN` | `feishu`（缺省）/ `lark`（国际版） |
| `FEISHU_MAX_BYTES` | 单条消息请求体上限，缺省 20000 字节 |
| `FEISHU_CARD_VERSION` | 卡片版式：`2`（缺省，卡片 JSON 2.0，表格直排）/ `1`（旧版，表格转「列：值」行） |

版式与可靠性：

- 卡片默认 **JSON 2.0**（2026-12-03 试验卡实测 Webhook 收 2.0 卡 code=0、表格渲染正常）：标题转加粗、**管道表保留 md 表格语法直排**（客户端渲染为真表格）、列表转 `•`、引用去标记；围栏代码块原样保留。超预算断表时每片重发表头+分隔行，单片仍是完整表格。`FEISHU_CARD_VERSION=1` 回滚旧版（表格转「列：值」行，每行自带列名）。
- **JSON 2.0 卡官方限制**（open.feishu.cn《表格》文档；2026-12-03 评审 A-M8 补录）：① **单张卡片最多 5 个表格组件**——超限卡被拒（HTTP 200 `code=11246` / 内层 `ErrCode 11310 card table number over limit`）后整片退回文本，v2 分片已内置「单片 ≤5 张表」约束（片内表数达 5 即断片，字节预算同时生效）；v2 版式另保证表格前后有段落边界，小标题/正文与表格同段（无空行）的表格同样计数（2026-12-04 评审 I-1）；② markdown 元素**不支持 CodeBlock**——围栏代码块原样透传不渲染；③ 需飞书客户端 **≥7.20**，低版本只显示标题与升级提示。
- 卡片（interactive）优先、纯文本兜底；超长按**序列化后的实际请求体字节数**分片（Webhook 官方上限 20KB、App Bot 卡片 30KB），多片时标题带「i/n」后缀、片尾带页码，片间停 1 秒。卡片发送失败自动降级文本时，stdout JSON 的 `via` 记 `text-fallback（卡片失败：…）`、**简报同步警告「第 N 片已降级文本」**——`ok` 只证明送达，**版式看 `via`，勿只看账本**（2026-12-03 首推收盘档首片 8 表撞 5 表上限降级文本、账本照记 ok，评审 A-I4 教训）。
- 发送账本 `data/.state/feishu-sent.jsonl`：同一内容整单推成功后自动跳过；分片半途失败重跑时从断点续推，不重发已成功的片。手工重发加 `--force`。账本行自 2026-12-03 起带 `via` 字段（每片版式：`card` / `text-fallback（…）`）；续推完成后 ok 行的 `via` 覆盖全部片（承接前序行的记录，修复前无 `via` 的旧账本行记 `unknown`），只读 ok 行即可判整单版式。
- **at-least-once 披露**（评审 A-M5）：极端形态下可能重复——卡片已送达但 30s 超时回包丢失 → 同片文本兜底再发一份；发送成功与账本写入之间进程被杀 → 重跑会重发该片。常规路径有账本去重与 `uuid` 幂等键兜着，不承诺「绝不重复」。
- App Bot 直接调 OpenAPI（`im/v1/messages`，带 `uuid` 幂等键），不依赖 lark-oapi SDK，零新增依赖。**App Bot 链仅回环单测覆盖、未经真机验证**（评审 A-M12；生产渠道为 Webhook 群机器人，App Bot 供备用）。

```bash
python3 tools/daily-watch/scripts/feishu_notify.py --check                    # 只读诊断，不发送
python3 tools/daily-watch/scripts/feishu_notify.py --file output/daily-watch/2026-12/2026-12-03.md --dry-run
python3 tools/daily-watch/scripts/feishu_notify.py --file output/daily-watch/2026-12/2026-12-03.md
```

stdout 输出一行 JSON（`ok` / `skipped` / `reason` / `mode` / `sent` / `chunks` / `via` / `detail`）。退出码：0=已推送或跳过（未配置、已推过）；1=发送失败或 App Bot 凭据不全；2=用法或文件错误。回码 19024 / 19021 分别对应机器人开了关键词 / 签名校验而本地没配，`detail` 里带提示。

## 环境变量

配置文件 `config/daily-watchlist.env`：

```bash
# 可选：Financial Modeling Prep（免费 Basic 功能有限；扩展市场、财报和宏观看套餐）
FMP_API_KEY=your_fmp_api_key

# 可选：Tushare Pro，用于 A 股（.SH/.SZ）和港股（.HK）
TUSHARE_TOKEN=your_tushare_token

# 备用行情源（全部可选）
FINNHUB_API_KEY=
EOD_API_KEY=
ENABLE_YFINANCE=

# 可选：设为 1 整体停用 mootdx（A 股回落 tushare → 东财 → 腾讯 → 新浪）
DISABLE_MOOTDX=
```

值为空或以 `your_` 开头的 key 会被自动跳过，不会触发 API 调用。

## 脚本说明

| 脚本 | 用途 | 输出 |
|------|------|------|
| `check_setup.py` | 检查 Python 版本、依赖包、配置文件、API 连通性 | 终端打印检查结果 |
| `check_setup.py --init` | 同上 + 把示例配置复制到 `config/` | 终端打印 + 创建文件 |
| `generate_daily_report.py` | 拉取行情 + 宏观 + 假设，生成日报 | JSON（`{"report_path": "..."}`）到 stdout |
| `fetch_market_data.py` | 拉取 watchlist 所有股票行情 + 异动 + 财报 | JSON 到 stdout |
| `fetch_market_data.py --profile NVDA,AAPL` | 查询指定股票的公司 profile | JSON 到 stdout |
| `fetch_macro_data.py` | 拉取宏观指标（VIX/SPY/QQQ/GLD/WTI/BTC） | JSON 到 stdout |
| `sync_hypothesis.py` | 扫描 hypothesis/ 下的假设文件，输出状态汇总 | 终端输出 |
| `trade_stats.py` | 读取 portfolio/trades.csv 计算交易统计 | 终端输出 |
| `price_windows.py <ticker>` | 区间涨跌（5D/20D/60D/120D/250D/YTD）与年内峰谷、最近几根 bar 的回源读数，带基准日（本地 series，零网络） | 终端输出（Markdown；`--json` 原始读数） |
| `export_hub_market.py` | 看板「市场」页行情快照：最新日快照 + 本地序列库 → `output/daily-watch/market-data.json`（日报生成后自动跑；`--stdout` 只看不写、`--snapshot` 指定快照；见下「看板行情快照」） | JSON（路径/行数/行情日）到 stdout |
| `check_value_reversion_run.py` | 价值回归（visual-stock）运行结果核验：只读其 `data/out/run.json`，判「退出码 0 但结果未刷新 / 行情·回放层全空 / 某个市场整层没数据」（2026-12-10 评审 C1 对策面；18:10 档第 7 条已接线，同晚用户放行；`market_data_missing` 2026-12-11 补：被某一步成片挡下 / 单市场入围股回放全空 / 在股票池里整层缺席，明细在输出的 `market_missing`） | JSON 一行到 stdout（exit 0 无告警 / 1 有告警 / 2 核验不了） |
| `feishu_notify.py --check` | 飞书推送配置只读诊断（不发送） | 终端输出 |
| `feishu_notify.py --file <报告.md>` | 把日报 Markdown 推到飞书（卡片优先、超长分片、账本去重） | JSON 到 stdout |

所有数据脚本的结构化数据输出到 stdout（JSON），日志和警告输出到 stderr。

## 常见问题

### `python3` 不是内部或外部命令

Windows 上通常只有 `python`。确认版本 >= 3.10 后把所有命令里的 `python3` 换成 `python`：

```bash
python --version          # 确认 >= 3.10
python tools/daily-watch/scripts/check_setup.py --init
```

### tushare 返回 500 错误

通常是 token 权限不够。tushare 的部分接口需要积分。到 [tushare 个人中心](https://tushare.pro/user/token) 检查积分和接口权限。`daily_basic`（用于 A 股市值）需要 120 积分以上。

### 某只股票没有数据返回

按以下顺序排查：

1. **Ticker 格式**：A 股必须带后缀（`601857.SH` 不是 `601857`），港股必须带 `.HK`（`0700.HK` 不是 `700`），后缀必须大写
2. **数据源**：A 股需要 mootdx 依赖（`requirements-mootdx.txt`），未装则依次降级 tushare token（A 股/港股）→ 东财/腾讯/新浪；纯美股无 key 时 Nasdaq 源能覆盖大部分
3. **非交易时间**：脚本取最近 5-14 个自然日内的数据，周末和长假也能拿到最近一个交易日的数据
4. **FMP 限流与覆盖**：免费 Basic 当前有 250 次/天限制，且不是免费全球全功能；股票池太大或请求高级端点时会缺数据

### 找不到配置文件

```
Error: Could not locate workspace root
```

脚本**从脚本文件自身所在位置**（`tools/daily-watch/scripts/`）逐级向上查找包含 `workspace/workspace-config.md` 或 `config/daily-watchlist.yaml` 的目录作为 workspace 根——与你在哪个目录下运行命令（cwd）无关。出现此错误说明脚本所在目录的所有上级目录里都没有这两个标记，请确保：

1. 已运行 `check_setup.py --init` 在 workspace 根生成 `config/` 目录
2. 脚本文件仍位于 workspace 内（`tools/daily-watch/scripts/`），没有被单独拷贝到 workspace 之外

### 报告中数据全是 N/A

说明所有数据源都没有返回有效数据。运行 `check_setup.py` 看哪些源是通的：

```bash
python3 tools/daily-watch/scripts/check_setup.py
```

输出会逐项标注 `[OK]` / `[FAIL]` / `[WARN]`，包括 FMP key 连通性测试和 tushare token 验证。

## 本地持久化（市场数据层）

设计 spec：`docs/superpowers/specs/2026-11-02-market-data-persistence-design.md`。目录 `data/` 整目录 gitignore（spec 版本号只在 spec 头部修订区维护，指针不带版本）。

### 目录与字段字典

    data/
    ├── market/daily/YYYY-MM-DD.json   # 日报快照：{schema_version, fetched_at, payload(原样)}；文件名日期=payload 的 fetched_at 日期段（UTC，回填旧快照写旧日期），缺失才退墙钟（本地时区）
    ├── market/series/{TICKER}.jsonl   # 逐票日线：date/open/high/low/close/volume/amount/source
    ├── sector/series/{CODE}.jsonl     # 板块指数：上行的字段 + up_count/down_count
    ├── index/series/{CODE}.jsonl      # 交易所核心指数（裸 6 位码：上证指数/深证成指/创业板指/沪深300/中证500/中证1000/上证50/科创50，--scope indices 并入 all；字段同板块行，含 up_count/down_count）
    ├── finance/gpcw-YYYY-MM-DD.jsonl  # 按报告期全市场财务快照（含北交所 353 行，series 层不含）
    ├── finance/_meta.json             # 各期 zip hash 台账（零下载探测）
    ├── finance/_raw/*.zip             # gpcw zip 下载缓存；不自动清理，148 期累计 ~700MB，是存储估算外的隐性占用
    ├── custom/{slug}.jsonl + registry.json  # 自定义数值序列（date=记录日, period=所属期）
    ├── custom/.locks/{series}.lock    # #33 序列级跨进程锁（flock 排他；锁文件独立于序列 inode——序列写入走 tmp+replace 换 inode、锁文件永不替换；无 fcntl 平台降级无锁）
    ├── news/YYYY/MM/DD-{slug}.md      # 新闻原文（frontmatter 含 dedup=URL 规范化 md5）
    ├── .locks/                        # 跨进程目录锁（O_CREAT|O_EXCL 非阻塞，600s 陈旧接管）
    └── .state/                        # 批量完成标记 last_stocks_round/last_sectors_round（交易日闸门读它，与数据文件解耦）

口径铁律：
- **不复权原始价**，除权跳空原样保留；复权在查询层按需算。
- A 股 volume=手、amount=元，**amount 仅批量路径有值**（日报钩子无此字段）；海外票自启用日累积、缺字段 null；板块 volume 量纲与个股不同，原样保留。
- 文件名即主键：A 股 `{6位}.SH/.SZ`（枚举一律 normalize 后落盘）、海外票 watchlist 原样（`^SOX`/`NVDA`/`000660.KS`）、板块裸 6 位。
- 多写者规则：批量=权威写者（同日按字段覆盖），日报钩子=快照级（只补 null 绝不覆盖非空）；跨进程 `data/.locks/` 目录锁，拿不到即跳过。
- 同日先跑日报再跑批量：watchlist 票的当日行会被批量收盘价权威覆盖（批量按 amount 非空识别自己的行，日报钩子行恒 amount=null）。
- schema 演进只加字段不改语义；daily/finance 行带 schema_version，series/custom 逐行有意不带。
- 板块指数为通达信自编指数（非交易所/申万口径），引用需标 TDX；交易所核心指数（index/series/）为裸 6 位码文件名（000001=上证指数 与个股 000001.SZ 平安银行靠目录区分），source 同为 mootdx-index。
- 存储满配约 1GB（market 3 年 ~650MB + finance 148 期 ~300MB + sector ~120MB）；退市票文件冻结不删、单调慢涨；文件无校验和，单文件损坏的恢复手段 = 该票 `--backfill` 重拉。
- DuckDB 视图对坏行置 NULL（ignore_errors）：max(date) 类聚合不受影响，count(*) 会把 torn 行计入。

### 看板行情快照（hub-ui「市场」页）

`hub-ui` 的市场页只读 `output/daily-watch/market-data.json`，由 `export_hub_market.py` 用本仓数据生成
（`generate_daily_report.py` 在持久化钩子之后自动调用，失败只告警不阻塞日报）。手动跑只重投影已落盘的快照与序列，**不抓行情**——
要新报价就重跑日报。数据源与口径：

- 价格、名称、当日涨跌（来源自报 `changesPercentage`）、来源、行情日 ← 最新日快照 `market/daily/<日期>.json` 的 `payload.quotes`。
- 5D/1M/3M、距 MA20/MA60、30 点走势 ← 本地序列库（零网络）：`.TDX` 板块指数读 `sector/series/`（权威批量写者；
  `market/series/` 下的同名影子只有快照级二十来行），裸 000/399 指数读 `index/series/`，其余读 `market/series/`。
- ND = 快照价 / 行情日之前第 N 根收盘 − 1（N=5/20/60，与日报 5d/20d 列、流动性仪表同口径）；基准只取严格早于行情日的
  bar（收盘后与盘中导出同一公式）；序列不复权，窗内含除权日时多周期读数失真；历史不足置空不估算。
- 量级守卫：相邻价比 ≥2.5 判断裂，窗口置空、来源列留痕（562800 等 TDX 56xxxx 段 ×10 价位）。写入端 `UNIT_BREAK_RATIO`
  是 10×，叠上当日真实涨跌后拦不住 9.85 这类（快照 6.72 vs 序列 0.682）。
- `generated_at` = 行里最大的行情日（页面顶部日期标签取前 10 位，不写导出时刻）；行情日全缺时依次退快照抓取时刻、导出时刻，后两级归一到北京日期（r4 A-M10：格式恒为 YYYY-MM-DD、北京 0-8 点导出不标前一天；直接写导出时刻会把「今天重新导出的旧快照」标成今天，r3 M-1）。快照 `meta`（降级 reason 可能含密钥）不进输出。

### CLI 示例

    # 盘后批量（定时任务每日 18:10 自动跑，2026-11-16 由 16:30 改）。下面四条 update 命令只是批量的一部分：
    # 批量现为七环节严格串行——四条 update + weak_scan + 当日日报 + 价值回归更新（第 7 环节），
    # 环节清单以 system/skills/daily-watch.md 的 18:10 档段为准，别把「四条」读成整个批量。
    python tools/daily-watch/scripts/update_market_series.py --scope all
    python tools/daily-watch/scripts/update_finance_snapshots.py
    # 跨资产历史回补（票级源链 Q-20261225-02：东财主源仅 NQ00Y/DX-Y.NYB/HG=F/CL=F/BZ=F 五票，
    # ^SOX/^IXIC→Nasdaq 官方、^GSPC/^DJI/HSTECH→腾讯 ifzq、^TNX→FRED、000832→中证官网、
    # HG00Y/XAUUSD=X→新浪，东财退各链尾兜底，节流内置；
    # 社融/Shibor 国内流动性见 update_cn_liquidity）
    python tools/daily-watch/scripts/update_cross_asset_history.py
    python tools/daily-watch/scripts/update_cn_liquidity.py
    # 美元流动性+美股定价（ON RRP + HY OAS 双序列，18:25 独立档 cron——不并入 18:10 批量）
    python tools/daily-watch/scripts/update_us_liquidity.py
    # 达摩达兰标普500隐含 ERP 月度序列（18:25 档第二命令，2026-11-23 接线）
    python tools/daily-watch/scripts/update_damodaran_erp.py
    # TIP 通胀金丝雀 13612U 日频读数（18:25 档第 3 命令，2026-12-09 Q-20261209-01 D-A 接线；Quant-3.11 解释器=yfinance 所在 env；仪表级失败恒 exit 0）
    python tools/daily-watch/scripts/update_us_tip_canary.py
    # 货币ETF折溢价温度计（511880 主锚+511990 第二腿，18:10 批量第 4 条链内，2026-11-27 接线；
    # --days=回看 K 线根数——新工作区首拉/长缺口回补用 --days 500，只回填序列不重建基线）
    python tools/daily-watch/scripts/update_money_etf_premium.py --days 60
    # 美国 3-2-1 裂解价差派生序列（us-321-crack，三腿 yfinance RB=F/HO=F/CL=F 同源，手工档无 cron，
    # 2026-11-28 接线；--days=滚动窗天数，新工作区首拉用 --days 500）
    # 时段限制（2026-11-30 评审 A-I3 修根）：三腿是 CME Globex 近 23 小时连续交易，yfinance 日线末根在
    # ET 18:00 结算确认线之前是进行中 bar → 脚本一律丢弃不落盘并 log（盘中跑=读数止于上一 ET 场次，非故障）；
    # 建议北京 07:00（夏令 06:00）之后跑，前一 ET 场次 bar 才会落盘
    python tools/daily-watch/scripts/update_crack_spread.py --days 500
    # 盘中误写死的动态 bar：同命令加 --force 重跑覆盖（跳闸门 + 同 (series,date) 覆盖写 + 覆盖行逐日申报）
    python tools/daily-watch/scripts/update_crack_spread.py --days 500 --force
    # 首次部署：全量初始化（3 年回补的唯一路径）
    python tools/daily-watch/scripts/update_market_series.py --scope all --backfill 800
    # 盘中误跑过的修正（动态 bar 被当收盘写并推进了完成标记时）：收盘后 15:00 再跑
    python tools/daily-watch/scripts/update_market_series.py --scope all --force
    # 查询
    python tools/daily-watch/scripts/query_market.py quote --ticker 600276.SH
    python tools/daily-watch/scripts/query_market.py quote --ticker 000001   # 裸 000/399 段 → 交易所指数
    python tools/daily-watch/scripts/query_market.py finance --ticker 300476 --last 4
    python tools/daily-watch/scripts/query_market.py sector --top 20
    # 缺口审计：找 tail 落后超过 7 天的票（cron 停摆自检）
    python tools/daily-watch/scripts/query_market.py sql --sql "SELECT regexp_extract(filename, '([0-9]{6}\\.[A-Z]{2})\\.jsonl$', 1) AS ticker, max(date) AS last_date FROM market_quotes GROUP BY filename HAVING max(date) < current_date - INTERVAL 7 DAY"
