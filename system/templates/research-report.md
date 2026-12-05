---
id: RYYYYMMDD-01
type: research
title: 研究主题
date: YYYY-MM-DD
status: draft
mode: 收敛
linked_hypotheses: []
linked_entities: []
preflight_id:
knowledge_used: []
wiki_pages_loaded: []
tags: []
---

# 研究主题

## 研究问题与范围

## 本地知识加载

- Preflight 回执：
- 命中的 Rule / Pattern / Exploration：
- 相关 Entity / Concept / Source：
- 过期、弱化或潜在冲突提示：

## 核心结论

## 关键证据

> 单季/环比纪律（2026-11-11 硬规则，金辰案+源杰案两案触发）：凡报告引用单季值或环比增速，**必须脚本化差分累计值后引用**（tushare income / gpcw），禁止手算、禁止单季值与累计值直接相除；扣非与归母环比分开列（一次性投资收益会使归母环比失真）。小基数例外（金辰案根因）：单季利润千万级的票，gpcw/tushare 两位小数（亿）累计值精度不足——±0.005 亿舍入即可翻转同比方向（金辰案推算 -5.7% vs 公告原文 +1.21%，方向翻转），脚本化也救不了，必须回源公告原文精确值或第三方精确单季接口。

> 区间与窗口读数纪律（2026-12-05 硬规则，北方华创/中微两案触发）：凡报告引用 YTD、「52 周高/低」「N 日前高点」等价格区间读数，**一律回源 `python3 tools/daily-watch/scripts/price_windows.py <ticker>` 输出并带基准日**——YTD 基准=上一自然年最后一个交易日收盘；「52 周」=日历 365 天窗，不是末 250/252 根 bar。估值表「N 年窗」分位一律回源 `python3 tools/daily-watch/scripts/valuation_percentile.py <ticker>`（滚动 N 年窗，窗起点与 bar 数随读数落纸；daily_basic 全史缓存落 `data/market/valuation/<ticker>.csv`），禁止临场自定「自 N 年前年初起」式窗口。

## 反方证据 / 风险

## 估值与预期差

## 待验证问题

## 下一步

Wiki check: 必须引用本次 Research Preflight 的扫描数量、命中数量和回执路径。

<!-- 文件说明：带稳定研究 ID 和关联字段的研究报告模板。 -->
