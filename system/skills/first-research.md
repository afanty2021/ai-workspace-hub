# First Research（首次研究引导）

> 第一次真实股票研究既产出结论，也建立用户的研究偏好 v0.1。不要先让用户设计模板。

## 触发

用户第一次研究公司，或说“同时建立我的研究方法 / 研究偏好”。若 `workspace/research-profile.md` 的版本为“未建立”，普通公司研究也进入本流程。

## 流程

1. 一次只确认一个关键问题：`为什么现在研究这家公司，最终想支持什么决定？`
2. 建立简短 research brief：分配稳定研究 ID（`RYYYYMMDD-NN`），记录研究对象、决策背景、时间范围、2-4 个可验证问题。
3. 读取 `workspace/research-profile.md` 和已有假设；用 research brief 的关键词和研究 ID 运行 `research_preflight.py --record`，打开命中的 Rule / Pattern / Exploration 与相关 Entity / Concept / Source 后，再按 `system/skills/research.md` 补充外部证据。
4. 报告必须回答：核心驱动、市场预期、反方证据、估值或预期差、什么会改变判断、未来跟踪什么。
5. 和用户讨论报告。优先记录用户的删改、追问和反驳，不用问一套调查问卷。
6. 研究收口时执行 `system/skills/research-closeout.md`。
7. 把本次体现出的偏好先写入 `workspace/research-profile.md` 的“本轮观察”。用户明确表达过的偏好可确认进入 v0.1；其余候选项写入“待确认调整”和 `workspace/review-queue.md`，不能替用户确认。研究次数加 1。

## 约束

- 一次研究只生成暂定偏好，不称为固定模板。
- 至少 3 次真实研究后，才建议把反复出现的偏好固化成模板。
- 用户没有表达的偏好不得代填为“已确认”。
- 研究报告按 `system/templates/research-report.md` 写入稳定 `id`，后续假设和证据只用 ID 关联，不依赖标题猜测。
- 区间读数与估值窗口读数回源（2026-12-05 max 评审 I-4/I-5/I-12 修根，与 `system/skills/research.md` 同纪律）：价格区间（YTD/52 周/N 日前高点）走 `python3 tools/daily-watch/scripts/price_windows.py <ticker>`，估值「N 年窗」分位走 `python3 tools/daily-watch/scripts/valuation_percentile.py <ticker>`（缓存陈旧/缺失时的生产与回补一律走 `build_valuation_cache.py` 在册唯一写端，禁止临场另起脚本直写缓存），都带基准日/窗起点转引，禁止临场手算或自定窗口口径。
- 复权口径（2026-12-07 max 评审 I-3 修根，与 `system/skills/research.md` 同纪律）：`price_windows.py` 出不复权价（JSON `adjust="none"`）；窗内含除权除息日时一律改用复权序列（tushare `daily` × `adj_factor` 自算并注因子与除息日期），不得与在案 qfq 读数并列混引——首案中微 688012：不复权 +40.27% vs qfq 真值 +63.55%（171.82@2025-12-04）。
- 派生指标同口径（2026-12-05 硬规则，与 `system/skills/research.md` 及模板「关键证据」同纪律）：由披露数加减除得出的派生数，相加减的两个数、相除的分子与分母必须同口径同期；以报表科目代理披露口径时先核两口径在基期是否相等，不等的禁止跨口径相减、只给区间并标「代理上界/下界」；披露了单季值/同口径值的直接用披露值。
- 研报与新闻转引（2026-12-05 硬规则，同上）：卖方盈利预测/目标价/订单金额带机构+研报日期，落笔前核该机构最新一版；同一机构不同报告的数字分列出处；定位不到原报告/公告的金额标「二手·未回源」，不进入「多口径咬合」论证。
