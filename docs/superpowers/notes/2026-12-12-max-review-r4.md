# 2026-12-12 max 评审 r4：近期变更（`232e0d6..d11ebe0` 六笔 + 价值回归 fork `ff764a1..606ef38` 四笔 + 本地侧）

## 一、范围判定

- **主仓六笔**：`bef8c93`（12-10 r3 修复波·代码与测试）/ `f370ee5`（r3 修复波·文档卡面+评审报告入库）/ `7b614ce`（价值回归 fork 管理 + 核验补 `market_data_missing` + D6 根级 pytest/ruff 配置）/ `f4dccca`（ui.yml concurrency job 级→workflow 级）/ `185ba6a`（盘前自检 b 项补第③检 skill 副本）/ `d11ebe0`（12-12 凌晨登记收尾）。
- **嵌套工具仓** `tools/value-reversion`（fork `hub` 分支）四笔：`8e9971e` 日线改名 / `3681650` 港股年报参数名+列名双兼容 / `c19919a` akshare 钉 `==1.20.76` / `606ef38` py_mini_racer 单例。
- **本地侧**：queue Q-20261210-06 全行、friction-log 12-10~12-12、active-context、三档 cron prompt（生产导出件）、CI / Hub UI runs、上游 PR #3（Benboerba620/visual-stock#3，OPEN）。
- 与上轮衔接：r3 封存 `8e3ff72`+当日叠加；`fc6d27e..232e0d6` 三笔属并行场 Q-20261210-04 评审对象，本场不重评。
- 推送态（主检出核）：六笔均已上 origin/main；CI 四次 push 全绿（`7b614ce`/`f4dccca`/`185ba6a`/`d11ebe0`），Hub UI run 48791654643 两腿全绿（f4dccca 修复后首验证）、48764495769 cancelled（修前实证案）。fork：`origin/hub=606ef38`、`origin/pr-akshare-compat=5659610`（ls-remote 实核）。

## 二、方法

三席串行 A→B→C（沙箱 `/tmp/maxreview-20261212-{A,B,C}`，HEAD=`d11ebe0`，密钥零叠加、nonet 逐行分类）+协调者逐条回源。席 A=主仓代码与测试（90 发有效变异）；席 B=外部工具仓四笔+运行链对接（本地路径克隆 + 真实数据只读拷贝 + 9 组根因实验 + 8 发变异）；席 C=文档/协议/CI/登记面（提交↔树改动级对照、CHANGELOG 数字复算、prompt↔skill 52 键对拍、登记面三面对账、CI run 事实件逐 job 对拍、PR 逐条）。协调者另做：独立线索 15 条（K 系列）回源、bef8c93 逐提交健康检查抽查、席 B 关键实验亲手复现、席 C 七项「需协调者代查」全部落实。

**执行事件**：①协调者搭台失误（线索文件与任务书同目录，首派席 A 开工读到线索）→ TaskStop、残件隔离、08:52 干净重派（见 14.1，friction-log 已记）；②席 B 10:0x 撞账号限额（Start Plan 余额不足）→ 盘面核实后同 agentId 唤醒续跑成功（friction-log 已记）。

## 三、结论

**定稿 0 Critical / 7 Important / 29 Minor；席 A 判可合入，席 B、席 C 判 With fixes。**

- Important 七条：B-I1（mini_racer 根因表述三处不符，实测=并发构造）、B-I2（钉版与 Python 3.9+ 支持面冲突）、B-I3（606ef38 零测试锁）、B-I4（上游 PR 对旧 akshare 用户是镜像回归）、B-I5（港股年报「两套都认」只在列名层验证）、C-1（盘前 prompt+skill「另查两项」计数词残留，含波及两处）、C-2（盘前档 paused 无启停留痕 + a–e 自检整组停摆敞口登记不全）。
- 六笔提交与四笔 fork 的功能目标全部成立且生产已验证（12-11 18:47 全流程跑通、CI 全绿、看板三面互证）；Important 集中在**认知勘误、上游外推面、测试锁缺口、登记纪律**四类，无「合并即坏」缺陷。
- 范围外撞见一项生产数据问题（X-1，HG00Y 单位断裂），单列第九节，处置待拍板。

## 四、席 A：主仓代码与测试（0C / 0I / 12M，判可合入）

基线：护栏下全量 `pytest tests` = 1728 passed / 12 skipped（1740 收集）；ruff 0.15.10/0.15.11 双版全净；guard_selftest PASS；freeze_date_sweep 对四个新测试文件 +30/+90/+180/+365 全绿（日期全注入无写死）。变异 94 发（去重后 90 有效）：74 杀 / 16 存活，零锁 11 发；nonet.log 14 行全部为自检保留段探针。

| # | 位置 | 问题 | 判 |
|---|---|---|---|
| A-M1 | `bef8c93` 提交信息 | 测试发数「+6/+9/+4」实为 +3/+6/+1（`def test_` 计数）；同笔 CHANGELOG 才是对的。已推送不回写，勘注即可 |≡C-M1 |
| A-M2 | `tools/daily-watch/README.md:478` | `generated_at` 描述滞后于 m1 三级兜底（最后一级恰是导出时刻） | 事实 |
| A-M3 | `check_value_reversion_run.py` | exit 2 契约对「可读但子结构异常」不成立：funnel=int / by_market=list·str / steps 值=str 四形态走 Traceback+exit 1（无 JSON）；cron 侧「exit 非 0→警告」兜底不静默。协调者独立复现 | 事实 |
| A-M4 | `export_hub_market.py:70-71,133-135` 等 | I2 勘正里「池内实测最大 1.58、近 60 根约 1.20」两数均不准——协调者全池复算：全历史最大 **1.9895**（512000.SH 除息步）、近 60 根最大 **1.25**（688498.SH 跌停）、1.5797 系「近 250 根」口径。阈值 2.5 仍成立（余量 1.26 倍）。I2 主题即「依据与事实不符」，替换数字又错一次 | 事实 |
| A-M5 | `tests/test_review_infra.py:61-67` | 源码锁覆盖不全：`.invalid` 规则只管 `HOST_` 前缀 Assign、IP 正则只认 IPv4——真实域名放非 `HOST_` 常量 / IPv6 字面量三发逃逸；IP 字面量半边（首案形态）锁死 | 事实 |
| A-M6 | `ruff.toml:10` | D6 ruff 半边只排除 `tools/value-reversion`，同族 `tools/ai-signal`（.gitignore:18、upgrade_workspace.py:25 在列）没排；显式传路径需 `--force-exclude`。pytest 半边（testpaths）对任何外部仓通用 | 事实 |
| A-M7 | 导出器留痕 | `spark_broken` 独断分支与 `prior` 空仍留痕分支零锁（EX-05/24 存活）；HEAD 行为正确 | 事实 |
| A-M8 | `hub-ui/lib/market-reader.ts:40` | I1 跨语言路径锁只有 Python 一侧，TS 读取点无任何测试钉——I1 原故障形态可经 TS 侧复发 | 事实 |
| A-M9 | 核验脚本 | `EXPECTED_MARKETS` 去 A 股、三处类型容错共四发零锁（CV-18/31/32/33） | 事实 |
| A-M10 | `export_hub_market.py:233-241` | `generated_at` 三级兜底格式不统一（日期 / UTC 微秒 ISO / 本地 ISO）；第二跳北京 0-8 点导出会标前一天；reader 顶部标签取前 10 位契约未破 | 事实 |
| A-M11 | `pytest.ini`/`ruff.toml` 注释 | 两条使用边界未写：显式路径需 `--force-exclude`；根 pytest.ini 今后加任何选项会漏进外部工具自己的测试 | 事实 |
| A-M12 | 三处小疵 | pytest.ini「12 个测试文件」vs 同笔 CHANGELOG「17 个」（协调者裁决：上游快照树实为 **17**，pytest.ini 与 r3 13.5 的 12 均错）；review-infra README「macOS 无任何其余测试会红」欠准（自检本身会红）；导出器注释「窗内断裂不含接缝」与实现出入（行为无差） |≡C-M7（第一子项） |

亮点：健康检查解释器链 14 发变异全杀（本波锁得最扎实）；核验脚本对真实 12-11 run.json 输出与协调者独立复算逐数一致；导出器 79 行逐字段零差异；接缝守卫在真实数据上已实际挡下 HG00Y 断裂（见第九节）。

## 五、席 B：外部工具仓四笔 + 运行链（0C / 5I / 7M，判 With fixes）

基线：工具自带测试 172 passed / 0 failed（启动器借 pytest、依赖取自工具 .venv）；克隆收工干净、sha256 对拍基线。变异 8 发：3681650 两发有锁（M-E/M-F 红），606ef38 四发 + 8e9971e 两发**全存活=零锁**。nonet.log 78 行全部为离线全流程跑触发的 `finance.sina.com.cn` DNS 解析尝试（护栏先判后连全拦），真实连接 0 次。

### Important

- **B-I1【事实，协调者亲核】`606ef38` 根因表述三处不符**。提交信息 / PR #3 正文 / friction-log 12-11 条均写「350 只取数后内存水位高→再新建实例→地址池预留失败」。实验证伪：干净小进程（maxrss 50MB）3 线程并发构造即 FATAL SIGTRAP（席 B E3；**协调者同款复现 rc=133、stderr 2 处 FATAL**）；先吃 4 GiB 再单线程新建 ×5 正常（E6，协调者复现存活）；构造加锁后 3 线程共存正常（E10）；顺序两实例共存正常（E1）。真因=**两个构造在 V8 初始化窗口内并发交叠**。**协调者勘正细节：竞态而非每次构造必崩**——协调者单发版（每线程构造 1 次、共 3 次）存活，30/200 轮版秒崩；生产 3 线程×每只股票重复构造的形态下概率极高。12-10 未暴露的解释不变（改名后回放层空过、MiniRacer 从未被构造）。**代码不用动**：补丁把 N 个并发构造收敛为 import 期 1 次单线程构造，对真因同样是正确修复。待落=friction-log 勘误注记 + PR #3 留评论勘误（防上游按「内存」方向修）；「350 只→崩溃」的叙事让本仓 workers=3 的真实结构在记录里隐身了。
- **B-I2【事实】`c19919a` 与 Python 支持面冲突**。akshare 1.20.76 `Requires-Python: >=3.11.5`（METADATA 实核），而 install.sh:7/23-36、install.ps1、工具 CI py3.9 腿（ci.yml:13）、两份 AI 文档均宣称 3.9+；`requirements-dev.txt -r requirements.txt` 使 CI py3.9 腿吃到钉。py3.9/3.10 装机在 pip 步被拒；fork CI py3.9 腿预期红（Actions 日志待验证）。修法=宣称下限抬 3.11 并五处同步 + 钉版行加注释。
- **B-I3【事实】`606ef38` 零测试锁**。tests 对补丁四名零命中；删补丁调用 / 破坏转发 / 删幂等护栏 / 改创建时机（惰性）四发变异全量 172 绿——补丁被删时生产无红信号、回到 SIGTRAP。M-D 同时证明「import 期建实例」是修法承重墙（改惰性后并发首触即崩）。修法=离线锁测试（类替换断言 + context_count==1 + 代理 eval）。
- **B-I4【事实（读码）+后果推断】上游 PR 对旧 akshare 用户是镜像回归**。PR 三笔（不含钉版）把日线无条件改新名（`akshare_source.py:277,281`），而旧名 1.20.46 才改名（renames.json :1460/:1644 实核）——上游用户 akshare 1.17~1.20.45 时 AttributeError 被源链（`avr/sources/__init__.py:164-166`）收成「取不到行情」，行情/回放/计划层静默全空、daily 仍 exit 0「完成」（与 C1 同形反向）。PR 正文未提此面。修法=日线两处 hasattr 双分派（与 `_hk_report` 同法）或 PR 写明需 ≥1.20.46。
- **B-I5【事实】港股年报「两套都认」只在列名层验证**。解析只认 13 个科目名串、金额无单位/币种校验（`akshare_source.py:206-227`）；扰动实测：科目名漂移→静默 NaN（规则层记「数据缺失」）、金额单位翻转→**静默错 10^6 倍、现金流规则照常出数**。生产 350 份 financials 缓存全 12-06 快照——真实新版接口路径从未真跑。维持 r3 挂的「年报季前联网探测一只」，另建议解析层加数量级 sanity check；PR 表述把验证范围限定到列名层。

### Minor

B-M1 幂等护栏机制不可达（类身份比较模块重执行恒 False，效果靠代理链式语义兜住，标记应放 py_mini_racer 模块属性）；B-M2 替身类三处表面差异（with/close/isinstance）现无消费方；B-M3 补丁使 py_mini_racer 变全 CLI 硬依赖（E7 实测 check/track exit 2、base 同条件 rc=0，「没装 akshare 也能跑演示」被打破；现实风险低，修法=补丁移进 `_ak()`）；B-M4 「新浪两处 JS」表述漏第三条路径（`stock_industry_change_cninfo` 用 cninfo.js/CryptoJS，补丁类层面替换已覆盖、E4 200 轮实测安全，仅论证不完整）；B-M5 核验脚本两漏报一误报形态（整市场 `status=error` 静默 / `on_missing: pass` 配置漂移静默 / 成片无标记 missing 按设计告警；其余契约逐项核实全部成立）；B-M6 四笔均未登记工具仓 CHANGELOG；B-M7 prompt 第 7 条「等 daily.log 出现当日新行再判定」无时限（SIGTRAP 崩死时当日行永不出现，无人值守可能无限等——修法=加时限、优先看进程退出码）。

### 逐笔声明核实（要点）

`8e9971e` 五条声明全成立（含 12-11 真实重取缓存运行时对证）；`3681650` 七条成立（限列名层，见 B-I5）；`c19919a` 两条成立（本机 py3.11 范围内）；`606ef38` 十二条中「内存水位高」根因不符、「修法证实了根因」不成立（单例对两假说都消除，实验判别出真因是并发）、「幂等护栏」效果成立机制描述不实、「每实例预留大块连续虚拟地址」无法核实，其余成立。

## 六、席 C：文档 / 协议 / CI / 登记面（0C / 2I / 11M，判 With fixes）

### Important

- **C-1【事实】盘前 prompt b 项与 skill 副本「另查两项」后列三项——计数词残留**。`premarket prompt:5` 与 `system/skills/daily-watch.md:82`，均随 185ba6a 同笔落；同段文本自己写着「计数词禁用」。同族第 4 案（11-28 D-I3/M24、12-09 r2 m12 之后本波再犯）。波及两处：d11ebe0 勘注后 CHANGELOG「盘前自检扩两项」标题与三检实况不符；f370ee5 信息①「补四条行为约束」括号列了五项。修法=删计数词（「文件存在时另查：」）+ prompt export→替换→CronUpdate→verify（盘前档 paused，恢复前改完零生产风险）+ skill 同波 + CHANGELOG 勘注。〔协调者 K2 独立撞线，合并〕
- **C-2【事实｜pause 时刻与操作者待验证】盘前档 paused 无启停留痕，且停摆敞口登记不全**。friction-log 全文「paused」仅 4 处均与本档无关——AGENTS「cron 档启停留痕」（12-07 I-13）的立法动机（freeze_date_sweep 12-02 案）重演第二例。**协调者代查补齐事实**：automation_runs 最后一次运行=**12-10 08:35:05**，12-11（周五交易日）08:35 无运行；`2026-12-11-premarket.md` 存在但 mtime=06:00（12-11 凌晨放行 D1(a) 的会话手工生成，非档产出）；sqlite `enabled=0 / lifecycle=paused / updated_at=12-12 07:46:37`（prompt 更新时刻）、next_run_at 停在 12-11 08:35；pause 操作者无审计（工具层无启停记录）。敞口不止③检：**盘前自检 a–e 整组停摆**——含 e 项 `run_archive verify` 闸门（「拍板包收尾机械步」的事后检出线）恢复前全部不运行（12-11 恰有手工生成兜底，属偶然不是机制）。修法=friction-log 补一行（automation id+停摆窗口+原因待确认）+ queue/active-context 补「verify 闸门停摆」敞口；是否恢复档位由用户定。

### Minor

C-M1≡A-M1；C-M2 bef8c93 信息③「README 凭据扫描节补两段式口径」声明落后树——该节实随 e8e92b5（12-09 包④⑥）已落，bef8c93 的 README 改动实为探针保留段 / AF_UNIX 豁免 / 已知坑三节（协调者 diff 实核）；C-M3 f370ee5 信息⑤「条目文本零改动」对 fc6d27e 条不成立（移位同笔加 214ch 勘注；另两条被移条目也加勘注且信息未声明；CI windows 两条真零改动 ✓）；C-M4 f4dccca 搭车——CHANGELOG「fork 管理」条整段更新与本笔 ui.yml 无关、信息未声明（内容正确、时间线自洽）；C-M5≡K1（185ba6a→d11ebe0 跨笔未写落点，见第八节）；C-M6 queue「ubuntu 先起→windows 被取消」与事实件相反（windows 10:31:45Z 先启动被后启动的 ubuntu 取消；f4dccca 信息「后启动取消先启动」自洽；gitignored 侧可勘正）；C-M7≡A-M12 第一子项（12 vs 17，协调者裁决=17）；C-M8 skill 142 行对 18:10 prompt 两处同步缺口（缺「明细见输出 market_missing」转引、缺「次日同档自愈」预期）+ ③检「已安装但 run.json 从未生成」分支未写明；C-M9 friction-log 两条「待拍板」未回填已落（12-11 mini_racer 条→185ba6a、12-10 D6 条→7b614ce）且无 12-12 条目（本场已补三条）；C-M10 PR #3 两处对外表述瑕疵（「调用方仓库的 friction log」指向不在任何公开仓的 gitignored 文件、「12-11 18:10 档第 7 环节/钉版」内部口径、港股年报双断点未真实发作未与实跑断裂区分）；C-M11 INSTALL Step 6.5 缺「先设 `--schedule` 后又配收盘档」的 launchd 卸载迁移路径（残留 18:30 腿无告警面，prompt 硬边界管不到机器级 launchd）。

### 亮点（登记↔树↔生产三面对账）

字符级声明全部复算命中：6473/6571/2854 字符、6414→6473=插入串长 59、skill +531B（行 1689→2220B）与 32877→32939B（行 +62B）、1.5797（series 复算 1.5796639）、1705=1682+8+14+1、1876=1705+171；CI 两案与 run 事实件逐 job 相符（含取消案秒级时序）；ci.yml 无同类 job 级 concurrency×matrix 形态；EXP 卡勘正按裁定逐句落；r3 报告入库结构完整。f370ee5④「核验脚本随 12-11 笔入库」是同波跨笔引用**写明落点**的正确示范——全波唯一一处没写落点的就是 185ba6a→d11ebe0（C-M5/K1）。

## 七、K 系列线索回源（协调者独立线索 15 条的去向）

| 线索 | 去向 |
|---|---|
| K1 185ba6a 声明超前树 | =C-M5，成立（树内只有 skill 一文件；CHANGELOG 面随 d11ebe0 落、未写落点）。拆笔判别法族同型第 3 例（ee68a35、951e43d 之后）；同秒双笔无 CI/健康检查信号。处置建议：协议「同波跨笔引用」条补一句「相邻秒笔同样要写落点」+族谱计数 |
| K2 计数词残留 | =C-1（Important），成立 |
| K3 mini_racer×线程池 | =B-I1，成立且席 B 实验更完整 |
| K4 606ef38 零测试锁 | =B-I3，成立 |
| K5 import 期硬依赖 | =B-M3，成立 |
| K6 港股年报仅合成夹具 | =B-I5，成立 |
| K7 INSTALL 新装机照文档装上游=复现 C1 | 事实成立（ff764a1 requirements `akshare>=1.17` 实核、REPO 写死上游）；由 B-I4/B-I2 联动覆盖，C-M11 补文档面 |
| K8 ③检跨午夜假告警 | 不立案（周一/节假日/补跑跨日推演均守得住；「已安装但从未生成」分支随 C-M8 补） |
| K9 核验脚本异常路径 | =A-M3，成立 |
| K10 fetch 标记跨仓契约 | 核实成立（`取不到` 前缀四规则实存、摘要落 `steps[stopped_at]`）；席 B B-M5 补三形态 |
| K11 健康检查摘要尾行 | 不立案（CH-04/05 已锁 stdout-only+stderr 兜底；现行测试面无实证脆弱形态） |
| K12 generated_at 格式 | =A-M10，成立 |
| K13 源码锁覆盖面 | =A-M5，成立 |
| K14 数字复核 | bef8c93 1690p/12s+ruff 0 错协调者抽查逐位一致；「变异 47 发全灭」清单未留痕不可复算（席 A 同文件复测 33 杀 4 存活，存活 4 发=A-M9）；1911→1740 以 171 发假目录等价复现 |
| K15 skill「暖缓存约 5 分钟」 | 成立，Minor（真实 4-10 秒；系上游 INSTALL 估算口径照搬，与新写「年报季后第一次约 35 分钟」并存） |

## 八、范围外撞见：X-1（生产数据，处置待拍板）

**12-11 日快照 HG00Y（COMEX 铜连续）单位断裂——11-18 同族第 2 案，换通路。**

- 事实链（席 A 撞见、协调者主检出实核）：`data/market/daily/2026-12-11.json` HG00Y `price=5.531 / previousClose=5.552 / source=eastmoney`（12-10 及之前 sina 561-563）；涨跌幅 −0.38% 与自带昨结自洽——东财 `101.HG00Y` 主源 12-11 返回口径疑为**美元/磅**（本仓序列口径=美分/磅）。12-11 收盘日报 :30 行「COMEX铜 5.53」、:263 口径注记仍写「报价为美分/磅」。看板市场页价格列同显 5.531、多周期被导出器接缝守卫置空留痕（「价位与序列量级不符」）——**本波导出器的守卫恰把它显了出来**。
- 污染面：写入端单位守卫拒写，权威序列 `HG00Y.jsonl` 尾行停在 12-10（560.9）——序列未污染但 12-11 缺一根；日报 COMEX-LME 价差 +124 USD/t 走 HG=F 通路自洽，未放大。
- 与 11-18 案的差异：上次=新浪备用源被用作**序列回补**写错单位；这次=东财**主源快照**口径疑变。若为主源口径永久改变，序列将每日被守卫拒写、HG00Y 静默停更。
- 待验证（需联网，东财域封禁在身）：东财端点是偶发还是口径变更。处置选项见第十三节 D1。

## 九、登记面与账本

- `run_archive.py verify` 全部干净（本波未动已入账产物，无需 amend）。
- 双登记：18:10 档两次 CronUpdate 与盘前档③检均有 CHANGELOG/queue 面——185ba6a 的 CHANGELOG 面滞后一笔（C-M5/K1）。
- cron 档启停：盘前档 enabled=0 无 friction-log 留痕（C-2）；无其他启停。
- CI/Hub UI runs 与声明对拍全中：48791654643 两腿 success、48764495769 ubuntu success+windows cancelled、48764496118 三腿全绿（ubuntu 3.10/3.12+windows 3.12，协调者腿级实核）、48900807322/48900712772 success。
- 逐提交健康检查：bef8c93 抽查 1690 passed/12 skipped + ruff 0 错（协调者实跑）；f370ee5/7b614ce 未复跑（CI 全量绿+席 A 基线 1728 绿旁证）。
- Q-20261210-06 行时间线：除 C-M6 一处因果写反外全部与事实对上；active-context 首行四锚点成立。

## 十、不可证 / 待验证清单

1. X-1：东财 101.HG00Y 口径是否永久改变（联网）。
2. 真实新版港股年报科目名词表/金额单位（年报季前联网探测一只，r3 已挂）。
3. fork CI py3.9 腿是否真红（Actions 日志）。
4. 「变异 47 发全灭」逐发清单未随提交留痕。
5. 并发构造 FATAL 在 Linux/Windows 是否同形；并发数=2 边界未扫（E6 只测到 4 GiB）。
6. 主检出是否装有 `tools/ai-signal`（A-M6 影响面）。
7. f370ee5/7b614ce 两笔健康检查未复跑（旁证绿）。
8. 盘前档 pause 的精确时刻与操作者（工具层无审计；窗口=12-10 08:35 后至 12-11 08:35 前）。
9. hub-ui `dist/` 相关声明（gitignored 本地构建件，r3 报告已如实标注）。

## 十一、证据索引

- 沙箱：`/tmp/maxreview-20261212-A`（90 发变异+基线+冻结扫描）、`-B`（tool 克隆+E 系实验+变异+真实数据）、`-C`（对拍脚本+对照表）。
- 协调者：`/tmp/.mr-private-20261212/`（verify_a.py、verify_b_e3e6.py、e3b-run1（rc=133）、e6-mine、cch-bef8c93.log、seat-ids.txt、coordinator-clues.md、report-draft.md）；`/tmp/coordinator-20261212-r4/`（prompts/ facts/ seats/）。
- /tmp 易失，定稿以本报告与仓内文件为准。

## 十二、拍板项（pending，等用户）

| # | 项 | 内容 |
|---|---|---|
| D1 | X-1 处置 | ①放行联网探测东财 `101.HG00Y` 当日返回口径（或用户手测）；②序列 12-11 缺行处置（sina 备源回补 or 留缺注记）；③12-11 日报 :30 行与 :263 注记是否 amend 勘正+已推飞书是否重推 |
| D2 | B-I1 勘误 | friction-log 12-11 条补勘误注记（本地侧，可直接落）；PR #3 留评论勘误（对外动作，须放行） |
| D3 | B-I2 | 工具仓 Python 下限抬 3.11（install.sh/.ps1/CI/两份 AI 文档+钉版行注释）——工具仓改动，须放行 |
| D4 | B-I3 | 工具仓补 606ef38 离线锁测试——须放行 |
| D5 | B-I4 | PR #3 日线两处 hasattr 双分派或写明 ≥1.20.46——对外动作，须放行 |
| D6 | C-1 | 盘前 prompt 删计数词（CronUpdate）+ skill 同波 + CHANGELOG「扩两项」标题勘注——CronUpdate 属生产变更，须放行（档位 paused，零生产风险窗口） |
| D7 | C-2 | friction-log 补盘前档 paused 留痕行（本地侧可直接落）；queue/active-context 补「a–e 整组停摆含 verify 闸门」敞口；是否恢复盘前档由用户定 |
| D8 | B-I5 | 年报季前探测维持 + 解析层数量级 sanity check（候选）；PR 表述限定验证范围 |
| D9 | Minor 处置范围 | A 席 11 条 + B 席 7 条 + C 席 9 条（去重后）+ K15——全修 / 核心修 / 登记不改，三档选一 |
| D10 | 协议句 | 「同波跨笔引用」条补「相邻秒笔同样要写落点」+ 族谱计数（C-M5/K1） |
| D11 | 提交与推送 | 报告入库+queue 登记+修复波拆笔——点名才做 |

## 十三、执行与协调者自伤

### 14.1 线索文件与席位任务书同目录（首派席 A 独立性受污，停掉重派）

08:50 首派席 A 时 `coordinator-clues.md` 与 `seat-A.md` 同在 `/tmp/coordinator-20261212-r4/` 根目录；席 A 开工列目录把线索全文读了（主动披露）。处置：TaskStop→残件隔离 `/tmp/.mr-private-20261212/seat-A-primed-partial/`→线索移私有目录→任务书移 `seats/` 并加白名单条款→08:52 干净重派。修根=协调者私有材料与席位可见材料物理分目录 + 任务书写明白名单（friction-log 已记，全局级）。影响=约 2 分钟沉没成本；席 A 重派后全部 findings 凭自身证据立论，协调者回源未发现任何「与线索同源但证据不足」的污染形态。

### 14.2 协调者亲核（席 B-I1 根因实验）

护栏下以席 B 同款脚本复现：E3（30 轮×3 线程并发新建-持用-丢弃）rc=133、stderr 2 处 FATAL；协调者自写单发版（每线程 1 次构造）存活——补充定性为竞态；E6（4 GiB 后单线程×5）存活。判定 B-I1 成立。

### 14.3 席位运行事件

席 B 10:0x 撞账号限额（Start Plan 余额不足，无重置时刻报文）→ 盘面核实（进度稿+克隆干净+证据齐全）→ 同 agentId SendMessage 唤醒续跑，约 22 分钟交稿（friction-log 已记，限额报文家族第 5 形态）。三席 nonet 分类：A=14 行全自检探针；B=78 行全 sina DNS（离线全流程跑触发，0 成功连接）；C=0 行（无 Python 联网面）。

## 十四、终态回填（12-12 用户全表拍板，当日执行完毕；本节随修复波入库）

- **D1**：①探测=东财 `101.HG00Y` 确返 USD/lb（昨结 5.552×100=555.2 与新浪 hf_HG 昨结逐位吻合；东财域仍拒连「Empty reply」，口径是否永变待其恢复核实）；②序列 12-11 以新浪 hf_HG 周五收盘回补（`source=sina-hf-backfill`，open 550.55/close 548.19/high 556.45/low 542.25/volume=0 标记回补无量；bar-count 窗口缺根永久错位故补行不缺行）；③日报 :30 行重算（548.19 / -1.26% / 5d -3.43 / 20d -9.59）+ :247 来源表改 sina + :263 勘误段——series/日快照/日报三目标 amend 两步闭环、`run_archive.py verify` 全部干净、`export_hub_market` 重跑（看板 HG00Y 修复，market-data.json 五列+spark 全出）；已推飞书不重推。
- **D2**：friction-log 12-11 条勘误注记 ✓；PR #3 评论勘误（issuecomment-7643382136）✓；提交信息不可改，勘正面=工具仓 CHANGELOG fork 段+本报告。
- **D3/D4**：工具仓四笔 `b79eef0`（Python 下限 3.11.5：install.sh/.ps1/CI/AGENTS/requirements）/`a56ef36`（日线 hasattr 双分派+新旧路由测试）/`b7ee9af`（补丁加固：模块属性幂等+with 转发+B-M3 权衡注记+B-M4 第三路径+五发锁测试）/`b15e88c`（CHANGELOG fork 本地段，B-M6）——全量 180 绿，四发变异对加固版复跑全红。
- **D5**：`a56ef36` cherry-pick 上 pr-akshare-compat 并推 fork；PR 正文补双分派说明与验证范围限定（D8/C-M10）。
- **D6/B-M7**：两档 CronUpdate 逐字节 verify 双绿（盘前档 6571→6629：删「两项」计数词+③检「从未生成」分支；18:10 档 6473→6632：等待 25 分钟上限+退出码优先+K15 用时勘正）；skill 同波五处（C-1/C-M8×3/K15）；CHANGELOG「扩两项」条标题勘注。
- **D7**：friction-log 补盘前档 paused 留痕条（代查事实全落：末次运行 12-10 08:35:05、pause 时刻与操作者不可考）；queue/active-context 敞口已在登记面；**盘前档维持 paused**（恢复另听指令）。
- **D8**：年报季前联网探测维持（挂 Q-20261212-02 同段跟踪）；PR 正文把港股年报双兼容的验证范围限定到列名层。
- **D9 全修**：A 席 11 条（A-M2/3/4/5/6/7/8/9/10/11/12）+ B 席 7 条（B-M1~M7；B-M3 按协调者勘正=**不**采纳席 B 的「移进 _ak()」修法——那会把并发构造风险请回来，改为 import 期补丁+权衡注记）+ C 席 9 条（C-M2/M3/M4=提交信息勘注面登记不改、C-M6/C-M9 本地侧已落、C-M10 PR 正文、C-M11 INSTALL）+ K15——全落。A-M1≡C-M1 按「登记不改」勘注于 CHANGELOG 登记条。
- **D10**：协议句「相邻秒笔同样要写落点」+族谱计数（认可 1〔62597d9〕+计案 1〔185ba6a→d11ebe0〕）已落 AGENTS/CLAUDE/双模板同源四处。
- **D11**：主仓拆笔六笔+工具仓四笔，逐笔 `check_commit_health.py --full --ruff` 后推送，回看 CI。
- 范围外执行事件：X-1 处置全程走 amend 两步+verify（本报告入库前账本全部干净）；执行中两次 `--done` 锚定日期参数报错系 series 目标须 `--data-target path#date` 补锚，非流程缺陷。
