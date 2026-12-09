# 2026-12-09 max 评审：与上游合并的工作树（`merge/upstream-v1.0.0` @ `cd53d7b`）

> 三席串行 + 协调者逐条回源。评审期间主检出（main=`83fdded`）与合并工作树全程只读未动；合并**尚未合入 main、未推送**，等用户口令。

## 一、范围判定

- **被评审对象**：合并提交 `cd53d7b`（父 1=`83fdded` 本仓 main，父 2=`ec8807a` 上游 main；merge-base=`e01a41a`），分支 `merge/upstream-v1.0.0`，工作树 `/Users/berton/Github/Invest/ai-workspace-hub-wt-upstream-v1`。
- **合并给 main 的净变化**：155 文件，+20867/−52；其中 `hub-ui/` 110 个文件。上游侧 `e01a41a..ec8807a` 共 13 笔（v0.9.0 + v1.0.0）。
- **隐性冲突面**（自分叉后两侧都改过的文件，13 个）：`.github/workflows/ci.yml`、`.gitignore`、`AGENTS.md`、`CHANGELOG.md`、`CLAUDE.md`、`README.md`、`system/integrations/object-model.md`、`system/templates/{AGENTS,CLAUDE}.md`、`tools/daily-watch/scripts/{check_setup,fetch_market_data,generate_daily_report,workspace_paths}.py`。
- **手工处置**（重点复核对象）：4 份入口文档「核心路由」表冲突（两行并存）；`CHANGELOG.md` 自动合并后分节错乱，已脚本重排（恢复顶部 `## Unreleased`）。
- **不在范围**：Windows 实机行为（无环境）；`upstream/market-quotes` 分支（未合入 main）。

## 二、方法

- 三席串行（一席交稿 → 协调者回源 → 再放下一席），各占独立沙箱（`tools/review-infra/build_sandbox.sh`，HEAD=`cd53d7b` + APFS clone 叠加主检出 gitignored 本地侧，密钥文件 0）：

| 席 | 范围 | 沙箱 | 用时 | tokens |
|---|---|---|---|---|
| A | 合并正确性、隐性语义冲突、daily-watch 生产管道、upgrade/install 预览、全量测试与变异、快进预演、提交声明↔树 | `/tmp/maxreview-20261209-A` | 约 18 分钟 | 13.4M |
| B | 安装/启动脚本三平台、hub-ui 本地服务面、依赖供应链、CI、第三方子仓库边界 | `/tmp/maxreview-20261209-B` | 约 17 分钟 | 4.9M |
| C | 入口文档、事实性声明对照本仓现实、CHANGELOG 语义、链接契约、工作区升级路径、starter 示例 | `/tmp/maxreview-20261209-C` | 约 20 分钟 | 13.5M |

- 席位纪律：主检出与合并工作树只读、不派子代理、Python 走 Quant-3.11 + 禁网护栏、脚本落文件（禁 stdin 直喂）、变异前后 sha256 核对、零命中带阳性对照、边做边写 `report.md`。
- 协调者：派发前攒独立线索（不透露给席位）；每席交稿后逐条回源，强项做抽核；席位报不出的面由协调者在主检出/外部补核（上游 CI 记录、全局 git 配置、lockfile）。

## 三、结论

**0 Critical / 9 Important / 22 Minor —— 可快进合入（ff-merge）：Yes。**

- 合并的**机械正确性达到可证明级别**：除声明过的 CHANGELOG 重排外，合并树 = merge-base + 本仓 diff + 上游 diff 逐行成立（A 席全量 155+397 文件对称差分；协调者对 13 个双侧改动文件两方向独立抽核 12/13 全等，唯一不等的就是 CHANGELOG，且四版本行守恒、丢失 0）。
- 13 个双侧改动文件与上游全部新增文件的引用面**无隐性语义冲突**；4 份入口文档四处字节同源；路由 35 个引用路径零断线。
- **生产管道安全**：合并后 `fetch_market_data.py` / `generate_daily_report.py` 对真实股票池解析 77 条与合并前逐字节一致；整链护栏禁网干跑到报告落盘、`table_shape_issues=0`；上游对日报代码的改动仅 `read_user_text` 编码容错接线（现有 UTF-8 无 BOM 文件零行为变化）。**合入后 cron 不需要任何改动。**
- **hub-ui 本地服务面**：只绑 `127.0.0.1:3000`、API 只读（10 路径白名单、405/400/403 实测）、四层路径防穿、三层跨站防护、零写接口、零子进程；依赖 542 包全官方源、integrity 无缺、零安装期脚本、`npm audit` 0 漏洞。
- 9 条 Important **没有一条是合并引入的**：2 条测试零锁（缺守护）、1 条 CI 触发面、1 条上游安装器供应链设计、5 条上游固有/本仓既有的文档债。合并不引入、不恶化任何一条；合入后单开修复波即可。

## 四、Important（逐条经协调者回源核实）

| 编号 | 席 | 位置 | 现象 | 修法 |
|---|---|---|---|---|
| I-1 | A | `tools/daily-watch/scripts/fetch_market_data.py:78,85`、`generate_daily_report.py:45,58`、`check_setup.py:78` | `read_user_text` 在**配置/env 装载路径**上的采用是零锁：回退成 UTF-8 硬编码读取后护栏全量 1563 passed 全绿 | `tests/test_user_file_encoding.py` 补 2–3 发：GBK/BOM 写 `daily-watchlist.yaml`/`.env` → 断言 `load_config`/`load_env_file` 正常读出 |
| I-2 | A | `CHANGELOG.md:3` | 顶部 `## Unreleased` 结构无任何机械锁：改名后三契约文件 31 passed。本次合并的自动合并恰好刚把分节弄乱过一次 | `test_repository_contract.py` 补一发：首个 `## ` 标题必须是 `## Unreleased` |
| I-3 | B | `install.sh:4,51,57,143`、`install.ps1:3,161` | 一键安装链执行**未固定的外部代码**：`curl \| bash` 自可变 main、clone 不钉 commit/tag、`curl \| tar` 无 pipefail、执行 visual-stock 仓的 install 脚本。**本机放大因子**：全局 git 配置 `url.https://ghfast.top/https://github.com/.insteadOf` 在册，任何 `https://github.com/...` clone 都经第三方代理，代理层替换无检测 | 上游侧修根（钉 release tag / pipefail / tarball 校验），可提 issue；本仓侧不使用一键安装、文档加一句说明 |
| I-4 | B | `.github/workflows/ci.yml:3-5,49-99` | `one-click-install` job 每次 push、三平台、联网 clone 并执行上游三仓未固定代码；外部仓不可用则本仓 CI 必红；fork Actions 已启用，推送后立即生效 | 推荐「收敛」：加 `paths` 过滤 + `concurrency`，或改 `schedule` + `workflow_dispatch` |
| I-5 | C | `README.md:77`、`tools/daily-watch/config-examples/daily-watchlist.watchlist.starter.md:5`、`INSTALL-FOR-AI.md:290` vs `README.md:289`、`AGENTS.md:114-115` | 「A 股、港股要填 Tushare token / 没填跳过」与「mootdx/东财/腾讯/新浪免 key 内置」两套事实并存（上游版 `fetch_market_data.py` mootdx 0 命中，本仓版 26 命中）；starter 股票池随本仓代码一起装出，注释与随装代码矛盾 | 按「上游安装形态 / 本 fork 形态」分别表述三处 |
| I-6 | C | `README.md:14,32,166`、`INSTALL-FOR-AI.md:16` vs `AGENTS.md:3,45` | 「六大能力」vs「七大能力」；README 全文无 masters（合并前本仓 README 即如此，非合并引入、合并未修） | fork 文档整备一笔改齐 |
| I-7 | C | `hub-ui/lib/market-reader.ts:23`、`hub-ui/README.md:58` | hub-ui 行情接线声明不成立：reader 读 `chg_1D/5D/1M/3M` 或 `change_pct`，而两版 `fetch_market_data.py` 输出的是 `changesPercentage`；照 README 保存 fetch 输出 → 价格/日期显示、**涨跌列全空**；仓内无 `market-data.json` 生产者（上游固有缺陷，原样带入） | 上游加适配或 reader 兜底认 `changesPercentage`；本仓侧先标注现状，要做市场页需自写适配器 |
| I-8 | C | `INSTALL-FOR-AI.md:161-178` | Step 2 手动清单缺本仓 3 个文件（`knowledge-lifecycle.md`、`masters.md`、`workspace-doctor.md`），前两者被安装后的 AGENTS.md 路由直接引用；安装器主路径整目录复制不受影响 | 清单补三行 |
| I-9 | C | `system/skills/upgrade-workspace.md` | 无 fork-vs-upstream 方向警示：以 `ec8807a` 树为 source 对本仓树预览 = 受管变化 35 / 人工合并 6，35 个全是本仓领先上游的自研文件；判据只比 digest 不分方向，`--apply-managed` 会降级覆盖 35 个 git 已跟踪文件、弄脏工作树（有备份，mixed 六文件安全） | 文档补「本仓 hub 即工作区，升级一律 git merge，禁止以外部检出为 `--source` 跑 apply」 |

## 五、Minor

| 编号 | 席 | 位置 | 现象 | 备注 |
|---|---|---|---|---|
| m-1 | A | 合并提交 `cd53d7b` 标题 | 「v0.9.0..v1.0.0 (e01a41a..ec8807a)」：标签 `v0.9.0`→`f71c5d9`，该区间仅 4 笔，实合 13 笔 | 同行 hex 括注正确；见拍板项 D1 |
| m-2 | A | `tools/wyckoff/reference/lunqfx-wyckoff.pine`（主检出工作树） | 主检出 `i/lf w/crlf`（33135B）vs 合并工作树 LF（32519B），索引 blob 同为 `18f0eff`；ff 不触碰它；升级预览会多 1 条 `[change]` 噪音 | 历史检出遗留，与合并无关 |
| m-3 | A | `workspace_paths.py:34-48` | ①无 BOM 的 UTF-16 会经 utf-8-sig「成功」解出 NUL 串（事实）；②`splitlines(keepends=True)` 与原文件迭代的换行集合差（推测，未构造用例） | 记事本不产此形态 |
| m-4 | B | `hub-ui/components/reader-image.tsx:5-9` | 工作区文档内远程图片阅读时由浏览器直接加载（阅读追踪面）；已 no-referrer 且 README:85 已披露 | 可选：经 /api 代理 |
| m-5 | B | `hub-ui/vite.config.ts:101` | 错误信息原样回显，含绝对路径（`ENOENT ... '/private/tmp/.../ghost.md'`） | 仅本机可达方可见 |
| m-6 | B | `vite.config.ts:47-57` | `POST /api/settings` 可切到机器上任意含 `workspace/workspace-config.md` 的目录 | 单用户个人机低风险；共享机可跨用户读 |
| m-7 | B | `hub-ui/lib/workspace-reader.ts:122,256` | `/api/workspace` 响应含 `absolutePath`/`rootPath` | 仅本机 |
| m-8 | B | `ui.yml`、`ci.yml` | CI 卫生：`ui.yml` 无 timeout-minutes/concurrency；`ci.yml` push 无 paths；actions 用 tag 未钉 SHA（`ui.yml:19-20`、`ci.yml:24,30,57,61`） | |
| m-9 | B | `install.sh:33-36,47-48` | ①`--workspace` 作末参时二次 `shift` 越界（噪音）；②目标目录「同名、无 .git、无 README.md」时 `rm -rf`（触发条件苛刻） | |
| m-10 | B | 六个安装/启动脚本 | git 模式位均 `100644`：git 克隆用户双击 `hub.command` 会因无执行位失败，文档无 chmod 提示（`install.sh:166` 的 chmod 兜底只有跑过安装器才有） | **对本仓「git 克隆即工作区」形态有实际影响**：用看板走 `bash hub.sh` 或先 `chmod +x` |
| m-11 | B | `hub-ui/tests/api.test.ts:11` | `HUB_ENABLE_WRITE_ACTIONS` 为写接口移除后的死引用（生产代码零引用） | 删掉 |
| m-12 | B | `install.sh:124` | 一键安装用 `requirements.txt`（全 `>=`）而非 `requirements.lock` | 可选 |
| m-13 | C | `hub-ui/README.md:39` vs `app/page.tsx:184,345` | 「没有……复制执行指令」与「研究这只」按钮（复制研究提示词文本）字面相撞 | 改措辞 |
| m-14 | C | `system/managed-files.json:3` | `hub_version=1.0.0` 与 CHANGELOG 1.0.0 节是上游发布线；本仓自打 tag 止于 v0.8.1（上游标签 v0.9.0/v1.0.0 已随 fetch 入库） | 本仓后续自打 tag 需避开版本号空间 |
| m-15 | C | `system/integrations/object-model.md:39` | `linked_research` 示例为研究编号，本仓 H10 写文件路径、H1/H6 为空；hub-ui 匹配走 `linked_entities`，无 UI 断链 | 规则可补「或写研究文件路径」口径 |
| m-16 | C | starter 股票池头句 | 「公司名单和 visual-stock 的 20 家典型公司一致」口径含糊（池内 CN/HK 11 只）【待验证：外部仓库，禁网】 | |
| m-17 | C | `README.md:59`、`INSTALL-FOR-AI.md:5-6,76` | 一键/协议安装 URL 全指上游 main——本仓读者装出的是上游能力面 | |
| m-18 | C | `README.md:24` | 「最近更新」三条 bullet 均上游视角，本仓自分叉变化在 README 零痕迹 | |
| m-19 | C | `AGENTS.md:57` | 上游 `.venv` 句为条件句，本仓无 `.venv` 不触发，与 conda 规则无直接冲突；两者并存无优先级说明 | 可不动 |
| m-20 | C | 上游 CHANGELOG 0.9.0 历史条 | 保留旧仓库名 `ah-value-reversion` URL（现行文档已统一 visual-stock）；URL 有效性【待验证】 | 历史节不改史惯例下无需动 |

## 六、协调者核实与对席位报告的勘正

**逐条回源（全部坐实）**

- A 席 I-1/I-2 用**不同打法**独立变异复现：两调用点一并回退 → 护栏全量 1563 passed / 11 skipped；`## Unreleased` 改名 → 31 passed。还原后 sha 与 HEAD 一致，nonet.log 0 行。
- A 席强项抽核：13 个双侧改动文件 ±行多重集两个方向 12/13 全等（阳性对照：仅上游改过的 `hub-ui/package.json` 上游→合并 0 行）；CHANGELOG 四版本行守恒——O 新增 105 + T 新增 34 + M 独有 5（3 空行 + 合并记录 bullet + `### 改进`）= M 新增 144，保留侧 253 行丢失 0。
- B 席 I-3/I-4 与 m-4~m-12 行号内容逐条对上；lockfile 独立复核 542 包全 `registry.npmjs.org`、integrity 0 缺；hub-ui 生产代码写入面/子进程扫描零命中（阳性对照 `readFile` 命中）；全局 git config 实查两条 insteadOf 规则在册。
- C 席 I-5~I-9 与 Minor 逐条对上；`.hub-state.json` 在主工作区不存在（从未走安装器路径）；本机 `node -v` = v26.13.1（≥22.18）。

**证伪（1 条）**

- **B-M-10「hub.bat 读 `.hub-workspace` 可能因 LF-only 失效」不成立**：上游同提交 `ec8807a` 的 CI run 48049637105 中 `one-click-install (windows-latest)` 通过，步骤「Windows：策略可视化装好、hub.bat 能打开看板并连上工作区」success（`ci.yml:93` 起 `hub.bat`、`:97` 断言 rootPath）。证据面 = GitHub windows-latest 镜像，非消费者实机。

**勘正（3 处）**

- **B-I-4 成本**：席位写「每腿至多 30 分钟」是超时上限；上游 12-08 实跑整腿 ubuntu 26s / macos 28s / windows 100s，每 push 合计约 2.6 runner 分钟。风险面（每 push 联网装并执行上游未固定代码）仍成立，量级比席位表述小。
- **A-M-4「`hub-ui/**` 不在受管清单 = 升级路径缺口」改为设计内、不计**：C 席核实 `install_workspace.py` 的 `DIRECTORY_MAPPINGS` 不含 hub-ui（协调者复核零命中带阳性对照）——看板属于 Hub 源码检出（INSTALL Step 6.5），不随安装落进工作区；本仓形态下看板随 git 更新。
- **C-I-5 行号**：starter 股票池的 token 表述在 `:5`（席位记 `:4`）。

**与协调者派发前线索的交叉比对**

- 独立命中：README 六大/七大与 token 表述（C-I-5/I-6）、`linked_research` 写法（m-15）、pine 文件换行（A-m-2）、CI 触发面（B-I-4）、hub-ui 不在受管清单（A-m-4，经 C 席定为设计内）。
- 线索被席位证成「不成问题」：「AI 一线日报」路由在未装 `tools/ai-signal` 时有优雅降级（`system/skills/ai-signal.md:12`，不会静默失败）；`.venv` 句与 conda 规则无直接冲突（m-19）。
- 席位命中、协调者线索未列：CHANGELOG 顶部结构零锁、配置路径零锁、hub-ui 行情接线不成立、INSTALL Step 2 清单缺口、升级方向警示、安装链供应链、合并提交标题区间记法。

## 七、通过项（核过且成立的声明）

- 入口文档四处字节同源（base/ours/theirs/merged 四状态两两 `cmp`）；35 个路由引用路径全部存在。
- CHANGELOG 重排零丢行；合并记录 bullet 与合并提交正文的每句声明、每个计数对树成立。
- 全仓 262 个 md 的 78 条相对链接 0 断线（带构造断链阳性对照）。
- `--starter` 空目录实装 172 文件、示例落实际工作位置、与源字节一致；安装器 plain 160 文件；两档 `check_workspace.py` 均 `Core Mode result: READY`。
- 测试：护栏全量 1563 passed / 11 skipped / 48 subtests（带本地侧；干净检出 1562/12；非 git 导出 1561/13，差异三项逐一解释）；`ruff` 净；`check_commit_health --base 83fdded --ruff` 14 笔全绿。
- 快进预演：沙箱内 `git merge --ff-only cd53d7b` 成功，134 个新增路径无占用，无幽灵修改，`.bat` 按新属性落 CRLF。
- hub-ui：`tsc`+`vite build` 过、oxlint 0/0、16/16 测试、变异砍守卫被测试抓红。
- `upgrade_workspace.py` 无删除/移动路径，覆盖前逐文件备份到 `workspace/.hub-backups/<ts>/`；以合并树自身为 source 预览三项全 0 → **ff 后不需要跑升级脚本、不需要建 `.hub-state.json`**。

## 八、拍板项

| 编号 | 事项 | 推荐 |
|---|---|---|
| D1 | 合并提交标题勘正（m-1）：仅改提交信息、树与双父不变，提交尚在本地分支（未上 main/origin） | **做**——合入并推送后即永久；改写历史须你点名 |
| D2 | CI `one-click-install` job（I-4）：保留 / 收敛（paths + concurrency）/ 删除 | **收敛**；会在 `ci.yml` 与上游产生分歧，未来合并多一处小冲突 |
| D3 | 合入后修复波范围（I-1、I-2 补测试锁；I-5/I-6/I-8 fork 文档整备；I-9 升级方向警示；m-10 启动方式说明；可选 m-5/m-8/m-11/m-13） | **全修**，拆笔提交；注意 README/INSTALL-FOR-AI 属双侧改动文件，fork 侧再改会增加未来合并冲突面 |
| D4 | I-3 一键安装链供应链（上游设计）：提 issue / 本仓文档加一句「本机不走一键安装」/ 不动 | 本仓文档加一句 + 不使用一键安装；上游修根另议 |
| D5 | I-7 hub-ui 市场页行情接线：标注现状 / 本仓自写 `market-data.json` 适配器 | 先标注；适配器是独立小功能，另立 |
| D6 | 范围外旁证 X1（见第十节）：`build_sandbox.sh` 凭据扫描排除 `[REDACTED]` 占位符 + selfcheck 两端对照 | **做**——否则基线每交易日 +1，真泄漏混进噪音 |
| D7 | 合并口令本身（ff 到 `cd53d7b` 或 D1 勘正后的新 SHA）；是否推送 origin 另听指令 | 等口令 |

## 九、证据索引

- 协调者：`/tmp/coordinator-20261209/`（`coordinator-clues.md`、`task-{A,B,C}.md`、`verify_{A,B,C}.sh`、`verify_symdiff.sh`、`coord_mut.{sh,py}`、`coord_changelog_check.py`、`coord_lockfile_check.py`、`snap_cred_probe.py`）。
- 席位：`/tmp/maxreview-20261209-{A,B,C}/report.md`、`scripts/`、`out/`。
- 上游 CI：`gh run view 48049637105 -R Benboerba620/ai-workspace-hub`（head `ec8807a`，全 job success）。
- `friction-log` 尾部核读：最后修改 2026-12-08 19:55，评审期间（12-09）无 cron 会话留痕。

## 十、范围外旁证（不计合并 findings）

- **X1 写入端脱敏首次生产生效 + 评审基建扫描的完成信号缺陷**：沙箱 `credential_hits_in_overlay` 基线 19（12-07）→ 20（12-09），第 20 个文件是 `data/market/daily/2026-12-08.json`；结构定位（只出路径/主机/参数名/值长度与类别）显示其 2 处命中全在 `payload.degradations[].reason`，值为 `[REDACTED]`（与 `run_archive.py:111 REDACTED_PLACEHOLDER` 逐字相等）——12-07 落地的 I-12 写入端脱敏在生产上首次生效；对照 12-07 快照 1 处为存量原值。**缺陷**：`tools/review-infra/build_sandbox.sh:139` 把 `api_token=[REDACTED]` 也计为命中，EODHD 降级日每个交易日 +1 文件，「归零即完成」到不了零，且会把脱敏成功误读成新泄漏。
- `upstream/market-quotes`（`6119f19`）对本仓预演 9 个冲突——将来风险，非本次合并。

## 十一、处置回填（2026-12-09 用户拍板：D2 删除，其余按建议，D7 等口令）

- **D1 已执行**：合并提交标题勘正——`cd53d7b` amend 为 **`3300c11`**（subject 改「e01a41a..ec8807a，跨 v0.9.0/v1.0.0 两个发布共 13 笔」），双父不变（`83fdded` + `ec8807a`），**树逐字节相同**（diff 0 行），快档逐笔健康检查 14 笔红 0。本报告第四~十节的 `cd53d7b` 引用一律读作 `3300c11`。
- **D2 = 删除**（用户改判，非建议的收敛）：`ci.yml` 的 `one-click-install` job 整段删除，随合入后修复波落笔。时序建议：合入与修复波做完再点名 push——删除笔先于/同于首次 push 落地，则该 job 一次都不会被触发。
- **D3–D6 按建议**：D3 修复波全修（I-1/I-2 补锁、I-5/I-6/I-8 文档整备、I-9 升级方向警示、m-10 启动方式说明；廉价卫生项 m-5/m-8/m-11/m-13 顺带）；D4 本仓文档加一句「不走一键安装」；D5 hub-ui 市场页标注现状；D6 `build_sandbox.sh` 凭据扫描排除 `[REDACTED]` + selfcheck 两端对照。全部为树改动，排在快进合入之后拆笔执行（避免 main 偏离 `83fdded` 破坏 ff）。
- **D7 等口令**：main 仍停 `83fdded`。收到口令后：`git merge --ff-only merge/upstream-v1.0.0`（HEAD=`3300c11`）→ 主检出复验（`check_commit_health.py`、全量 pytest 预期 1563/11、`check_workspace.py`、`workspace_doctor.py`）→ 修复波拆笔（含本报告与 `workspace/review-queue.md` 登记）→ 推送另听指令。

本报告落盘时主检出停在 `83fdded`（=origin/main），工作树仅本文件未跟踪；`workspace/review-queue.md` 为 gitignored 实例文件（`68d9e8b` untrack），处置收账登记只落本地侧 queue（Q-20261209-08），不入库。

合入后用户侧动作（事实性，均未执行）：

1. **不需要**跑升级脚本、**不需要**建 `.hub-state.json`（主工作区从未走安装器路径；以合并树自身为 source 预览三项全 0）。
2. **cron 不需要任何改动**；合入当天首次生产运行前可人工跑一次 `check_setup.py`（读真实 `.env`/`.yaml` 走 `read_user_text` 的第一次生产路径，现有文件均 UTF-8 无 BOM，干跑实证零行为变化）。
3. 合入后在主检出复验：同会话 `python3 system/scripts/check_commit_health.py`、全量 pytest（含本地侧预期 1563 passed / 11 skipped）、`check_workspace.py`、`workspace_doctor.py`。
4. 要用看板：`cd hub-ui && npm ci && npm run build && npm start`（或 `bash hub.sh`），浏览器开 `http://127.0.0.1:3000`；设置页把工作区根指向仓根。市场页在本仓无行情数据（I-7）、信号页无数据（`tools/value-reversion` 未装，按设计给安装说明）。

## 十二、终态回填（2026-12-09 合并口令已执行+修复波落地）

- **D7 已执行，合并实际落地形态=二次合并而非 ff**：收到「继续」口令时 main 已被并行会话推进 2 笔（`7488b1e` TIP 金丝雀接线、`87842a7` FMP 钥匙换新），对 `3300c11` 的 ff-only 不再可行。改为在 `merge/upstream-v1.0.0` 上 `git merge main`：唯一冲突=CHANGELOG（合并记录 bullet 与 TIP bullet 双保留解决），四个自动合并文件双侧俱在复核；合并提交 **`29508bd`**（父 `3300c11` + `87842a7`）→ main `git merge --ff-only` 快进到 `29508bd`。评审对象的树内容完整进入：`3300c11` 树与 `cd53d7b` 逐字节相同（D1 仅改提交信息），故第四~十节 findings 对合入树的适用性不受影响。
- **主检出复验（合入后）**：全量 pytest 1596 passed / 12 skipped（较评审时 1563/11 增量=并行两笔自带测试）、`ruff` 净、`check_workspace.py` READY；`workspace_doctor.py` 198E/316W 定性=合并前既有 fork 惯例差异（对上游新增文件无新增报错），非合并引入。
- **修复波四笔**（均未推送，推送另听指令；每笔 CHANGELOG 条目同笔）：

  | 笔 | SHA | 内容 |
  |---|---|---|
  | 包① | `75f95cf` | CI 收敛：整段删 `one-click-install` job（D2 用户改判删除）；ui.yml 补 concurrency+timeout 15m（m-8 部分） |
  | 包② | `5d22296` | 两处零锁补机械网：I-1 GBK/BOM 配置读取采用锁 9 发；I-2 CHANGELOG 顶部 `## Unreleased` 结构锁；变异红/还原绿 |
  | 包③ | `11fd102` | fork 文档整备：I-5/I-6/I-8/I-9+D4/D5/m-10/m-13（README/INSTALL 六大→七大+masters 行、token 双形态、fork 不走一键安装警示、`bash hub.sh`/chmod 说明、upgrade 方向警示节、hub-ui 行情现状标注） |
  | 包④ | `e098b94` | D6 修根：`build_sandbox.sh` 凭据扫描两段式（`[REDACTED]` 占位符-only 文件不计）+两误判修根（`grep -q`×pipefail 的 SIGPIPE(141)；`grep -c` 零计数 exit 1×`set -e`）+selfcheck 两端对照夹具；变异红/还原绿 |

- **范围外旁证终态（X1 全链闭合）**：写入端脱敏 12-08 生产首次生效（12-08 快照 2 处命中全 `[REDACTED]`）；`run-log.jsonl` 现存 18 行明文=12-08「存量先不动」拍板维持、当晚 18:20 新增 1 行已脱敏；真实工作区按新扫描逻辑=候选 22 → 排除 2 个占位符-only 日快照（12-08/12-09）→ **命中 20**（与 12-07 基线 19+12-08 快照 1 同源构成，无新泄漏）。`credential_hits_in_overlay` 在新口径下不再随脱敏进度虚增，「存量清零即完成」信号恢复可达。
- **遗留待办**：① 推送 origin 另听指令（main 领先 origin/main 21 笔：上游侧 13+合并 2+并行 2+修复波 4）；② hub-ui 市场页行情适配器（I-7 后续独立小功能）已挂 queue 另立；③ I-3 一键安装链供应链、I-7 行情键断裂转上游 issue 两项待用户拍板。
5. **不要**在仓根跑一键 `install.sh`（会联网 clone 未固定的 `ai-signal` 到 `tools/`）；**不要**以外部检出为 `--source` 跑 `upgrade_workspace.py --apply-managed`（I-9）。

## 勘注（2026-12-09 晚 r2 评审，Q-20261209-10；只加勘注不动原文）

- **第八节头部计数（:28）**：自述「0C/9I/22M」的 Minor 数实为 m-1..m-20 共 **20** 条（并条后头部计数未回改；r2 B 席 I-B9 逐行点数）。
- **第十二节复验数（:154）**：「主检出复验 1596 passed / 12 skipped」系合并时点 `29508bd` 的**裸检出**口径+合并时点读数；HEAD（`5077417`）终态=裸检出 1606 passed / 12 skipped、带 gitignored 本地侧的主检出=1607 passed / 11 skipped（差 1 例=`tests/test_check_queue_tables.py:537` 缺 gitignored queue 时 skip）。引用终态计数时以后者为准（r2 B 席 I-B5 勘正）。
- 上轮 finding 点名面差口（I-1 五处调用点只补锁三处+新夹具全 ASCII 致 GBK 腿空转）已随 r2 修复波笔1（`0a8019f`）补齐并变异验证；详见 r2 报告 `docs/superpowers/notes/2026-12-09-max-review-r2.md`。
