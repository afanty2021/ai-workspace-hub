# max 复查评审：r9 修复波（2027-01-01 定稿报告）

> 评审对象：`a5c7395..fee4660` 共 6 笔——在途波 `5a189f8`（盘前档 Qwen4/high+case 段退役+排程 08:00，r9 时为工作树态、首次独立评审）+ 修复波①-④（`15663c6`/`1b6c188`/`f2493f9`/`a76e191`）+ docs 笔 `fee4660`。评审三问：修没修对、修没修全、有没有修出新问题。`fee4660` 之后 5 笔（1733f3f/b877a4d/c77aa7d/36fd5f5/80c3c95）非评审对象。
> 方法：三席串行（席 A 代码正确性 / 席 B 测试质量与变异 / 席 C 契约·登记·生产面）+ 协调者独立回源裁决与生产面核查。沙箱 `/tmp/maxreview-20270101-{A,B,C}/hub`（HEAD=`fee4660`，基建自检 PASS），主检出全程只读，报告各落沙箱 `out/report.md`。
> 推送态（协调者主检出 SSH 实证）：`origin/main` = `80c3c95` = HEAD，区间 6 笔全部已推送；CI 三跑全绿（`52948537974`=修复波推送波 / `52962361199`=c77aa7d / `53151746282`=80c3c95）。

## 〇、基线与方法

- **全量基线**（席 B，护栏下）：**1827 passed / 12 skipped / 70 subtests**——净增 +9 与四笔声明逐笔吻合（波①+1 preflight、波②+1 health、波③+1 XC、波④+6 契约网 9→15；r9 基线 1818）。1 发 skip 口径差定位闭环：worktree 口径 13 vs 主树 12 = `tests/test_check_value_reversion_run.py:464` 读 gitignored 本地侧真实文件对拍类，非提交引起。
- **逐提交健康检查**：席 B `--base a5c7395 --full --ruff` **6/6 绿、ruff 0 错**，逐笔测试增量与声明全对上；席 C 默认档 `--base 4d638f6` 15/15 绿。
- **变异纪律**：三席每发=改沙箱→跑相关套件→`git checkout --` 仅还原目标文件→sha256 对拍逐字节一致；红名单按最小变异口径书写。席 A 5 发变异+9 探针、席 B 12 发（9 红+3 零红）、席 C 2 发抽验；nonet.log：A/B 各 1 行（收尾阳性对照自证，全程真实违规 0）、C 零外联（文件不存在=0 行等价）。三席沙箱终态零残留（协调者逐仓核过）。
- **声明可信度坐实**：r9 修复波提交声明的变异红名单被席 B 100% 复现（含 V8「两红两绿」）；还原哈希 `d13bfe64`/`e26e656d`/`425cfea5` 与波①②③声明逐字对拍。

## 一、协调者独立核查（先于定稿）

1. **K1 装态↔仓内**：`launchctl print` 盘前档=08:00 Mon-Fri；装态 plist 与仓内 `plutil` 逐字节 IDENTICAL——O-4/K1「生产≠提交态」gap 随 `5a189f8` 闭合属实，「从提交态重装会回退盘前档」提醒失效。
2. **K2 生产跑**：12-31 18:10 收盘档 wrapper banner 实录 `model=Qwen4-35B-A3B-UD-Q4_K_M(pin,level=high)`（与席 C 沙箱侧 run-log `RUN-20261231-1832-watch`、feishu ok 18:56:12 三证互闭合——席 C M-3 的「模型面待核」半边就此闭）；**01-01 08:00 盘前档 rc=1**：pin 面正确但 bigmodel 撞 429 周月上限（09:59 重置）——即 launchd-pilot 在案的 providerOrder 事件（cron 副本 providerOrder 与主配置相反，当晚 22:45 副本重生成修复）。**pin 每轮从宿主 config 重生成副本，副本侧修复能否持久到 01-02 08:00 为待验证点**；该事件与本轮 M-4（模型/provider 面活跃调整期）直接相关语境。
3. **K3 独立复现**（还原逐字节）：A-1 形态②（dst=symlink→src：rc=0、src 经 symlink 被原地注入，终态沙箱 A）✓、B-M1（label 后缀回退 2 处：契约网 15 发 0 红、还原=`fd88284f…`与席 B 声明一致）✓；~~B-M2~~ **勘误（2027-01-02 处置时自查）**：协调者对 B-M2 的首发复现**无效**——探针替换串未命中该 plist 的单行 dict 格式，`5 -> 0` 系「替换 0 处」被误读为成功，该 0 红不构成证词（席 B V11 为其本人变异、不受影响）；M-3 的锁承重终验由修复波①新排程锁变异补坐实（plistlib Minute 0→35×5 → 恰 1 红，见 §九）。
4. **席 C 两处行号勘误**：I-1 所引 CHANGELOG 行号实为 **:13**（席 C 报告标 :12，偏一位）；实质三处失效指引原文逐字核实（见定稿 I-1）。
5. **K4 旧副本残留**：`~/.zcode/v2/provider_config.cron.json`（12-31 15:45，旧共享名）仍驻盘——与席 A O-A3 同见观察 O-2。

## 二、定稿结论

**0C / 2I / 7M / 7 观察，判定 With fixes。** 六笔全部「修没修对」：r9 定稿 1 Important+12 Minor 的修根与锁面义务全部落地、无修坏面、无声明造假；两条 Important 均为登记/文档面欠账（一条勘注笔+一次 skill 同步可闭），不阻断。

## 三、Important（2 条）

### I-1｜`5a189f8` CHANGELOG :13（Q-20261230-02 条）条目层声明↔净树错位：②模型面节净树零 footprint+三处失效操作指引+条目层零勘注；fee4660 入库的 r9 报告对照结论失准（席 C，协调者全链坐实）

- **净树事实**（hunk 实证）：case 分档段在本笔是**被删除**的（`-CRON_MODEL_ID="Muse-Glimmer…"→分档覆盖注释→case "$LABEL" in→GLM-5.3-Flash` 整段删除、+历史注释替代）——12-30 的 Muse-Glimmer/medium 分档版只存在于工作树，**从未入过任何提交**。
- **条目错位**：:13 条目②声明「盘前档分档覆盖 Muse-Glimmer/medium」「收盘档沿缺省 Muse-Glimmer/low 不变」，并含三处失效操作指引——「**回 GLM=改本 case 两行**」「出稿晚于 09:30 开盘即**改回 GLM case 两行**或调档」（指向本笔已删除的代码）——条目层无任何勘注/落点词。按 r6 拍板「条目层落点义务不因提交信息层已写明而豁免」与「改动级对照」口径，属该计案家族**新变体**（同笔双条目净抵消形态）。
- **报告层失准**：fee4660 永久入库的 r9 报告 :261 称拆笔会致声明超前树「故合并一笔」——合并只是把错位压进同一笔、并未消除；:307 改动级对照清单对 `5a189f8` 只列「Qwen4 常量/case 段删/plist」三项（漏 prompt 5 处、未揭示净抵消），「五笔全对上」对该笔是过强声明。
- **缓解项（不构成豁免）**：提交信息透明说明合并理由、:12 条目写明退役全链、wrapper 历史注释完整、queue :457 一致——但 r6 先例明文提交信息层不豁免条目层。
- **修法**：随下次 docs 触笔①:13 条目内补勘注（「②模型面 case 段净效果已随同笔退役删除，本条留档 12-30 生产实况；模型面回滚以 CRON_MODEL_* 三常量或 CRON_MODEL_PIN=0 为准」）；②r9 报告 :261/:307 补一行勘注。不回写 git 历史。

### I-2｜`system/skills/daily-watch.md:153` 调度拓扑权威段两处过时（席 C 定级升格 ≡ 席 A A-2，协调者主检出实证）

- 「`ai.workspace-hub.premarket-report`（Mon-Fri **08:35**…）」——plist 已 08:00；「launchd 无头模型面=宿主缺省，**未钉档**，r6 I-2/D2 登记」——12-30 已钉档、12-31 已 Qwen4/high，该句错两拍且与 queue :456/:461 两行 done 打架。
- **为何 Important**：AGENTS.md/CLAUDE.md :155 明文「拓扑权威=本段」，权威段与真相源打架直接误导无人值守排查与后续会话；且为**同族第 2 案**（r8 修复波④ 0ba7d96 刚修过「prompt 已改 skill 停留旧口径」K-M1），按「同一个坑不打第二次补丁」硬规则升格。
- **修法**：随下次 skill 触笔两处同步（08:00 带历史注记「沿 premarket-0835 历史名」；钉档句改「钉档本机 oMLX Qwen4/high（Q-20261230-01→Q-20261231-04），机制见 wrapper 头注」）。

## 四、Minor（7 条）

| # | 来源 | 内容 | 位置 | 修法建议 |
|---|---|---|---|---|
| M-1 | 席A A-1（协调者复现形态②） | pin js dst 守卫 symlink 层两形态绕过：①`/tmp`→`/private/tmp` 前缀形态（repoRoot 经 `__dirname` realpath、dst 仅 `path.resolve`）→ dst 指仓内仍 rc=0 写入成功；②dst 为指向 src 的 symlink → 字串比较不命中 → `writeFileSync` 跟随 symlink **原地覆写宿主 config**（探针实证 rc=0+src 被注入）。手用级：生产 wrapper 硬编码 dst 路径不受影响 | `tools/cron/pin_cron_model.js:57-67` | dst 存在时 `fs.realpathSync` 再比较（不存在时对最深存在祖先 realpath）或 `ino+dev` 同体判定；同笔补一发「dst=symlink→src 拒绝」行为锁 |
| M-2 | 席A A-3 ≡ 席B B-M1（协调者复现） | **M-6 修复本体零回归锁**——label 后缀回退共享路径，契约网 15 发 0 红；竞态修复可静默蒸发。r9 未声明 M-6 有锁（非虚报），属修复面/锁面不对称 | `run_zcode_prompt.sh:94,:96` | 契约网一行 `assertIn("provider_config.cron.$LABEL.json", wrapper)`，与 M-7/M-10 同构 |
| M-3 | 席B B-M2（协调者首发复现无效已勘误，见 §一.3/§九；承重终验=修复波①新锁变异） | **plist 排程零锁**——premarket 五档 Minute 0→35 全回退 0 红（08:00 是对冲串行队列时延的拍板值，回退即回到时延敏感窗）；Hour/Weekday 同理无信号 | `tools/cron/launchd/ai.workspace-hub.premarket-report.plist:19-31` | PlistContractTests 加一发 StartCalendarInterval 语义锁（Weekday 1-5×Hour 8×Minute 0 五档快照） |
| M-4 | 席A A-4 ≡ 席B B-M3（裁决） | **钉档常量面零锁**——`CRON_MODEL_ID` Qwen4/high 回退 Muse/low，契约网+health 29 发 0 红；M-11 作废成立（case 段确删）但「原 M-11 想保护的模型面决策」无等价承接。**修法裁决**：取两席交集=最低限**结构锚**（四常量键存在且非空、`CRON_MODEL_PIN∈{0,1}`，防整段删除）；**不锁具体模型值**（席 B 论证采纳：改档=常态拍板操作+双登记兜底，且 01-01 生产 429 事件佐证 provider/模型面仍处活跃调整期，值锚摩擦大）；「接受+注记不锁」为备选，交拍板 | `run_zcode_prompt.sh:85-88` | 结构锚一发（如拍板）；或注记接受 |
| M-5 | 席C M-1（席 A 判「无需改」为少数意见，已记录） | 生产 prompt f 项背景句残留「launchd 迁移四档（**08:35**/18:10/18:25/21+23）」——`5a189f8` prompt 同步漏网；无人值守模型每晨读它对照 LAUNCHD-FAIL 行。属历史背景句非判据，危害轻；席 A 读作带「2026-12-25 起」历史限定、席 C 读作与现态不符残留，两读并存，修复成本极低 | `tools/cron/prompts/premarket-0835.txt:9` | 随下次 prompt 触笔顺带（改 prompt 须直改+双登记），不单开笔 |
| M-6 | 席C M-2 | `5a189f8` 提交信息「prompt 四处同步」实为 **5 处**文本改动（CHANGELOG :13 「四处同步」标题下列举 5 处，计数与列举不符）；已推送不回写 | `5a189f8` 提交信息 / CHANGELOG :13 | 报告勘注留痕即可；今后多点措辞同步按「N 处文本/M 处位置」计数 |
| M-7 | 席C M-4 | plist Comment 历史注记停 12-30 态（「前移 08:00 换 Muse-Glimmer/medium」），12-31 换 Qwen4/high 未补记——模型面不在 plist、非义务违反，单读 plist 会误判当前模型 | `ai.workspace-hub.premarket-report.plist:8` | 随下次 plist 触笔顺带补一句；无触笔则接受（wrapper 注释+queue 已完整记载） |

## 五、观察（7 条，不计级）

1. **0835 label 命名漂移→保留不改**（席 C 判断，指定观察项）：改名牵 plist ProgramArguments/prompt 文件名/契约锚/锁目录/日志名/failures slot/副本名/历史引用 7+ 面，收益纯命名；plist Comment+prompt 首行双注记已覆盖误导面。
2. **旧 pin 副本宿主侧残留**（席A ≡ 协调者 K4 实证）：`~/.zcode/v2/provider_config.cron.json`（12-31 15:45）为 label 后缀化后的孤儿副本，含明文 apiKey（0600 仓外）；副本份数=label 数、wrapper 无清理机制。卫生观察，人工确认后可删。
3. **pin 在互斥锁之前**（席 A）：同 label 并发时第二实例锁处 exit 9 但副本已被其覆写；同版本幂等无实害、跨版本窗口极窄，且「模型面不进失败检出网」为头注明文设计。
4. **node 缺席环境静默零锁注记**（席 B）：PinModelJsBehaviorTests 四发 `skipUnless(which("node"))`——node 缺席环境 M-5/M-8 锁整体跳过；本机全跑实红，CI 腿 node 在场与否未核（CI 绿不区分跑/skip）。
5. **Q-20261231-05 未被 r9 报告/fee4660 CHANGELOG 引用**（席 C）：条目在案且与 §十二 语义一致，fee4660 时点是否已在案本地侧不可考。
6. **「生产首验」时态毛边**（席 C M-3 降格，协调者已闭合实质半边）：CHANGELOG/提交信息以完成态锚定 18:10 档（落笔早于发生）；queue 原文诚实将来时。协调者已实证该档真实发生且模型面=Qwen4/high（K2），声明实质成立，仅时态毛边，随下次 docs 触笔可勘注或不动。
7. **历史语境标注面**（席 A）：health `:48,:50` r8 I-1 修根注释中的「08:35」系历史病灶记录、96h 窗从 08:00 起算仍完整覆盖周五四档（57h<96h）——语义不变，无需改。

## 六、Strengths（三席共识）

- **修复义务全对账**：r9 定稿 1I+12M 的修根与锁面全部落地且改动级声明与树严丝合缝（三席独立核对+席 B/C 变异抽验）；I-1 异 context 方案经 V1（g12b 移位复现 0 红→1 红翻转）证实把「拒绝先于报告改写」的顺序义务真正变成可检出。
- **变异/还原纪律过硬**：席 B 12 发红名单与 r9 及提交声明逐发一致、还原 sha256 三值与波①②③声明逐字对拍；席 A 9 探针字面形态全拦+正路径行为保持；席 C 以声明原始签名（`得到 'cl=f'`）与 pristine 哈希复现。
- **M-11 作废三席一致实证成立**：case 段确删、零执行面悬挂引用、既有契约网判别力在全部变异轮次中完好。
- **登记面扎实**：5a189f8 双登记双向互指闭环（CHANGELOG 两条+queue :457/:461）、M-12 勘正高质量（原错号留痕+不回写双落+证据行号实核相符）、M-12 错号家族未复发（六条 CHANGELOG 交叉引用全对到实体）、friction 12-31 三条在案、§十一 不处置项零误动。
- **在途波完整评审通过**：plist 五档 Minute 0×5/Weekday 1-5 结构合法、prompt 5 处措辞同步（ET 算术对）、常量三行+退役历史注记、`install_launchd.sh` 无硬编码排程（HEAD 重装=08:00+Qwen4 态）、O-4/O-5 gap 连带闭合。
- **生产生效实证**：Qwen4/high pin 面真实上产（banner+run-log+feishu 三证）；装态=仓内逐字节一致。

## 七、判定

| 席 | 判定 |
|---|---|
| A（代码正确性） | With fixes（0C/0I/4M/4 观察） |
| B（测试质量与变异） | Yes（0C/0I/3M+1 观察） |
| C（契约·登记·生产面） | With fixes（0C/2I/4M） |
| **定稿** | **With fixes（0C/2I/7M+7 观察）**——撞线合并：A-3≡B-M1→M-2、A-4≡B-M3→M-4、A-2⊂C-I-2→I-2、A-O1/B 悬空指引⊂C-I-1→I-1；席 C 行号 :12→:13 已勘正 |

## 八、处置建议（待用户拍板，本场不执行）

1. **勘注+同步笔**（一次 docs/skill 触笔清 I-1+I-2）：①CHANGELOG :13 条目内补净抵消勘注；②r9 报告 :261/:307 补一行勘注；③skill :153 两处（08:00+钉档态）。
2. **测试笔**（M-2/M-3 一行/一发+M-4 结构锚如拍板+M-1 锁半边）：契约网 label 后缀锚、plist StartCalendarInterval 语义锁、常量结构锚、pin js symlink 拒绝锁。
3. **pin js 修根**（M-1，可缓）：realpath 统一或 ino+dev 同体判定——手用级，可随测试笔同波或单缓。
4. **顺带面**（不单开笔）：M-5 prompt f 项（须双登记）、M-7 plist Comment、M-6/O-6 随勘注留痕。
5. **机制化**（I-2 第 2 案驱动，席 C 建议）：cron 排程/模型面变更同源面清单固化为「plist+prompt+wrapper+skill 调度拓扑段」四处，落点=skill 拓扑段或 review-infra 任务书模板。
6. **生产观察线**：①01-02 08:00 盘前档验证 providerOrder 修复持久性（01-01 08:00 rc=1 bigmodel 429、当晚 22:45 副本重生成，launchd-pilot 线在案）；②旧副本 `provider_config.cron.json` 卫生清理（人工确认后删）。

<!-- 文件说明：max 复查评审 r9 修复波定稿报告（2027-01-01，三席串行+协调者；只落盘待拍板）。 -->

## 九、处置回执（2027-01-02 用户拍板「全修→入库+拆笔提交」；三笔执行）

- **修复波① `f7b3387` fix(cron)**：M-1/M-2/M-3/M-4——pin js dst 守卫 dev+ino 终案+契约网四锁。M-1 实证三形态（席A ①②+协调者修根中追加形态③=大小写不敏感卷 symlink 存串拼法≠realpath 规范形，席A 两形态修根首版「realpath 统一」仍被手工探针打通→升 dev+ino 终案）；测试 15→21 发；变异四发全灭+还原逐字节一致；全量 1834/11/70（=HEAD 主树今日基线 1828/11+6；与席 B 沙箱基线 1827/12 的 1 发差=value-reversion run.json 在 tools/ 下不入沙箱叠加，数学闭合）。
- **修复波② `0237d82` docs(daily-watch)**：I-2 skill 拓扑权威段两处勘正+**机制化清单固化**（plist+prompt+wrapper+skill 拓扑段四处，同笔核对）；M-5 prompt f 项当时/现行注记（cron 行为变更双登记=CHANGELOG 条+queue Q-20270102-01〔本地侧 done〕）；M-7 plist Comment 模型面注记（plutil -lint 绿）。
- **修复波③（本笔 docs(review)）**：本报告入库（含 §九 回执+§一.3 勘误）+I-1 两处勘注（CHANGELOG「盘前档排程 08:35→08:00」条目内净抵消勘注+r9 报告 :261/:307 对照结论勘注）+M-6（提交信息 4→5 计数）与 O-6（生产首验时态毛边）随勘注留痕+queue Q-20270102-02〔本地侧〕。
- **机制决策偏离报告草图留痕**（全修授权内）：①M-4 采两席交集最低限=**结构锚**（不锁具体模型值——席 B 论证采纳：改档=常态拍板操作+双登记兜底；值锚摩擦大）；②M-1 修根从报告草图「realpath 统一」升 **dev+ino 终案**（形态③实证字串口径不可救，见 §一.3 勘误与 f7b3387 条）；③机制化落点=skill 调度拓扑段（报告给的两选一取 skill，review-infra 任务书模板不动）。
- **未处置项（如实注记）**：①观察 O-1~O-7 未动（0835 命名保留判断、pin 在互斥锁前窗口、node CI 判别力注记、Q-20261231-05 引用缺失等）；②旧 pin 副本 `~/.zcode/v2/provider_config.cron.json` 清理=**仓外含 apiKey 文件，按本报告口径待用户人工确认后删**（本场不动）；③01-02 08:00 盘前档 providerOrder 持久性验证=时间窗未到（launchd-pilot 线在案：01-01 08:00 rc=1 bigmodel 429、当晚 22:45 副本重生成）；④「3. pin js 修根可缓」已随修复波①同笔执行（全修口径）；⑤修复波②装态 plist 与仓内暂差一句 Comment（下次 install 自然同步，无行为面）。
- **拆笔纪律**：三笔逐提交健康检查（`check_commit_health.py --base <波前 HEAD> --full --ruff`）于本笔落树后同会话内执行（Q-20261126-06），结果随会话收尾汇报与 queue 记录；推送另听点名。
