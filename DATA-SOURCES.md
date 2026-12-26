# 免费数据源接入指南

> 最近核对：2026-11-08。免费额度和接口权限会变化，接入前请以各服务商官方页面为准。

`daily-watch` 和 `podcast` 已随 Hub 安装，不需要再安装独立项目。下面只是在启用自动行情、自动标签或播客摘要时，选择数据源和安装可选依赖。

## 先按市场选择

| 需求 | 推荐起步方式 | 成本与限制 | 要做什么 |
|---|---|---|---|
| 美股基础行情 | Nasdaq 无 Key 降级源 | 免费、无需注册；只提供基础行情，稳定性不作承诺 | 安装基础依赖后直接运行，脚本会自动使用 |
| 美股备用行情 | Finnhub | 注册后取得 API key；免费端点和额度以官方当前账户为准 | 把 key 写入 `FINNHUB_API_KEY` |
| 个人研究的多市场备用行情 | yfinance | 无 Key；非官方 Yahoo 接口，只适合个人研究/教育用途；2026-12-09 起唯一现役用途=TIP 通胀金丝雀 13612U 日频读数（`update_us_tip_canary.py`，18:25 档第 3 命令，Q-20261209-01 D-A；Quant-3.11 已装 1.2.0；写 `data/custom/us-tip-canary.jsonl`，series=`us-tip-canary`，batch-us-tip-canary 两行账本；日报段占位符 `{TIP_CANARY_SECTION}`） | 安装 `yfinance`，再设置 `ENABLE_YFINANCE=1` |
| A 股 + ETF 实时行情（主源）；财务快照（gpcw，148 期至 1988）；板块指数（880/881 段，通达信自编口径）；交易所核心指数（上证指数/沪深300 等 8 个） | mootdx（通达信 TCP） | 免费、无 Key、实时快照 + 日线，覆盖沪深股票和 ETF；依赖 TCP 7709 出网，被公司网络/防火墙拦截时自动降级 | 安装 `requirements-mootdx.txt` 后自动使用；`DISABLE_MOOTDX=1` 可整体停用 |
| A 股日线 / 港股日线（首备用）；场外基金净值（fund_nav，watchlist `.OF` ticker 主源，2026-11-08 实测 120 积分同档可调，T-1 口径） | Tushare | 官方当前规则下，120 积分档的非复权日线价格为 0 元；更完整数据需要更多积分或单独权限；EOD 盘后才更新当日 | 注册、补全资料、取得 token，并安装 tushare 依赖 |
| A 股 + ETF 降级行情；港股个股（东财 116 段 / 腾讯 hk 前缀）；美股个股（腾讯 us 前缀，nasdaq 后的 keyless 备份；东财美股 105/106 段未实测未接）；美股指数 ^GSPC/^DJI/^IXIC 备份（腾讯 `usINX`/`usDJI`/`usIXIC`，2026-11-11 接线）；A 股财报预约披露日历（东财 datacenter）；场外基金净值（腾讯 jj 前缀，`.OF` ticker 在 tushare-fund 断供时的轻量备份）；A 股指数沪深300 裸码快照（东财 `1.000300` 主源，2026-11-12 接线，断连时腾讯/新浪 `sh000300` 双备份，11-12 收盘 4043.93/-0.78% 对拍 mootdx 权威序列逐位一致；权威时序仍走 mootdx 核心指数管道）；中证转债 000832 指数（东财 `1.000832`，2026-12-16 接线，实时映射表+cross_asset 回补双表同 secid；回补主源已迁中证官网 index-perf→腾讯 sh000832→东财尾〔Q-20261225-02〕——mootdx/TDX 的 000832 为另一只指数禁用） | 东方财富 / 腾讯 / 新浪 | 免费、无 Key、零配置；非官方公开接口，稳定性与时效不作承诺，mootdx 和 tushare 都未返回时依次尝试 | 无需任何操作，脚本自动使用 |
| 转债市场估值聚合五序列（cb-price/premium/premium-band/parity/ytm-median，18:10 batch-liquidity 链内，2026-12-16 接线） | 集思录（jisilu webapi） | 免费、无 Key；免登录仅前 30 条排行→防有偏闸门有效样本 <100 拒绝落盘；TLS 指纹挡 urllib/requests，取数走 subprocess curl+退避重试（update_cn_liquidity.py cb 块） | 可选：浏览器 Cookie 整串写 config/jisilu.env 键 CB_JSL_COOKIE（免费注册后复制；无效/过期 cookie 与游客逐字同响应，2026-12-22 分诊） |
| 全球指数 / 宏观 / 韩股 / 外盘期货（纳指、标普500、道指、费半、美十债、美元指数、伦敦金、伦铜、WTI、布伦特原油、海力士、小型纳指连续、恒生科技） | Nasdaq 指数 API / 东财环球 / 新浪环球 / 腾讯环球 / CNBC / FRED | 免费、无 Key、零配置；按 watchlist ticker（^IXIC、^GSPC、^DJI、^SOX、^TNX、NQ00Y、DX-Y.NYB、XAUUSD=X、HG=F、HG00Y、CL=F、BZ=F、000660.KS、HSTECH）映射自动命中；^TNX 主源东财 171.US10Y 实时快照，断连三级降级：CNBC `US10Y`（Tradeweb 实时、美盘收盘对收盘口径，与东财水平差 <1bp；quote.cnbc.com 无浏览器 UA 时 http=000）→ 新浪 `globalbd_usg10y`（只取水平不取涨跌——北京日切口径的日变动与美盘真变动可反号）→ FRED `DGS10` T+1（2026-11-26 接线 Q-20261126-11，东财打桩断连实测 CNBC 接管 4.864/-3.8bp，生产首接管后补记日期），NQ00Y 走东财 103.NQ00Y 实时（CME E-mini NQ 当月连续，24 小时交易）+新浪 `hf_NQ` 备用（2026-11-26 接线，东财打桩断连实测接管；腾讯无此合约映射），韩股海力士走东财 `177.000660`（唯一 keyless KRX 源），HSTECH 走东财 124.HSTECH（2026-11-09 实测 11-06 收 4078.23 与 R20261108-13 对拍一致；东财断连时腾讯 `hkHSTECH` / 新浪 `rt_hkHSTECH` 双备份，2026-11-09 同日实测收盘 4040.730/-0.92% 与东财口径逐位一致，rt_hk 布局 open/昨收字段序与 A 股系列相反）；^GSPC/^DJI 走东财 100.SPX/100.DJIA 主源（2026-11-11 接线，11-10 收盘 7520.93/-0.38% / 52231.89/-0.30% 对拍 AP/CNBC 逐位一致；断连时腾讯 `usINX`/`usDJI` 备份）；^IXIC 东财 `100.NDX` 备份（该码为 composite 非 NASDAQ-100）；伦铜东财 `109.LCPT`（综合铜03，新浪环球 `hf_CAD` 同为 LME 3M）、COMEX 铜连续 HG00Y 东财 `101.HG00Y` 主源+新浪 `hf_HG` 备用（2026-11-12 接线，昨结 629¢/lb 对拍 COMEX 11-11 收盘一致；报价美分/磅，与伦铜联合算 COMEX-LME 价差=美国精炼铜关税交易退潮仪表）、WTI/布伦特原油东财 `102.CL00Y`/`112.B00Y` 主源+新浪 `hf_CL`/`hf_OIL` 备用+腾讯同码三重备份（2026-11-26 接线 Q-20261126-11，东财打桩断连实测新浪接管，生产首接管后补记日期；涨跌=现价−昨日结算价，周末快照回滚周五；东财 kline 历史回补同 secid，新浪全球期货日线因北京日切不入历史）、美元指数新浪 `DINIW`；腾讯环球 `hf_` 族代理新浪同名码（qt.gtimg 布局逐字段同位，field 1=涨跌幅不作锚、change 自算；老 nf_ 族已下线；`hf_NQ`/`DINIW` 不代理）；**另两条东财宏观通路（均无 Key）**：push2his 跨资产历史日线回补（`update_cross_asset_history.py`，默认 800 天；限流=端点级为主（2026-12-07 D5-c 勘正：push2his 封禁期间 push2 快照与东财基金端点照常返回，不同池；11-09「14 连发小时级封禁」仍为 push2his 端点内判例，12-06 家族第 4 案判例 48h+），脚本已内置票间节流+重试）与 datacenter 国内 Shibor/社融/中国 10Y 国债收益率（`update_cn_liquidity.py`，与财报日历同通路；社融源为 MOFCOM，失败只告警不阻塞；DR007 严格口径未接，Shibor-1W 为信用拆借口径；中国 10Y=东财 datacenter `RPTA_WEB_TREASURYYIELD`（EMM00166466），中债估值 EOD 日频 T+1，2026-11-13 接线——国内红利股息差锚读数以此为准，与 ^TNX 实时快照不同源不同步）；**票级历史主源覆盖**（2026-12-25 Q-20261225-02 全做+12-26 r7 修复波①；`HISTORY_SOURCE_CHAINS` 链式路由——失败/空返回沿链右移降级留痕，浅返回〔非空但首行晚于窗起〕按源分流=腾讯/中证腿弃浅降级、Nasdaq/新浪/FRED 全窗源接受写入〔12-26 r7 复查 M1：窗起至首行间无该源数据=假日/幻影日期非截断〕，东财退各链尾兜底）：^SOX→Nasdaq 官方 historical API（symbol=SOX，2026-11-09 接线，548 行全窗 2024-09 起且双锚点 11-05 收 9011.14 / 11-06 收 9390.25 与档案逐位一致；东财 251.SOX 仅 2026-07-06 起 89 行=深度受限降级路径；腾讯 ifzq usSOX 日线 K 线为空数组不接入）→东财；^IXIC→Nasdaq COMP→腾讯 usIXIC 中段兜底（nasdaq 域拒连实案对冲）→东财 100.NDX；^GSPC→腾讯 ifzq usINX（带日期返回空数组=全史仅 1 行只够日增量，12-26 实测）→东财 100.SPX；^DJI→腾讯 usDJI→东财 100.DJIA；HSTECH→腾讯 hkHSTECH（不带日期参数返回最新 ~320 行，深窗超 320 行自动落东财〔r7 I3〕）→东财 124.HSTECH；^TNX→FRED DGS10（fredgraph.csv 零 key、T+1；H.15 单值 OHLC 平铺 percent 同刻度；取数异常已包 RuntimeError 随链降级，r7 C1）→东财 171.US10Y；000832→中证官网 index-perf（发行方官方权威零 key，12-22~24 与腾讯逐位互证）→腾讯 sh000832→东财 1.000832；HG00Y→新浪全球期货日线 HG（**北京日切口径**与 XAU 同源族同约定〔用户拍板接受〕；美分/磅同口径零 scale，东财降级行 ×100 只动 eastmoney-kline 指纹）→东财 101.HG00Y；XAUUSD=X→新浪全球期货日线（symbol=XAU，2026-11-09 接线，565 行全窗 2024-09 起、11-06 行全 OHLC 与快照行逐位一致——与实时 hf_XAU 快照同源族同日切口径；API 返回 2006 年起全史，本地按回补窗过滤；无东财降级，主源失败按 fail 计）；东财主源仅 NQ00Y/DX-Y.NYB/HG=F/CL=F/BZ=F 五票（无链条默认 ("eastmoney",)）；**NY Fed ON RRP 每日用量**（`us-rrp-daily`，2026-11-22 接线：主源 NY Fed markets API 官方桌面操作一手数据（`update_us_liquidity.py`，**日期参数带连字符，紧凑格式 HTTP 400**）、备份 FRED `RRPONTSYD`（T+1），双源 11-20 对拍逐位一致；18:25 独立档 cron automation-2b56f6a0 + `batch-us-liquidity` 账本；两房 P&I 付息窗口每月 15-25 日由日报跨资产段自动标注；缓冲垫语义见 workspace/monitoring/liquidity-dashboard.md）；**HY OAS 信用利差**（`us-hy-oas`，2026-11-23 Q-20261123-04 接线：FRED `BAMLH0A0HYM2`（ICE BofA US High Yield OAS，T+1），% ×100 存 bp；18:25 同档 `update_us_liquidity.py` 第二系列，失败只告警不阻塞 RRP；科技回补三灯清单 1c 否决腿数据源）；**达摩达兰标普500隐含 ERP**（`us-erp-monthly`，2026-11-23 Q-20261123-05 接线：`Damodaran 官方 ERPbymonth.xlsx` 固定文件名整本全量（218 个月 ~48KB），`update_damodaran_erp.py` 每日幂等拉取=他本人月初更新后数日内自动捕获；ERP (T12m) 主值存 %、上下文（SP/TB/sust/ER）进 note；日报宏观段 `{ERP_SECTION}` 自动渲染读数+历史分位+陈旧 45 天标注；要价温度计只记读数不作灯，`batch-damodaran-erp` 账本）；**A股货币ETF场内折溢价**（`cn-money-etf-prem-511880`/`cn-money-etf-prem-511990`，2026-11-27 Q-20261127-01 接线：511880 银华日利净值漂移型走 pingzhongdata `Data_netWorthTrend` 主源（fund.eastmoney.com/pingzhongdata/{code}.js）+天天基金 lsjz 备份（api.fund.eastmoney.com/f10/lsjz，分页参数 fundCode/pageIndex/pageSize=20、页数=(回看 K 线根数+40)÷20+2——限流排查 footprint；与 push2his 分池（2026-12-07 D5-c 实证：push2his 封禁期间 pingzhongdata→lsjz 照常拉到净值；原「[推测] 共享 IP 级限流」证伪）；双源对拍一致）× mootdx 收盘，511990 华宝添益（原 511988 已换码）固定净值型走收盘÷100 锚——**lsjz/fundmobapi 对固定净值型货基 DWJZ=万份收益非单位净值，禁止跨基金复用解析**；`update_money_etf_premium.py` 挂 18:10 批量第 4 条链内 `batch-money-etf` 账本（主锚 511880 失败=非零、第二腿 511990 失败只告警）；盘中闸门=北京时间 <15:05（`INTRADAY_CUTOVER`，Asia/Shanghai）末根动态 bar 丢弃不落盘、误写死者 `--force` 覆盖修复（Q-20261128-03，2026-11-28 评审 I-6）；除权修复=F10 除权标签比价格除权提前一交易日（三年假溢价 +174/155/115bp 实锤）→净值回落日用前一日净值对价（回落 ≥0.05% 才算除权，数据下修不误标）、除权标签日修复后仍超 ±30bp、错位期（标签日后读数回到 ±30bp 内之前；含价先于净值除权的前向对价形态，2026-11-30 评审 A-I2）读数、或 \|bp\|>200 口径断裂毒行均弃用但必可见（data-close missing+日报段「近期弃行」提示，2026-11-28 评审 C1 修根）；触发线连续 2 日 <-5bp 且双基金同向（两行须相邻交易日，以上证指数交易日序列为准；基线 2025-06~2026-11 P5=-0.8bp/P95=+2.8bp 样本内未出现），触发时联动上证/Shibor-1W/中国 10Y 国债（语境按读数日 asof 对齐）标注 risk-on/risk-off/方向不明（嫌疑级不裁决；risk-off 三件套含债跌=10Y 单日上行 ≥+3bp，2026-11-29 Q-20261128-03 ③ 预注册）；日报段 `{MONEY_ETF_SECTION}`，读数截至上一交易日（货基净值 T+1 披露））；**美国 3-2-1 裂解价差**（`us-321-crack`，2026-11-28 Q-20261128-04 能源腿接线：三腿统一 yfinance 前月连续 RB=F/HO=F/CL=F（ET 日切、同源同滚）派生 (2×RB+HO)×42−3×CL 再 ÷3，存 $/bbl——Mills 引「裂解价差六周 -36%、汽油期货两月 -45%」的能源腿降温领先指示器；**禁止与本地 `CL=F.jsonl`（新浪北京日切快照+东财 kline 混装）跨源拼腿**，11-28 探针同日对拍 yahoo CL=F 83.08 vs 本地 sina 行 85.817；守卫=三腿日期交集缺腿不写行+RB/HO $/gal→$/bbl 单位断裂毒带（20~150）可见拒收+价差毒带 [-20,80] $/bbl；`update_crack_spread.py` 手工档无 cron（`batch-crack-spread` 账本两行制），12-09 FOMC 三分支复盘观察清单数据源，复盘窗前手工跑；**时段限制（2026-11-30 评审 A-I3/D-I2 修根）**：三腿是 CME Globex 近 23 小时连续交易，ET 18:00 结算确认线之前的 yfinance 日线末根是进行中 bar → 脚本一律丢弃不落盘并 log，建议北京 07:00（夏令 06:00）之后跑；盘中误写死的行用同命令加 `--force` 重跑覆盖（跳闸门+同 (series,date) 覆盖写+逐日申报）） | 无需任何操作，脚本自动使用 |
| 港股 / 韩国 / 芬兰小股票池 EOD 备用 | EODHD | 免费账户当前为 20 次调用/日，可取任意 ticker 过去一年 EOD 历史；不是实时行情 | 把 key 写入 `EOD_API_KEY` |
| 美股 EOD / profile / 财报日历 / 日报宏观段 | FMP Basic | 免费 Basic $0/月：250 次/日、5 年历史、EOD-only（美区）。**2026-12-09 D-C 换新闭环**：用户自申请新钥匙实测有效（stable 三端点 200，AAPL/MSFT/^VIX 逐位真数据）；同日发现仓内 `/api/v3` 全族系遗留端点（2025-08-31 起新账户一律 403 Legacy Endpoint、批量 symbol 是付费档 402 Premium）——**钥匙有效 ≠ 仓内可用**，fetch_market_data/fetch_macro_data/check_setup 三脚本当日迁 `/stable`（路径参数改 query 参数），字段断裂归一：`changePercentage→changesPercentage`、`marketCap→mktCap`、`exchange→exchangeShortName`、`earning_calendar→earnings-calendar`（连字符）+ `epsActual/revenueActual→eps/revenue`（stable 无 time 字段，缺省 None）。**免费档符号域门控实测**（60s 冷却+20s 间隔单发复核，非突发限流）：个股 AAPL/MSFT、SPY、^VIX、BTCUSD、BZUSD 可用；QQQ/IWM/GLD/USO/CLUSD/VIXY 与批量 symbol 402 → macro 段部分符号 missing 降级为常态（WTI/油/金主显示走东财环球主源不受影响）。每日配额核算 ≈ 美股票数+macro 11+财报日历 1，远低于 250/日。**修根顺带**：requests 异常字符串内嵌完整 URL（`apikey=`/`token=`/`api_token=` 明文）→ fetch_market_data `log()` 单点掩码（`sanitize_secrets`）+ macro `fmp_get`/check_setup 各自单点，degradations 的 error 字段同掩（同族 FMP/Finnhub/EOD 三源全覆盖） | 把 key 写入 `FMP_API_KEY` |
| 后台 wiki 自动标签 / 播客摘要 | 任一兼容的 LLM API | 通常按量计费；不是 Core Mode 前提 | 在 `config/pod2wiki.env` 选择 provider 并填写 `LLM_API_KEY` |
| 多市场行情（Agent 扩展） | Longbridge Skill | 独立安装与授权；外部 Agent 扩展，不是日报脚本内置源，与本仓 `config/*.env` 体系无关 | 按官方指引安装授权（open.longbridge.com/zh-CN/skill/） |

交互会话可以由当前 Agent 完成摘要和标签，不需要独立模型 Key；播客使用 `--agent-handoff` 准备原文和待处理队列。

FMP 的免费 Basic 不能概括为“免费全球行情”；官方当前把 Global Coverage 放在更高套餐。Tushare 的免费日线也不等于所有 A 股数据免费。Hub 会在缺少 key 时保留报告骨架并标记缺口，不会编造数据。

## 三条最短路径

### 1. 美股：零 Key 先跑通

```bash
python3 -m pip install -r requirements.txt
python3 tools/daily-watch/scripts/check_setup.py --init
```

把几只美股加入 `config/daily-watchlist-watchlist.md`，然后运行：

```bash
python3 tools/daily-watch/scripts/generate_daily_report.py
```

个股基础行情会先尝试 FMP（如果配置），缺失时自动走 Nasdaq。宏观、财报日历等仍可能因为没有 FMP key 而显示 `N/A`。

### 2. A 股：mootdx 零 Key 主源 + Tushare 备用

A 股主源是 mootdx（通达信 TCP 7709 直连，实时快照，覆盖 ETF），无 Key 零配置，只需装依赖：

```bash
python3 -m pip install -r tools/daily-watch/requirements-mootdx.txt
```

mootdx 首次取数会逐台验证通达信服务器（TCP 通不等于协议通），全部失败时记 5 分钟负缓存并自动降级 tushare / 东财 / 腾讯 / 新浪，不会让日报失败。`DISABLE_MOOTDX=1` 写入环境可整体停用。watchlist 里 880/881 段板块指数用 `.TDX` 后缀接入（如 `881075.TDX` 贵金属），走 index_bars 日线，volume 为板块成分合计。

通达信协议走 TCP 7709 **明文传输、无加密**，且数据非交易所官方授权口径——行情仅供个人研究参考。

可选增强：接入 Tushare 作为首备用（EOD 权威昨收、港股日线也靠它）：

1. 在 [Tushare](https://tushare.pro/register) 注册、补全资料并在个人中心取得 token。
2. 安装额外依赖：

```bash
python3 -m pip install -r tools/daily-watch/requirements-tushare.txt
```

3. 在 `config/daily-watchlist.env` 填写：

```dotenv
TUSHARE_TOKEN=你的_token
```

4. 股票代码使用 `601857.SH` / `000001.SZ`，再运行检查：

```bash
python3 tools/daily-watch/scripts/check_setup.py
```

> **tushare 财务接口的日期参数语义（2026-12-05 max 评审协调者两案实测）**：财务类接口（`income` / `balancesheet` / `fina_indicator` / `forecast` / `express`）的 `start_date` / `end_date` 是**公告日期**窗，不是报告期窗——按报告期取数用 `period="20251231"`（单期），或拉全量后按 `end_date` 过滤；直觉式「报告期窗」参数会让最新一期静默缺行（年报要次年 4 月才公告），TTM／连降计数少一期不报错。行情类接口（`daily` / `daily_basic` / `adj_factor`）的 start/end 才是交易日期。另：`daily_basic.total_mv` 单位是万元；`adj_factor` 在停牌日也有行而 `daily` 没有，二者日期集之差即停牌日。

### 3. 多市场个人研究：启用 yfinance

```bash
python3 -m pip install yfinance
```

在 `config/daily-watchlist.env` 填写：

```dotenv
ENABLE_YFINANCE=1
```

yfinance 是 FMP、Nasdaq、Finnhub、EODHD 之后的最后降级源。它不是 Yahoo 官方 SDK，项目作者明确提示数据接口仅适合个人用途；公开产品或商业用途应另行确认数据授权。

EODHD 在 Hub 中走免费档可用的 EOD 历史接口，取最近两个交易日计算涨跌，不冒充盘中实时价。

## Key 放在哪里

- 行情：`config/daily-watchlist.env`
- LLM：`config/pod2wiki.env`
- 飞书推送（日报通知渠道，非数据源）：`config/feishu.env`——`FEISHU_WEBHOOK_URL` 或 App Bot 三元组，示例与接法见 `tools/daily-watch/README.md`「飞书推送」节
- 不要把真实 key 写进 README、AGENTS、聊天截图或 Git 仓库。
- `config/*.env` 已被 `.gitignore` 排除，但仍建议在提交前运行 `git status` 检查。

检查当前状态：

```bash
python3 system/scripts/check_workspace.py
python3 tools/daily-watch/scripts/check_setup.py
```

Windows 用户把 `python3` 换成 `python` 或 `py -3`。

## 官方入口

- [mootdx 项目与文档](https://github.com/mootdx/mootdx)
- [FMP Pricing](https://site.financialmodelingprep.com/developer/docs/pricing)
- [Tushare 积分与权限](https://tushare.pro/document/1?doc_id=290)
- [Finnhub API Docs](https://finnhub.io/docs/api)
- [EODHD Pricing](https://eodhd.com/pricing)
- [yfinance 项目与使用边界](https://github.com/ranaroussi/yfinance)

<!-- 文件说明：安装后免费与低成本数据源的选择、配置和验证入口。 -->
