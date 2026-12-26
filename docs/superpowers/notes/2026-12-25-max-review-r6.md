# 2026-12-25 max 评审 r6：近期变更（HEAD=`81b160c` + 本地侧；含 12-22 r5 修复波与 12-25 launchd 调度试点）

> 两席串行 + 协调者逐条回源。定稿 **0 Critical / 8 Important / 16 Minor**（+范围外生产运行面 X1~X11）；两席均判 **With fixes**（口径：`81b160c` 可照单推送，转正前有六处应修）。报告本体落盘不提交，入库 / 修复波拆笔等用户点名（D11）。

## 一、范围判定

- **已提交五笔**（`bc40eb7..81b160c`，33 文件 +1371/−22）：12-22 四笔=`fd1759d`（11:49:15，FRED 抓取 HTTP 层重试修根，3 文件）/ `5c0a980`（12:01:30，12-16 转债接线波 + r5 修复，14 文件）/ `1528fb2`（12:01:30，盘前第零步扩两处 + f 项，3 文件）/ `6c485df`（12:01:30，r5 报告入库 + 知识卡 + profile，6 文件）——**r5 修复波落树后首次进独立席位**；12-25 `81b160c`（18:42:05，launchd 调度试点四档，`tools/cron/` 十件 + CHANGELOG，**未推送**：`origin/main`=`6c485df`，主检出 SSH 直连核；`6c485df` push CI success）。
- **未提交工作树**（快照 19:07 / 19:10）：仅 inbox 未跟踪 5 件（FRN 底稿 4 + 债务 PDF 1）。
- **评审窗内并行改动（不在本场范围）**：19:27 起主检出出现另一会话的未提交修改——`CHANGELOG.md`、`tests/test_update_cross_asset_history.py`、`tools/daily-watch/scripts/update_cross_asset_history.py`（+545/−84，腾讯 ifzq fqkline 解析，挂 `Q-20261225-02`）。两份沙箱快照早于它，评审对象不受影响；协调者零触碰。
- **本地侧**（叠加面 19:07 时点，自 r5 快照 12-21 20:48 起）：data 13,833 / hypothesis 4 / evidence 6 / output 16 / wiki 5 / workspace 5 / config 1 个文件变动。
- **生产运行面**：automation 库 12 档（`c2895bd5` 盘前 / `1e7fca91` 收盘 / `2b56f6a0` 流动性三档 12-24 18:31 paused；`59bdf7a0` qlib 仍 active）+ launchd 四档（`ai.workspace-hub.{us-liquidity-slot,qlib-download,premarket-report,eod-batch}`）。

## 二、方法

两席串行 A→B（沙箱 `/tmp/maxreview-20261225-{A,B}`，HEAD=`81b160c` + 本地侧叠加，33 必检文件在位，密钥零叠加、`credential_hits_in_overlay=20`=存量基线；review-infra selfcheck 五项 PASS）+ 协调者逐条回源与独立线索 K1~K21 交叉（私有目录 `/tmp/.mr-private-20261225/`）+ 两枚独立探针（锁按龄判定、SIGTERM 下 trap 删锁）+ 协调者复跑护栏全量基线。席 A=基线 + 变异 12 发 + 替身 harness 实验 E1~E9 + 生产现场只读核对；席 B=五笔提交信息↔树改动级对照 + CHANGELOG / queue / friction 登记面 + r5 §十三兑现核对 + 知识卡数字回源 + 四源同源 + 生产运行面时间线。协调者事实件：automation 库只读副本导出（12 档 + 近 60 行 runs）、四份生产 prompt 导出件（盘前 / 收盘两份经 `automation_prompt.py verify` 与仓内逐字节一致，7151 / 6632 字符）。

## 三、结论

**定稿 0 Critical / 8 Important / 16 Minor。席 A 判 With fixes、席 B 判 With fixes。**

- **`81b160c` 树面可照单推送**：十件新文件、四份 plist 排程与 app 档 cron 逐档等价、两份 prompt 与库内逐字节一致；提交信息 13 条当日运行陈述（字数 / 时间戳 / 账本行 / 飞书片数 / 日志 rc）逐条属实，无超前树声明。护栏全量 **1767 passed / 12 skipped / 0 failed**（席 A、协调者各跑一次一致）、ruff 全净、五笔 `check_commit_health --full` 逐笔全绿。
- **转正前六处应修**：互斥锁两形态失效（I-1）、无头档模型未钉（I-2）、r5 A-M11 空锁（I-3）、启停留痕三缺口 + 口径滞后（I-4）、launchd 档失败零检出且当晚已有实案（I-5）、qlib 同刻双派发「无害」不成立（I-6）；另两条登记面：CHANGELOG 条目缺落点（I-7）、调度拓扑文档脱节（I-8）。
- **r5 修复闭环**：13 项核对 11 项到位、I-2 按拍板挂 `Q-20261222-03`、**A-M11 未到位**（本场新证）；§十三两句对此后生产的判断未兑现（X5 / X6）。
- **生产面**：12-25 是 launchd 单派发的首个交易日——盘前日报 08:35 一秒即死、12:58 才补出（X1）；18:25 档 `rc_total=1` 零告警零登记（I-5）；qlib PATH 修复尚无一次生产实跑（X3）。

## 四、席 A：代码与测试（0C/5I/7M，With fixes）

基线：护栏全量 1767 passed / 12 skipped（r5 §十三声明 1761 / 11，差量 +6 / +1 = 本波新增测试）；ruff 全净；`check_commit_health --base bc40eb7 --full` 五笔逐笔绿（`fd1759d`=1742、`5c0a980`=1762、`1528fb2` / `6c485df` / `81b160c`=1766 passed）；`freeze_date_sweep` 本波五测试文件 +30 天档未发现炸弹。变异 12 发 **11 杀 / 1 零锁**（M9=A-M11 断言结构性失效；M9b 修正形态立红）。替身 harness E1~E9（退出码透传 / label 缺省 / prompt 缺失 exit 8 / 同 label 并发 exit 9 / 陈锁自破 / 半解压 release exit 8 / SIGTERM 形态 / 18:25 包装器三形态 rc / qlib 包装器 PATH 前置）全部只在沙箱替身上跑，生产三态前后一致。

| 席 A 发现 | 协调者回源 |
|---|---|
| A3-1 互斥锁作用域=wrapper 进程，信号形态下失效 | **属实，协调者独立探针复现**（→ I-1a） |
| A3-2 qlib 同刻双派发「无害」与仓外脚本自注 TOCTOU 矛盾 | **原文核对属实**（`auto_download_qlib_bin.sh:78-79`；→ I-6） |
| A3-3 A-M11 影子防护锁是空锁 | **原文核对属实**（HEAD 上断言在 `tests/test_update_cross_asset_history.py:552`，席 A 所标行号略偏；→ I-3） |
| A3-4 launchd shell 档失败无自动检出 | **属实**（三处登记原句核对；→ I-5） |
| A3-5 启停留痕三缺口 | **属实，与席 B I-1、协调者线索三方独立撞线**（→ I-4） |

席 A 勘正一处：「12-24 07:04:58 疑似唤醒补跑」不成立——系安装后冒烟（`Q-20261224-01`「冒烟 12-24 07:04 端到端过」、friction 12-24 建档条）。

**r5 修复闭环核对表**（席 A 出、协调者回源）：

| r5 项 | 状态 | 证据 |
|---|---|---|
| C-1 时钟炸弹 | 到位 | 生产单一时间源 `update_cn_liquidity.py:359` + 测试 `@patch(date)` 双保险；M1 复合变异复红、M1b（r5 V2 形态）测试兜住 |
| I-1 cb 源标签 | 到位 | `:440` `used.add("jisilu-webapi")` |
| I-2 `empty` 静默吞 | 部分（按拍板范围闭环） | 分诊 + 序列建成 done；机制面原样（`:353` → `:427` `skip`），如实挂 `Q-20261222-03` |
| A-M4 cookie / config 锚 | 到位 | `:366/:374` |
| A-M5 cookie 两分支文案 | 到位 | `:372-382` + 测试 `:311-329` |
| A-M6 BOM 静默 | 到位 | `:229` `utf-8-sig`；M11 杀 |
| A-M7 `_jsl_post` 三发锁 | 到位 | 测试 `:262-290`；M6 / M7 双杀 |
| A-M8 CHANGELOG「102 绿」时效 | 到位 | 当日口径注记在 |
| A-M9 band 空集文案 | 到位 | `:320-325`（空集分支无专测，可接受） |
| A-M10 skill cb 不可回补注记 | 到位 | 停机 / 隔日补做节两处 |
| **A-M11 000832 禁入 `_CORE_INDICES` 断言** | **未到位** | 断言结构性永不红（I-3） |
| A-M12 双表同值间接锁 | 知悉处理 | M8 两发实测可杀 |
| D7 停机中间日扫描 | 到位 | prompt a 项 + skill 停机节 |
| D8 档位健康 f 项 | 到位（附 Minor-3 改进项） | 脚本 + 4 测试（M10 杀）+ prompt f 项 + 双登记 |

**亮点**：三处 launchd 最小环境实案当天修根落码 + friction 留痕（「探针必须与生产派发者同构环境验证」写进可复用段）；`us_liquidity_slot.sh` 三命令互不阻塞 + 退出码口径与 app prompt 逐条对齐（E8 三形态实测），三脚本并发安全有真实机制承底（`run_archive.py:228` flock 锁内分配 + `save_custom_data.py:117` per-series 锁内读改写）；watch 补做查重判别键（started 日 > trade_date）精准避开实时双档误报，真实账本复算与 r5 判例逐位一致；FRED 重试测试把退避值一并断言（M5 杀）；`check_commit_health` 缺省档并入四个契约测试文件后本波五笔逐笔 `--full` 全绿。

## 五、席 B：登记面 / 知识卡 / 提交信息↔树 / 生产运行面（0C/4I/10M，With fixes）

**B1 提交信息↔树改动级对照**：`81b160c` 逐件十文件 + 全部可核事实性声明逐条属实（7151 / 6632 字符与导出件逐字节一致；四份 plist label 与排程；08:35 一秒即死、12:34 探针与 kickstart、报告 12:58:53、账本 open / close / amend 12:59:14 / 22、飞书两片 13:00:04 / 05、12-24 21 / 23 双 rc=1、`day.txt` 尾行 12-18、三档 18:31:19 / 26 / 32）；提交时刻 18:42:05 eod 首跑在途，信息只声明事件未声明结局——无超前声明。唯一实质遗漏=未提 12-25 18:25 档失败（提交前 16 分钟已发生）。`fd1759d` 全部相符；`5c0a980` 主体相符、测试计数一处不符（Minor-7）；`1528fb2` / `6c485df` 树面相符、CHANGELOG 条目缺落点（I-7）。

**生产运行面时间线**（12-22~12-25）：

| 日期 | 档 | 派发者 | 结果 |
|---|---|---|---|
| 12-22 | 08:35 盘前 / 23:00 qlib | app | 成功 |
| 12-22 | 18:10 / 18:25 / 21:00 | app | **skipped**（`computer_asleep_or_app_not_running`）→ `2026-12-22.md` 至今缺（X7） |
| 12-23 | 08:35 / 21:00 / 23:00 | app | turn 成功（qlib `day.txt` 未延，X3） |
| 12-23 | 18:10 + 18:25 | app→手工 | 双 skipped（18:50 补记）→ 用户点名 18:56~19:16 手工补跑全链，报告 19:15 |
| 12-24 | 07:04 冒烟 / 08:35 / 18:10 | launchd 冒烟 / app / app | 成功（最后一次 app 盘前与收盘） |
| 12-24 | 18:25 | app + launchd **双跑** | 双成功；账本 `1825` 与 `-r2` 两套行（X10） |
| 12-24 | 18:31 | 用户 | 三档同分钟暂停（X8 悬空窗起点；留痕缺=I-4） |
| 12-24 | 21:00 / 23:00 qlib | app skipped + launchd | **launchd 双 rc=1**（aria2c PATH）→ 当晚零下载（X3） |
| 12-25 | 08:35 盘前 | launchd | **首 run 1 秒 rc=1** → 12:34 手工 kickstart → 12:58 落盘（X1） |
| 12-25 | 18:10 收盘 | launchd | 无头首跑 18:10:03→18:48:13 **rc=0**；报告 18:43；飞书 3/3 |
| 12-25 | 18:25 流动性 | launchd | **rc_total=1** 三路 SSL 全败 + TIP 降级，零登记（I-5） |
| 12-25 | 21:00 / 23:00 qlib | app + launchd | 评审收尾（19:54）尚未触发；PATH 修复首跑 |

**席 B 发现**：I-1 两档暂停缺留痕（=I-4）；I-2 CHANGELOG 条目缺落点（=I-7）；I-3 12-25 18:25 失败零登记 + 检出网双盲（=I-5）；I-4 调度拓扑文档脱节（=I-8）。**r5 §十三兑现核对**：D1~D10 树面与数据面逐条核到（000832 序列 535 行、四源同句、skill 注记、profile 标注等）；未兑现两句=D3「今晚 18:10 档起增量自愈链恢复」、D4「首落盘待观察」（勘注在 `Q-20261225-02` 与 friction 12-25 条，§十三本体未回写——已推送历史不回写、后续提交修，处理合规，列备查）。

**亮点**：`81b160c` 是本仓「声明↔树对照到改动级」迄今最好的单笔样本；12-25 迟发盘前报告抢在事件前点名「18:10 无任何调度器会触发」（直接触发当日 eod-batch 补档）；12-25 eod 无人值守会话边界纪律（零 git 提交、不改代码 / 配置、建 `Q-20261225-01/02`、对自己初版量化口径留勘正注）；amend 两步规范执行（`RUN-20261225-1258-watch` intent 12:59:14 → done 12:59:22）。

## 六、定稿清单（两席 + 协调者合并去重）

### Critical

无。

### Important（8 条）

**I-1 互斥锁两处失效形态**（席 A A3-1 + 协调者）——`tools/cron/run_zcode_prompt.sh:41-55`、`:47`、`:60`
- (a)【席 A 发现，协调者探针复现】wrapper 收 SIGTERM → bash 3.2 仍执行 EXIT trap，锁 1 秒内被删，前台 node 子进程改挂 pid 1 继续跑完；期间同 label 任意新触发即刻拿锁并发重入（席 A E7c2 实测并发=2）。前提形态有生产前科：12-25 13:00 `install_launchd.sh` 循环 bootout 杀在跑盘前作业。
- (b)【协调者发现】陈锁判定只看锁目录年龄（`find "$LOCK_DIR" -mtime +10m`），不读 `pid` 文件判存活——**正常运行超过约 10 分钟，锁即被判陈**；探针：锁目录 mtime 回拨 11 分钟即命中。今晚 eod 实跑 38 分钟、盘前 12:34~12:59 约 25 分钟，两 LLM 档的正常时长都越过这条线。
- 为什么重要：并发双 LLM 会话=同 label 重复报告 / 账本双开 / 飞书双推（friction :1506 自己写明「LLM 档双跑会产生重复报告+重复飞书推送」）；实时双档（started 日==trade_date）不触发 12-22 新加的补做查重告警（判别键=补做对补做）。旁证：仓外 qlib 脚本 `auto_download_qlib_bin.sh:76-77` 自己的注释写「下载可持续 100+ 分钟，按锁龄强拆会让第二个实例并发写同一文件。锁龄不参与判定」。
- 修法：node 改后台 `& CHILD=$!; wait`，`trap 'kill "$CHILD"; rm -rf "$LOCK_DIR"' TERM INT EXIT`；陈锁判定改「pid 存活 + 命令行核对」、锁龄不参与；修后重跑 E5 / E7 系列。

**I-2 无头档模型未钉**（协调者；闭合席 A 待验证 #1）——`run_zcode_prompt.sh:60`、对照 `:7`
- 事实：被替代的四档 app 档在库里 `model_selection` 均为 `account:bigmodel-individual-coding-plan / GLM-5.3-Flash / reasoningLevel=max`；无头实跑请求 `model: 'GLM-5.4'`（`headless-premarket-0835-2026-12.log:38`，12:34 run 的 API 错误转储）。
- 为什么重要：未登记的档位变更（AGENTS.md「cron 行为变更双登记」「cron 档位纪律」两条都点名档位语义与模型 / reasoning 档位）；两 LLM 档每日实跑 25~40 分钟，模型档位直接关系配额与成本；提交信息、CHANGELOG、queue 三处均未提模型面。脚本注释只声明了「权限模式缺省 yolo，与 app automation 一致」。
- 修法：运行器显式钉 `GLM-5.3-Flash` + reasoning max 与 app 档对位；或拍板沿用 GLM-5.4 并按双登记留痕（label id + 实测依据）。reasoning 档位待验证（日志不可见）。

**I-3 r5 A-M11「第三层影子防护锁」是空锁**（席 A A3-3）——`tests/test_update_cross_asset_history.py:552`（HEAD）、`update_market_series.py:209-219`
- 问题：`self.assertNotIn("000832", ums._CORE_INDICES)`，而 `_CORE_INDICES` 是 dict 列表——字符串与 dict 永不相等，断言恒绿。席 A 变异 M9（加 `{"code":"000832"}`）零杀；M9b（断言改取 code 列表）立红。
- 为什么重要：`5c0a980` 提交信息与 CHANGELOG 都把它声明为「r5 A-M11 补锁」「未来误把 000832 加进核心指数清单直接红」——声明与锁力不符，r5 A-M11 实际未闭环；000832 的影子序列防护（TDX 同码是另一只指数）只剩间接防线。
- 修法：一行改 `[d.get("code") for d in ums._CORE_INDICES]`；CHANGELOG 与 r5 §十三 D9 行勘注。

**I-4 cron 档启停留痕三缺口 + 口径滞后**（席 A A3-5 = 席 B I-1 = 协调者，三方独立撞线）
- 事实：库内 `1e7fca91` / `2b56f6a0` 于 12-24 18:31:26 / 18:31:32 paused；launchd `eod-batch` 档 12-25 午后建档。friction-log 对这三事件零专行（`/usr/bin/grep`：`2b56f6a0` 在 12-24 之后仅 :1501 一处「试点期保留启用」；`eod-batch` 仅 :1518 事故条内一句；阳性对照 `c2895bd5` 8 处）。
- 附带：friction :1502 / :1508 两处写「停留痕随暂停补记」，未兑现；已提交的 `us_liquidity_slot.sh:4-5` 与 `ai.workspace-hub.us-liquidity-slot.plist` Comment 仍写「与 app automation-2b56f6a0 并行双跑无害」（实已单派发），CHANGELOG / queue 同句；`81b160c` 提交信息「friction-log 12-24/25 三条停留痕」计数成立但第三条是事故条。
- 为什么重要：AGENTS.md「cron 档启停留痕」硬规则=「工具层无启停审计，靠登记兜底」，登记是唯一机制本体。`1e7fca91` 的暂停还造成 12-24 18:31~12-25 13:00 的 18:10 档零派发者悬空窗（X8）。
- 修法：friction-log 补三行（含库时间戳）；三处「并行双跑」句勘正；`Q-20261224-01` 回写。

**I-5 launchd 档失败零检出，当晚已有实案且零登记**（席 A A3-4 = 席 B I-3 = 协调者，三方独立撞线）
- 事实：12-25 18:25 档 `update_us_liquidity` exit=1、`update_damodaran_erp` exit=1、TIP 降级 → `rc_total=1`（`launchctl` last exit code=1）；失败签名=三路 `SSL: UNEXPECTED_EOF_WHILE_READING`（markets.newyorkfed.org / fred.stlouisfed.org / pages.stern.nyu.edu）+ TIP `'NoneType' object is not subscriptable`。序列尾行实测：HY OAS 12-22（381 行）、RRP 12-23（364 行）、TIP 12-16（306 行）。提交 `81b160c`（18:42:05）在其后 16 分钟，提交信息 / CHANGELOG / friction / queue / eod 简报「需要你处理」清单均未提及。
- 检出网：f 项 `automation_runs_health.py` 只读 app 库（`:33`）；a 项只查 batch open 行存在性，而失败轮的行由脚本自记（12-25 三组行齐）→ 该形态无任何自动检出路径。登记原句「wrapper 本地日志兜底」（CHANGELOG :7 / queue :442 / friction :1503）把兜底说满了——日志不是检出。
- 为什么重要：这正是 r5 X4 / D8 要堵的形态，迁移把四档挪出了刚建成的检出网；HY OAS 正处三灯 1c 否决线观察窗（`fd1759d` 的修根动机）。skill 自己在 12-10 就写过反面理由（`daily-watch.md:153`「不装它自带的固定 18:30 launchd——……失败无告警面」，`76fed2c`）。
- 修法：三选一落地——wrapper rc≠0 落 `data/.state/launchd-failures.jsonl` 供盘前 a / f 项扫；f 项扩读 `launchctl print` last exit；qlib 档加 `day.txt` 尾行陈旧检查。同时补登记本次失败（数据缺口）。

**I-6 qlib 同刻双派发「无害」不成立 + PATH 修复生产零验证**（席 A A3-2 + 协调者）
- 事实：`59bdf7a0` 仍 `enabled=1 / active`，与 launchd 档每日 21:00 / 23:00 同分钟双发；`qlib_download.sh:3-4` 声明「下载脚本内置实例锁（另一实例运行中=退出 benign）」，而该脚本自注「kill -0 检查与下方写锁之间存在 TOCTOU 窗口……当前调度为单发串行……无实害」（仓外 `auto_download_qlib_bin.sh:78-79`）——迁移恰好打破其既有前提。实际碰撞概率低（毫秒级窗口，未观测到碰撞），后果有 23:00 重试兜底。
- 事实：PATH 修复（`qlib_download.sh:14`）之后无一次生产实跑——12-24 21:00 / 23:00 两跑均 rc=1 在修复之前；`day.txt` 尾行 12-18；今晚 21:00 为首跑（评审收尾时尚未发生）。CHANGELOG「今晚修复后自动补齐」= 待验证。
- 修法：转正动作里暂停 app `59bdf7a0`（试点计划既定、零代码改动）或两档错峰；登记 TOCTOU 已知限制；首跑结果回填。

**I-7 CHANGELOG 条目引用同波另一笔改动未写落点**（席 B I-2）
- 位置：`1528fb2`「盘前档第零步扩两处」条——「skill「盘前档第零步自检」同步副本补第 5/6 项」，skill 第 5/6 项实随 `5c0a980` 落树（`5c0a980` 对 skill diff 含 `+5.` / `+6.` 两行；`1528fb2` 对 skill diff=0）；`6c485df`「r5 修复波」条——①②⑤⑥⑦ 实随 `5c0a980`、D7 / D8 随 `1528fb2`。两条新增行落点词数均为 0（阳性对照：AGENTS.md 规则段可命中）。
- 层级差：**提交信息层落点齐全**（`5c0a980`「其中第 5/6 项系 D7/D8=次笔主题，先随本笔入库、次笔 CHANGELOG 条写明落点」、`1528fb2`「已随前笔入库（落点声明）」、`6c485df`「①②⑥⑦随首笔…D7/D8 随次笔」），席 A 据此判合规；**条目层为零**——且 `5c0a980` 自己预告的「次笔 CHANGELOG 条写明落点」未兑现。AGENTS.md 该规则主语是「条目」，按字面计。
- 为什么重要：同秒三笔无 CI / 健康检查信号、推送漏一笔不报红，条目是唯一持久对照面；本仓为此两次拍板补规（族谱认可 1 + 计案 1），12-22 波再发=计案第 2 / 3 例。
- 修法：两笔已在 `origin/main`，不回写历史；下一笔 CHANGELOG 补两条落点勘注，族谱段追加本案。

**I-8 调度拓扑文档脱节**（席 B I-4）
- 事实：`system/skills/daily-watch.md:153` 仍写「每日 18:10 ZCode 定时批量（automation-1e7fca91…）」等 app 档为派发者；该 skill 全文唯一的 launchd 字样是 12-10 的「不装它自带的固定 18:30 launchd」。AGENTS / CLAUDE / templates×2 / DATA-SOURCES / README launchd 零命中（阳性对照 `INSTALL-FOR-AI.md` 命中）。
- 为什么重要：skill 是无人值守档的执行依据（收盘 prompt 明令先读 skill 核心流程段）；拓扑漂移会让补跑 / 排查路径指错。
- 修法：skill 加「调度拓扑（2026-12-25 起）」段（四档 label、app 三档 paused、qlib 仍并行、f 项对 launchd 失明的兜底）；入口文档同步一行。

### Minor（16 条）

| # | 内容 | 来源 / 位置 |
|---|---|---|
| M-1 | 包装器丢弃原 prompt 的判读 / 转发语义，登记未逐项声明（18:25 prompt 含「friction」×2、「防抖」×3、「达摩达兰」×4；qlib prompt 含「红色警告」「周末补全」——包装器均未承接） | 席 A A3-6 |
| M-2 | 运行器不校验 `server-cli.js`；provider 兜底缺失时静默不导出（复刻 12-25「1 秒即死」且无点名） | 席 A A3-7，`run_zcode_prompt.sh:22-23,:31-35` |
| M-3 | `automation_runs_health.py` 单读无「两读一致」闸、只捕 `FileNotFoundError`（撕裂读会非零退出，与「恒 exit 0」不符） | 席 A A3-8，`:127` |
| M-4 | `us_liquidity_slot.sh:16` cd 失败 exit 9 零留痕 | 席 A A3-9 |
| M-5 | `install_launchd.sh` check-then-act 窗口；部分失败无汇总；被跳过档不刷新 | 席 A A3-10，`:26-36` |
| M-6 | 双落点日志未注记；关机 / 注销不补跑边界未写 | 席 A A3-11 |
| M-7 | `5c0a980` 提交信息「test_cn_liquidity +11 发」，树实况 +12（12→24；r5 新锁 5 发） | 席 B，协调者核对 |
| M-8 | CHANGELOG / queue 写 CronUpdate「6629→7121」，终值 7151（r5 §十三、`1528fb2` 提交信息、库内实测三处一致） | 席 B，协调者核对 |
| M-9 | `run_zcode_prompt.sh:9` 注释「（flock）」与 `:39`「macOS 无 flock」矛盾 | 席 B + 协调者 |
| M-10 | `81b160c` CHANGELOG 条开头「范围=…两纯 shell 档」未随正文扩至四档 | 席 B + 协调者 |
| M-11 | 三脚本 + 四 plist 硬编码绝对路径与用户名（`REPO` 写 `Github/Invest`，实际目录小写；APFS 不敏感故可用，app 档 `workspace_key` 同写法） | 席 B + 协调者 |
| M-12 | friction 12-22 FRED 条、12-23 qlib 条缺独立「摩擦」段 | 席 B |
| M-13 | queue `Q-20261224-01` 停在「验证窗走完转 done 或回退」「同笔待提交」，文件清单停在两档时代 | 席 A A3-12 = 席 B |
| M-14 | r5 B-M12「18:10 prompt 补 cb 描述句」载体漂移：app 档已 paused、prompt 已提取为仓内文件（实测 0 处 cb / 集思录 / 转债） | 席 B |
| M-15 | EXP-20261216-01 待验证问题 2「等 CB_JSL_COOKIE 配置后起写」表述过时 | 席 B |
| M-16 | `81b160c` 提交信息「飞书 2/2」省略「人工补推」——CHANGELOG 同笔条目与 friction :1519 写明推送原步骤被杀、人工补推；提交信息单独读会误解为链路自推 | 协调者 |

（席 B「三条停留痕计数偏宽」并入 I-4。）

## 七、K 系列线索去向（协调者 21 条）

| 线索 | 去向 |
|---|---|
| K1 陈锁按龄不按存活 | =I-1(b)，协调者独立发现 + 探针（席 A 未单列） |
| K2 无头档模型未钉 | =I-2，协调者生产证据闭合席 A 待验证 #1 |
| K3 18:25 已单派发 / 注释滞后 / 留痕 | =I-4 + I-5（与两席独立撞线） |
| K4 qlib PATH 修复零验证 | =I-6 / X3 |
| K5 提交信息「飞书 2/2」 | 回源后降 Minor（=M-16）：CHANGELOG 与 friction 写明人工补推 |
| K6 提交在 eod 首跑进行中 | 席 B 同判「只声明事件未声明结局，无超前声明」；无头 yolo 会话与交互会话共用工作树 → 注记 |
| K7 TIP 三连败新签名 | =X4 |
| K8 r5 §十三 D3 未兑现 | =X5 |
| K9 cookie 仍无效 | =X6 |
| K10 唤醒补跑语义 | =M-6 |
| K11 `us_liquidity_slot.sh` 无 PATH 补丁 | 销案：席 A 核三脚本并发安全有机制承底，当晚失败签名是 SSL 非 PATH |
| K12 硬编码路径 / 大小写 | =M-11（大小写部分销案：APFS 不敏感，app 档 `workspace_key` 同写法） |
| K14 同秒三笔对照 | =I-7 / M-7 |
| K15 注释 flock 矛盾 | =M-9 |
| K16 `install_launchd.sh` 竞态 | =M-5 |
| K17 eod-batch 含周末 | 销案：与 app `10 18 * * *` 同构 |
| K18 release 解析 | =M-2 / 席 A E6 |
| K20 双落点日志 | =M-6 |
| K21 launchd 失败无告警 | =I-5 |
| 附：`2b56f6a0` 的 `host_id=remote:server:…`（其余 local） | 销案：库 `hosts` 表该宿主是本会话同款身份，`workspace_alias` 把本仓路径映射其下，非功能异常 |

## 八、范围外撞见：生产运行面 X 系列

- **X1（12-25 盘前日报迟到）**：08:35 launchd 首 run 1 秒 rc=1（找不到 Built-in Provider Config）；12:34 手工 kickstart → 12:58 落盘（迟到约 4 小时 23 分，已过开盘）；推送步骤 13:00 被 `install_launchd.sh` 循环 bootout 杀掉，人工补推 2/2。friction :1507 写的回退预案（bootout + 恢复 app 档）未执行，改前向修复。
- **X2** = I-5。
- **X3（qlib）**：12-24 21:00 / 23:00 launchd 双 rc=1（aria2c PATH）、app 21:00 skipped、23:00 无运行行 → 当晚零下载；`day.txt` 尾行 12-18；PATH 修复后首跑=今晚 21:00。另：12-22 23:00、12-23 21:00 / 23:00 app 档 outcome=succeeded 而 `day.txt` 未延（turn 成功≠下载成功，friction 12-23 条=rc=2 发布探测失败）。
- **X4（TIP 金丝雀）**：12-24 07:04 / 18:25 限流、12-25 18:25 `'NoneType' object is not subscriptable`（新签名，降级路径内部对空响应下标的未防御）；序列停 12-16（306 行）；r5 X2 未解；「连续 7 天失败才 friction-log」门槛未达。
- **X5（cross-asset 晚间轮结构性限流）**：`Q-20261225-02` pending；000832 停 12-22（535 行）、HG00Y 停 12-16；r5 §十三 D3「今晚 18:10 档起增量自愈链恢复」未兑现。并行会话已在改代码（X9）。
- **X6（集思录 cookie）**：12-22 重配后 12-23 / 24 / 25 三轮仍游客口径（n=29~30）；`data/custom/` 无 cb-* 文件；r5 §十三 D4「首落盘待观察」结果=未发生。
- **X7**：12-22 收盘日报 `2026-12-22.md` 仍缺（「待点名补做」）。
- **X8（18:10 档悬空窗）**：`1e7fca91` 12-24 18:31 暂停 → launchd `eod-batch` 12-25 13:00 才建档，期间 18:10 档零派发者（跨一个交易日）；由 12-25 迟发盘前报告点名「18:10 无任何调度器会触发」才补档。
- **X9（评审窗内并行未提交波）**：19:27 起，`Q-20261225-02` 在途，不在本场范围。
- **X10**：12-24 18:25 双跑在账本留下 `…-r2` 一组重复行（两套 batch 行、TIP 失败记两遍）——app 档已暂停，形态不再复发；「数据缺口」计数被重复计入。
- **X11**：`00883.HK` / `01378.HK` 在 watch 轮全源 returned no data（账本自 12-03 起每个 watch run 都有；阳性对照 `300476.SZ` 34 个 run 正常）——长期存在，待核是否已知（watchlist :46 提到 hk_daily 限频先例）。

## 九、登记面与账本

- `run_archive.py verify`（沙箱快照 19:10）：全部干净。`check_queue_tables`：OK（2 表 / 38 行 / 记录行 339）。`automation_runs_health.py`（席 B 实跑）：failed=0 卡死=0 asleep=1。
- 协调者复跑（沙箱 B，护栏下）：pytest **1767 passed / 12 skipped / 70 subtests passed**（88.42s）、ruff All checks passed、nonet 零拦截记录。
- feishu 账本与逐日报告 / 账本行全部对上（席 B）；push 态=`81b160c` ahead 1。

## 十、不可证 / 待验证清单

1. 无头档 reasoning 档位（日志只见 `model`）。
2. launchd 对 `StartCalendarInterval` 错过后唤醒补跑的确切合并语义（未 bootstrap 实验；按 man 页与 queue 行描述）。
3. qlib TOCTOU 实际碰撞概率（理论窗口每日两次，未观测到）。
4. 12-25 18:25 三路 SSL EOF 根因（本机代理 / TUN 链路；同日 12:34 API「other side closed」疑似同源〔推测〕，零联网不可证）。
5. 12-25 08:35 失败到 12:30 之间由谁发现（工具层无审计）。
6. 「12-24 午后暂停 c2895bd5」与「18:31 三档批量暂停」是否同一事件（库内只有一个 18:31:19 戳）。
7. 今晚 21:00 / 23:00 qlib 首跑结果。
8. release 半解压中间态 node / cli 落盘顺序。
9. r5 §十三的「1761 绿 / 变异三发」为会话声明（本场以 1767 绿 + M1 / M1b 复现间接印证）。

## 十一、证据索引

- 沙箱：`/tmp/maxreview-20261225-A`（`report.md`、`harness/`、`scripts/`、`out/`、`backup/`）、`-B`（`report.md`、`scripts/`、`out/`）；两席报告快照 `/tmp/.mr-private-20261225/seat-{A,B}-report-snapshot.md`。
- 协调者：`/tmp/.mr-private-20261225/`（`coordinator-clues.md`、`huiyuan.md`、`huiyuan_B.txt`、`facts_prod.txt`、`facts_db.txt`、`ledger_1224_1225.txt`、`verify_prompts.txt`、`trap_probe.sh`、`prompt_sem.txt`）；`/tmp/coordinator-20261225-r6/`（任务书 A / B、`expect-list.txt`、`facts/F-db-*.txt`、`db-export/` 四份生产 prompt）。
- /tmp 易失，定稿以本报告与仓内文件为准。

## 十二、拍板项（pending，等用户）

| # | 项 | 内容 |
|---|---|---|
| D1 | I-1 锁修根 | 子进程纳入 trap（先 kill 子进程再删锁）+ 陈锁判定改 pid 存活、锁龄不参与；修后重跑 E5 / E7 系列 |
| D2 | I-2 模型档位 | 运行器钉 `GLM-5.3-Flash` + reasoning max 与 app 档对位，或拍板沿用 GLM-5.4 并按双登记 + 档位纪律留痕；核 reasoning 档位 |
| D3 | I-3 空锁修根 | 断言改取 code 列表（席 A M9b 已验证可杀）；CHANGELOG「补锁」措辞与 r5 §十三 D9 行勘注 |
| D4 | I-4 留痕与口径 | friction-log 补三行（`1e7fca91` / `2b56f6a0` 暂停、`eod-batch` 建档）；三处「并行双跑」句勘正；`Q-20261224-01` 回写 |
| D5 | I-5 失败检出 | 三候选择一（wrapper 落 `data/.state/launchd-failures.jsonl` / f 项扩读 `launchctl print` / qlib `day.txt` 陈旧检查）；补登记 12-25 18:25 失败与数据缺口 |
| D6 | I-6 qlib 档 | 暂停 app `59bdf7a0`（试点计划既定）或错峰；登记 TOCTOU 已知限制；今晚首跑结果回填 |
| D7 | I-7 条目落点 | 下一笔 CHANGELOG 补 `1528fb2` / `6c485df` 两条目落点勘注；AGENTS.md 族谱段追加本案（计案第 2 / 3 例）；是否把「落点须在条目层」写成 `check_commit_health` 可检形态=另议 |
| D8 | I-8 拓扑文档 | skill `daily-watch.md` 加「调度拓扑（2026-12-25 起）」段；AGENTS 族 / 入口文档同步一行 |
| D9 | Minor 16 条 | 全修 / 核心修 / 登记不改三档选一 |
| D10 | r5 §十三勘注 | D3「自愈链恢复」、D4「首落盘待观察」两句未兑现——已推送历史不回写，后续提交补勘注行 |
| D11 | 报告入库 + 修复波拆笔 + queue 登记 | 点名才做；建议在途 `Q-20261225-02` 波先提交，评审修复波另波在其后，避免同工作树并行污染 |
| D12 | X 系列处置 | 12-22 收盘日报补否；TIP NoneType 分诊；「新建 / 暂停档时的替补在场检查」是否入清单（X8）；X11 是否已知 |

## 十三、执行与协调者自伤

- 席位运行：A 席 19:17 派发、19:33 交稿（9.8M tokens / 108 工具调用 / 16.4 分钟）；B 席约 19:35 派发、19:49 交稿（9.4M tokens / 74 次调用 / 15.5 分钟）。两席 nonet 零拦截记录、沙箱收工干净、生产三态（日志目录 / 锁目录 / `launchctl list`）前后一致、密钥零叠加。
- 协调者自伤三处（均为协调者临时脚本，未涉仓内工具）：①`verify_prompts.sh` 尾段 heredoc 直喂 python，违反仓规「脚本落文件再跑」，且 f-string 反斜杠语法错 → 改 `prompt_hash.py` 落文件重跑；②回源 A3-4 时首条 grep 用 `.{30}失明.{50}`，对 friction :1503（句尾不足 50 字符）返回空——零命中假阴性，改 `.{0,40}` 即命中（「零命中须自证」再添一例：模式对上下文长度有要求时也会假阴性）；③一处临时文件路径日期敲错，已归位。
- 搭台无瑕疵：selfcheck PASS、两沙箱 33/33 必检 ok。评审窗内主检出被并行会话改动（X9），协调者对主检出全程只读。

## 十四、拍板回执（2026-12-25 20:0x 用户点名，随 r6 修复波执行入库）

- **D9=全修**（I 全部 + M 全部）；**D5=wrapper 落状态文件**（`data/.state/launchd-failures.jsonl` + `automation_runs_health.py` 扩段）；**D6=暂停 app qlib 档 `59bdf7a0`**（Automations 页用户执行——CLI 0.18.4 无 automation 管理子命令，会话工具面无 CronUpdate，程序通道不存在）；**D11=报告入库+修复波拆笔**（在途 Q-20261225-02 波已先行提交=`9836d7b`，修复波三笔：docs 笔/tests 笔/cron 笔）。
- **D2 执行形态（机制核实后落登记路线）**：无头 CLI 无 `--model` flag、无 `ZCODE_MODEL` env（`--help` 全量 + `server-cli.js` env 面核查）、`~/.zcode/cli/config.json` 无模型字段——「钉档 GLM-5.3-Flash+max」机制不存在，按 D2 后半选项执行：**沿用宿主缺省 GLM-5.4 + 双登记留痕**（本报告 §I-2 事实 + CHANGELOG「launchd 调度试点落地」条勘注 + queue Q-20261225-03）；reasoning 档位维持不可证（日志只见 model 名）。
- **修复波执行中新增事实件（探针 harness 收获，两处均会话内修根）**：①bash 3.2 UTF-8 locale 下 `$VAR` 紧贴全角字符会把多字节首字节吞进变量名（`set -u` 即崩「VAR\xef: unbound variable」；C locale〔launchd 形态〕反而正常——手工/终端跑锁冲突报告路径必崩）→ 紧贴多字节文本的变量一律加花括号；②包装器失败 jsonl 追加前须 `mkdir -p` 父目录（否则目录缺失时记录静默蒸发）。二者均已修并复验（探针 15/15 + 10/10）。
- **D12 执行回执（12-25 点名、12-26 执行）**：①X7=12-22 收盘日报**不补**（用户拍板，本行即回执）；②X4/TIP 分诊=异常源在 yfinance 库内部对限流/降级响应的未防御下标（18:25 SSL EOF 中断窗内抛出、本仓 `fetch_tip_closes` 防护不可达；12-26 复跑=纯 YFRateLimitError 同为库内）——修根=fetch 层翻译带层名 RuntimeError+测试 1 发（落点=2026-12-26 CHANGELOG「r6 修复波③（D12·TIP）」条）；③X11=数据面无缺口（两序列尾行 12-24=港股圣诞休市上一交易日），环归因=tushare hk_daily 限频 1 次/分只放首票〔00883 12-25 起 missing 消失、01378 仍记〕+eastmoney 环 18:28 健康/夜间预算墙限+tencent 环探针双票健康——「全源 returned no data」=行情相位间歇+自闸环噪声（降噪改进候选挂 Q-20261225-03）；④X8=档位操作两纪律（替补在场检查+prompt 真相源=repo 文件）入 AGENTS/CLAUDE/templates/skill（落点=2026-12-26 CHANGELOG「r6 D12 处置回执」条）；⑤附：用户同轮指正 D5 阶段「prompt 修改需 app 侧 CronUpdate」系陈旧口径（launchd 档现读 repo 文件）——已自纠并直改两 prompt 文件（落点=2026-12-26 CHANGELOG「盘前/收盘两档 prompt 文件 r6 补口」条）。
- plist 已于 12-25 20:15 重装（备份 `/tmp/.mr-private-20261225/plist-backup/`，四 label bootstrap 全过、qlib 21:00/23:00 排程核实、装副本与仓内逐字节一致）。
