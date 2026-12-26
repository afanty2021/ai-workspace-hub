# max 评审：9836d7b cross-asset 历史回补替代源接线

- 评审对象：`9836d7b`（Base `81b160c`），改动 3 文件：`tools/daily-watch/scripts/update_cross_asset_history.py`（+278/−59）、`tests/test_update_cross_asset_history.py`（+277/−25）、`CHANGELOG.md`（+1 条）。脚本自 9836d7b 至 HEAD `daa54f6` 零改动，本文脚本行号两处通用；测试文件 800 行后随 r6 修复波①有 3 行注释变动，本文引用的测试行号不受影响。
- 评审方式：三席串行独立评审（席 A 代码正确性 / 席 B 测试与变异 / 席 C 契约与文档），各自独立沙箱（`--head 9836d7b`）、护栏 + conda Quant-3.11；A/B 沙箱首建撞前一评审（launchd 档，HEAD=81b160c）残留，协调者核实后授权删除重建，未读旧结论。席位间不共享线索。
- **席位归属说明**：只有 A 席在沙箱留有探针与日志（`/tmp/maxreview-20261225-A/out/`）；B、C 两席原稿仅经消息回传、未落盘——凡标「B 席 / C 席」者按会话记录，结论已由协调者回源复核，归属本身不可回读。
- 协调者核现场：12-25 定稿前只读核 C1、I1；**12-26 用户点名核查全报告**——脚本 / 测试 / CHANGELOG 逐条对码、A 席三份探针护栏下重跑、补两枚探针（I1 `main()` 级、I3 自愈形态）、生产账本与 series 实查，明细见文末「核查记录」。
- 定稿：**1C / 4I / 11M**，判定 **With fixes**（非静默错数：C1 为 fail 可见、I1 为幂等重复，但均与声明行为不符）。**12-26 18:10 生产轮是本笔提交后的首次默认票单生产运行**——12-25 18:18 的首个 launchd 收盘轮早于本笔提交（20:00），账本 `git_head=6c485df`、落账四票来源全为旧源（`eastmoney-kline` / `sina-global`），其余 10 票进 missing；其后六轮全是带 `--tickers` 的手工修复轮。该轮之前修 C1、I1 最稳。

## Critical

### C1. ^TNX 的 FRED 失败绕过东财降级（三席独立撞线）
- **代码事实**：`update_cross_asset_history.py:494-500` `fetch_fred_series_rows` 直接返回 `_get_with_retry` 的结果；`update_us_liquidity.py:59-84` 确定性 4xx 立即 `raise`（`:77`）、重试耗尽 `raise last_exc`（`:84`），抛出的都是原始 `requests.HTTPError` / `RequestException`；链循环 `:558` 只 `except RuntimeError`。
- **实证**：A 席探针（协调者 12-26 护栏下重跑，结果相同）——FRED 抛 `ConnectionError` → 3 次尝试后异常直穿 `update_ticker`，东财 0 次调用。测试侧零 FRED 失败锁（FRED 相关用例仅 `:633` / `:648` 解析、`:510` 分发、`:724` 成功路径）。
- **影响**：CHANGELOG「非东财源失败/空返回沿链降级」对 ^TNX 在最典型失败形态下不成立（fred 边缘间歇拒连正是 fd1759d 重试要防的同族）；`main` 计 fail、退出码 1，当夜 ^TNX 不回补，FRED 恢复后靠回撤自愈。
- **修法**：`fetch_fred_series_rows` 内 `try/except requests.RequestException → raise RuntimeError`（与同文件其他 `fetch_*` 惯例对齐，保留未知源名暴露语义），或链循环非东财分支扩为 `(RuntimeError, requests.RequestException)`；补「FRED 抛 ConnectionError → 东财接管 written」测试。

## Important

### I1. 默认票单 HG00Y 重复处理（三席撞线；A 席探针 + 协调者 `main()` 级探针实证）
- **代码事实**：`:619` `list(CROSS_ASSET_HISTORY_SECIDS) + list(SINA_HISTORY_SYMBOLS)`——本笔把 HG00Y 加进 `SINA_HISTORY_SYMBOLS`（`:123`）后与 secid 表撞车，默认票单 15 条 / 14 唯一，HG00Y 在第 8、14 位。
- **实证（`main()` 级，全 mock）**：`main(["--throttle", "0"])` 中 HG00Y 被处理两遍——新浪全量请求 3 次（无重复应为 2 次）、日志两行（「合并变更 1 行」→「合并变更 0 行」）、`written` sink 含 HG00Y 两条、汇总 `ok=3`（实际唯一票只有 2 张）。
- **后果（核查勘正）**：**不在账本产生重复行**——`batch_ledger.close_batch` 按 path 去重取最晚锚（`batch_ledger.py:100-111`）。真实后果 = 每轮多一次新浪全量请求与一次节流、`ok` 双计误导 18:10 简报读数、**新浪失败夜东财尾腿被打两次（双倍消耗本笔要省的 push2his 预算）**。写入幂等，无数据错误。
- **生产面**：18:10 档不带 `--tickers`（`tools/cron/prompts/close-of-day-1810.txt:4`）→ 生产必现；12-25 当晚各轮均带 `--tickers`，尚未发生，**12-26 18:10 首现**。
- **修法**：`dict.fromkeys(...)` 去重；补不带 `--tickers` 的 `main()` 唯一性测试（现有 7 处 `main()` 调用全带 `--tickers`）。

### I2. 链表完整性测试不锁完整性 + HSTECH 零行为测试（B 席；协调者对测试全文复核）
- `test_chain_table_covers_all_tickets`（`:760-772`）只遍历已存在链条，没有「每张票必有链条」的反向断言——删某票条目后 `.get(ticker, ("eastmoney",))` 兜底，全绿。
- 链序锁分层（核查勘正）：精确等值断言仅 ^IXIC（`:777`）与 000832（`:791`）；^GSPC/^DJI、^SOX、HG00Y、XAUUSD=X 有主源 + 降级的行为级先后锁，^TNX 只有主源成功锁；^IXIC 的第 2→3 级（腾讯空→东财）与 000832 的第 2→3 级未测；**HSTECH 零行为测试**——全文件只在 `:572` / `:576` 作为解析样张的 code 出现，无请求、空返回降级、深窗断言。
- **修法**：补「secid 表 ∪ 新浪表每票必有链条 + 全票精确链序」反向断言；补 HSTECH 行为测试。

### I3. 腾讯浅源非空即断链，窗口覆盖不被校验（A、C 撞线；两枚探针 + 直连实测）
- **代码事实**：`:410` param 固定 `,,,320`、忽略 `from_iso`；`:562-563` `fetched` 非空即 `break`，不校验是否覆盖 `beg`。
- **深度实测**（协调者 12-26 直连 3 次 GET，param 与生产逐字相同）：`usINX` rows=1、`usDJI` rows=1、`hkHSTECH` rows=320（2025-09-09 起）；尾值 7430.93 / 50539.15 / 3621.780 与 series 尾行逐位一致。代码注记的「usINX/usDJI 深度仅 1 行」属实。
- **触发形态①全窗**（A 席探针，协调者重跑同结果）：空 series 全窗 `beg=20241017` → 腾讯 1 行 → `written`，东财 0 调用。`--force` / 新建 / 浅 series 的深窗回补被静默截断。
- **触发形态②多夜缺口自愈失效**（协调者探针，核查新增）：^GSPC 尾部残留 12-21、12-22 两行快照行 → `incremental_beg` 正确回撤到 `20261221` → 腾讯只回最新 1 行 → `written`，**两行快照行原样留下、东财 0 调用**；对照组东财链票同场景 3 行全愈合。即腾讯断两晚以上，Q-20261123-08 的回撤自愈对 ^GSPC/^DJI 静默失效，且此后每晚重复同样结果，直到快照行滑出 15 行回看窗。
- **影响**：CHANGELOG「只作日增量」是观测事实而非代码约束。修法（方案之一）：`fetched` 首行日期晚于 `beg`（未覆盖回补窗）时继续沿链降级东财；声明中把 hkHSTECH「可补深窗」限定为 ~320 行上限。

### I4. 「预算槽 13→5」口径不实（C 席发现；协调者勘正）
- **代码事实**：base 版 `NASDAQ_HISTORY_SYMBOLS = {"^SOX": "SOX"}`（`:84`）、路由 `:407-409` → 东财主源命中基线 = 13 − 1 = **12**；现为 5（NQ00Y / DX-Y.NYB / HG=F / CL=F / BZ=F）。差值 7 = 本笔迁出票数（^SOX 系 11-09 旧迁，不属本笔）。
- **旁证**：生产 prompt `tools/cron/prompts/close-of-day-1810.txt:10` 与 `tools/daily-watch/README.md:294` 自述均为「东财 push2his 12 票……全 roster 13」。
- **修法**：改为「东财主源命中 12→5；七票东财退为链尾兜底仍保留（东财在链内出现 13→13 不变）」。

## Minor

1. 异常降级后误报「返回空」：`:564-573` 非东财源抛 `RuntimeError`（`errored=True`）后仍落入空返回分支再写一条「历史返回空…降级」，与失败日志矛盾（XAU 单源链尾因 `elif not errored` 避开）。`errored` 时跳过该分支。
2. 降级三形态覆盖不均：异常降级测 ^SOX / HG00Y / 000832（仅 csi 段），空返回降级只测 ^SOX 与 ^GSPC/^DJI；^IXIC 三级仅 dict 断言；000832 的 csi 空→腾讯、腾讯空→东财未测；HG00Y 新浪空返回未测；XAUUSD=X 新浪空→fail 未测；多源链尾东财异常（非东财已失败后再炸）未测。
3. CSI `isdigit` 守卫无锁：坏行用例（`:619-626`）只有 `"bad"`（长度不符）与 `open=None`，无 8 位非数字 `tradeDate`（如 `2026ABCD`）——删掉 `not day.isdigit()` 全绿。
4. FRED 缺测哨兵是死代码：`parse_fred_csv:481` 的 `parts[1] in ("", ".", "None")` 删掉后行为不变——三个哨兵值 `float()` 一律 `ValueError`，已被 `:483-486` 兜住。
5. fetch 窗口过滤与 CSI 请求参数零锁：`fetch_csi_index_rows` 的 `indexCode` / `startDate` / `endDate`（YYYYMMDD）无任何断言；三个新 fetch 的本地窗口过滤未断言；`fetch_fred_series_rows` 只经 `main()` 间接跑到，`cosd` / `coed` 未断言。重试次数：FRED 侧完全未锁（无失败用例），腾讯 / 中证仅经 `side_effect` 顺序隐含。
6. 三个新解析器日期只做格式检查：`parse_csi_index_perf:430-432` 只验八位数字、`parse_fred_csv:479` 只验长度 10 与第 5 位 `-`、`parse_tencent_kline:385` 不验日期；写入路径 `upsert_series_rows` 亦无日期校验——`20260230` 类非法日期可入库（与 `parse_nasdaq_history:287` 的 `strptime` 不一致）。真实 API 不应吐坏值，影响低。
7. `test_new_close_sources_do_not_trigger_beg_recede`（`:750`）对尾行源断言偏弱：beg 初值即尾行日期，fred 只在尾行，移出 `KLINE_CLOSE_SOURCES` 回撤断言仍过——A 席变异 mut2 实测红在 `:758` 的 `assertIn` 成员断言，真正锁它的只有这一句。
8. ^TNX 东财降级腿零测试（核查改写）：旧测试对 ^TNX 只有「东财请求含 `klt`」一句弱断言（base `:504`，从未锁 secid 值），改写后 ^TNX 再无任何经东财的请求断言——恰是 C1 那条降级腿。secid 成员资格由 `:771-772` 通用尾段断言锁住，值 `171.US10Y` 新旧皆无锁。补「FRED 失败 → 东财请求 `secid=171.US10Y`」一条即可两全。
9. 文档脱节（本笔未改，核查补两处）：`system/skills/daily-watch.md:68`、`:153`（@9836d7b；HEAD 为 `:155`），`DATA-SOURCES.md:16`（000832「cross_asset kline 回补」口径）、`:18`（票级主源只列 ^SOX / XAUUSD=X、「新浪期货日线因北京日切不入历史」），`tools/daily-watch/README.md:294`、`:295`、`:487`；**另漏 `tools/cron/prompts/close-of-day-1810.txt:1`、`:10`**——受跟踪的生产 prompt 仍写「默认 13 票=东财 push2his 12 票……+新浪 XAUUSD=X」，且补跑判据「东财 12 票全部 RemoteDisconnected=限流中」在新路由下不可能出现（主源最多 5 票）；该文件属 cron prompt，改动须走双登记。登记契约测试只查文件存在性，无内容锁。
10. 全量回归数字差 1：声明 1785 passed + 11 skipped，沙箱三席复跑均 1784 passed + 12 skipped（总计同 1796，零失败）。差额 = `tools/value-reversion/` 整目录被 `.gitignore:16` 忽略、不进沙箱克隆，`test_check_value_reversion_run.py:464` 多一 skip（「工作区内没有价值回归工具」）；主检出该文件在（12-25 18:45），声明值为主检出口径。建议注明环境差异。
11. 记录面三处陈旧：①模块头 `:11-12`「本脚本行 amount 恒非 None」已过时（nasdaq / sina / tencent / csi / fred 行均 `amount=None`，只有东财 kline 行非空）；②`_fetch_chain_source` docstring（`:504-505`）称未知源抛 `KeyError`，实抛 `ValueError`（`:518`）；③`sources_used` 只记尾行源——**生产实例**：12-25 19:53 轮 ^TNX 实际写入 4 行 `fred`，账本 `sources_used` 记的是 `["eastmoney"]`（尾行是快照行）。连带 CHANGELOG 的验证方法「看 batch-crossasset 各票 sources_used」不可照做——它是整批并集、不按票记，逐票实际命中源只能读各 series 尾行 `source`。

## Strengths（三席共识，协调者复核）

- 链循环对「异常 / 空返回 / 过滤后窗内为空」三形态在 `RuntimeError` 型取数函数上处理一致；东财链尾异常不捕获上抛、单源链 XAUUSD=X 失败判 fail（`:471` / `:740`）；默认链 `("eastmoney",)` 覆盖 5 票（测试覆盖 CL=F / BZ=F / NQ00Y，secid 校验未破）。
- 腾讯 day 列序 `[date, open, close, high, low, volume]` 有真锁（A 席变异 close 误读第 3 列 → 2 测试红）；六字段 param 由 `:595-596` 精确串 + 字段数断言锁死；HG00Y scale 双侧（新浪不 ×100 / 东财降级 ×100）锁到落盘文件（`:665-702`）；`KLINE_CLOSE_SOURCES` 六族与六解析器指纹逐一对齐。
- parse/fetch 分层干净；既有 4 发分发锁改写未弱化（^GSPC/^DJI 的东财 secid `100.SPX` / `100.DJIA` 仍由降级路径锁住，`:529-530`）；下游 `three_lights.py` 不按 source 过滤。
- 本地侧人工动作可复核（C 席实查，协调者 12-26 重核）：queue `Q-20261225-02`（`:444`）、friction-log 三处（`:1526` / `:1530` / `:1540`）在；七票 series 尾行逐票对上（^IXIC 25187.15 / ^GSPC 7430.93 / ^DJI 50539.15 / HSTECH 3621.78 / 000832 417.92 / HG00Y 551.0；000832 12-22 = 422.52、HG00Y 12-16 = 533.65 与 CHANGELOG 数字一致）；两处 amend 19:25:56 开 → 19:29:07 闭 ×2；`run_archive.py verify` 全部干净 rc=0；修复轮 7/7 票与账本 19:27~19:57 六轮 open 逐票对上。

## 声明核对

| 声明 | 核对 |
|---|---|
| 七票迁出东财、链路由 | ✓ 对上 `HISTORY_SOURCE_CHAINS`（`:155-165`）与各 symbol 表 |
| 测试 37→54（+17 发） | ✓ `def test_` 计数 37 / 54；diff 内 +19 −2 |
| 全量 1785 passed + 11 skipped | ⚠ 沙箱 1784 + 12，零失败，环境差 1（Minor 10） |
| 预算槽 13→5 | ✗ 口径不实（I4，应为 12→5） |
| ^TNX FRED 失败沿链降级东财 | ✗ 代码不成立（C1） |
| 手工修复轮 7/7、amend 两步、verify 干净、双登记 | ✓ 账本 + series + verify + queue / friction-log 复核成立 |
| 12-26 18:10 生产验证窗口 | 属实且尚未到来；其验证方法「看各票 sources_used」不可照做（Minor 11③） |

## 测试实跑（护栏下，conda Quant-3.11）

- 目标文件：54 passed（A 席落盘 `test-run.log`；协调者 12-26 在 HEAD `daa54f6` 复跑同 54 passed）。
- 全量：A 席落盘 `full-run.log` / `full-run-rs.log` = 1784 passed, 12 skipped, 70 subtests，rc=0；B、C 席回传同数（无落盘日志）。
- 变异（核查后按落盘证据改写）：A 席落盘 2 发均被杀——mut1 腾讯列序 close 误读第 3 列 → 2 测试红；mut2 `KLINE_CLOSE_SOURCES` 去 fred → 1 测试红；另有缺陷探针 3 份（FRED 降级 / 票单重复 / 腾讯浅源），协调者重跑同结果。B 席自报 12 发，存活 4 发 = M3b / M4 / M8 / M11（原稿未落盘，四发存活已由协调者读码逐条复核成立），被杀数不可回读。**初稿「A 席 5 发（4+2）」「B 席 9 杀 3 存活」两处计数不准确。**

## 处置建议

修复波（用户拍板后执行，12-26 18:10 前优先 C1、I1）：C1 包裹 FRED 异常 + 降级测试；I1 去重 + 默认票单唯一性测试；I2 链表反向覆盖断言 + HSTECH 行为测试；I3 未覆盖 beg 继续降级 + 声明限定；I4 口径勘正；Minor 1 / 3 / 4 / 8 / 9（含生产 prompt，走双登记）/ 10 随手修。修后逐笔 `check_commit_health.py`。

## 核查记录（2026-12-26，用户点名）

| 条目 | 核查手段 | 结果 |
|---|---|---|
| C1 | 对码 + A 席探针护栏下重跑 | 成立 |
| I1 | 对码 + 协调者 `main()` 级探针 + 账本 | 成立；**勘正**：账本不产生重复行（`close_batch` 按 path 去重）；补 `main()` 级实证与生产首现时点 |
| I2 | 测试全文对码 | 成立；**勘正**：除 ^IXIC / 000832 外其余票有行为级先后锁，HSTECH 确为零 |
| I3 | 对码 + A 席探针重跑 + 协调者自愈探针 + 3 次 GET | 成立；**补强**：深度 1 行实测坐实；新增触发形态②（多夜缺口自愈失效） |
| I4 | base 对码 + prompt / README 原文 | 成立；**勘正**：初稿「八票」应为七票 |
| Minor 1~11 | 对码 | 全部成立；**勘正** Minor 5 措辞、Minor 8 定性、Minor 9 行号漂移与漏项、Minor 10 成因；Minor 11 补生产实例与「验证方法不可照做」 |
| 声明面 | CHANGELOG 原文 + 账本 + series + verify + queue / friction-log | 37→54、7/7、amend 两步闭环、verify 干净、双登记均成立；13→5 不成立；1785+11 与 1784+12 并存成因查清 |
| 变异计数 | A 席沙箱落盘日志 | 初稿两处计数不准确，已改写 |

核查过程自纠三处（未带入报告，已记 friction-log 12-26 条）：zsh 双引号内 `"$rev:path"` 的 `:t` 被当修饰符吞、计数假 0（阳性对照抓出；用户 12-26 拍板，已补进 AGENTS / CLAUDE / 两份模板四处同源 zsh 条）；I1 探针判定行预期值写错（以数据行为准）；账本按 run_id 子串筛日期漏掉两条 `amend-done`（改按 `at` 字段复核后确认闭环）。

## 处置回执（2026-12-26 修复波，用户拍板「按报告处置建议全修」）

- **修复波① `a53bdc4`（代码+测试）**：C1（`fetch_fred_series_rows` 包 `requests.RequestException → RuntimeError`）+ I1（`default_history_tickers()` 保序去重）+ I3（窗起覆盖闸：非东财源非空但首行晚于 beg 判深度不足，弃浅数据沿链降级、无后续源仍写入留痕）+ Minor 1（异常降级不再重复报「返回空」）/3（CSI 八位非数字用例）/4（FRED 缺测哨兵删除）/8（^TNX secid=171.US10Y 降级腿锁）全落；I2 落点=测试面（反向覆盖+全表精确链序+HSTECH 成功/空返回两发）；测试 54→61；变异三发全灭（撤包裹/撤去重/撤闸门 4 测试立红）+还原逐字节一致；全量 1798 passed+11 skipped（主检出口径）。
- **修复波②（docs+生产 prompt，同波次笔）**：Minor 9 全部落点——skill `daily-watch.md`（源清单行+18:10 第 3 条+限流判据）、`DATA-SOURCES.md`（000832 行+票级覆盖段扩全链）、`tools/daily-watch/README.md`（push2his 行/Nasdaq 行/:487 注记）、生产 prompt `close-of-day-1810.txt`（默认 14 票=票级源链+「东财主源 5 票全断」限流判据；双登记=CHANGELOG 修复波②条+queue Q-20261226-01）；I4 口径勘正与 Minor 10 双口径、C1 勘注回填 9836d7b 条。
- **未修（原建议范围外，记录备查）**：Minor 2（降级三形态覆盖不均，I2 已补 HSTECH/链表两处为部分覆盖）/5（fetch 窗口与 CSI 参数零锁）/6（新解析器日期只验格式）/7（beg 回撤测试尾行弱锁）/11（模块头 amount 注记过时+docstring KeyError+sources_used 只记尾行源——「验证读 series 尾行 source」口径已在本回执注记〔r7 复查 I-1 勘注（12-26）：原句「与本回执与 CHANGELOG 注记」半边落空——CHANGELOG 全文并无此正向口径；9836d7b 条尾旧验证句已随复查修复波②补勘注〕）。
- **生产验证窗**：12-26 为周六（美东 12-25 圣诞休市），当日 18:10 轮=日增量形态冒烟（各源应回 ==beg 行、零降级零东财调用）；首个含新数据的实质验证窗=12-28（周一）18:10。〔r7 复查 M9 精度勘注（12-26）：北京 12-28 18:10=美东周一盘前，美股票（roster 12/14 票）新收盘最早 **12-29（周二）18:10 轮**进；12-28 轮可验的新增量仅 000832 的 12-25 收盘（视中证发布节奏，12-26 轮也可能已拉到）与 ^TNX FRED 12-24 值愈合（视 FRED 发布节奏）——验证判读一律以「各 series 尾行 `source` 是否健康+fail 数」为准，勿按「12-28 轮应含新数据」判失败。〕验证方法=读各 series 尾行 `source` 字段（账本 `sources_used` 为整批并集、不可按票读，见 Minor 11③），并以 batch-crossasset 的 fail 数为辅。

