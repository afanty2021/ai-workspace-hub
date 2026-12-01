"""日报财报两表的行形状锁（2026-12-01 max 评审 r3 R3-I2）。

`render_earnings_sections` 的空态 / 关闭态行是硬编码字面：首版「本周待披露」空态与
模块关闭态都只写了 4 格，对 5 列表头少一格——GFM 静默补空，2026-11-05 起 19 份
日报复现且写入方零自检。本文件对两表在全部状态（关闭 / 空 / 有数据）下逐行断言
「每行格数 == 表头格数」——写入方自检，不依赖输出目录（output/ 是 gitignored）。
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "tools" / "daily-watch" / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import generate_daily_report as gdr  # noqa: E402

_SAMPLE = [
    {"ticker": "600276.SH", "name": "恒瑞医药", "source": "eastmoney-disclosure",
     "reportTypeName": "2026年 三季报", "reportDate": "2026-09-30",
     "appointDate": "2026-11-20", "actualDate": None, "daysUntil": 15},
    {"ticker": "300476.SZ", "name": "胜宏科技", "source": "eastmoney-disclosure",
     "reportTypeName": "2026年 三季报", "reportDate": "2026-09-30",
     "appointDate": "2026-10-30", "actualDate": "2026-10-29"},
]


def _cells(line: str) -> list[str]:
    return [c for c in line.strip().strip("|").split("|")]


class EarningsTableShapeTests(unittest.TestCase):
    def _assert_tables_rectangular(self, reported: str, upcoming: str) -> None:
        for section in (reported, upcoming):
            lines = section.splitlines()
            header_cells = len(_cells(lines[0]))
            self.assertGreaterEqual(len(lines), 3, "表至少有表头 / 分隔行 / 一行体")
            for line in lines[1:]:
                self.assertEqual(len(_cells(line)), header_cells, f"行宽 ≠ 表头：{line!r}")

    def test_disabled_module_rows_match_header(self) -> None:
        self._assert_tables_rectangular(*gdr.render_earnings_sections([], False))

    def test_empty_state_rows_match_header(self) -> None:
        self._assert_tables_rectangular(*gdr.render_earnings_sections([], True, {"state": "ok"}))

    def test_populated_rows_match_header(self) -> None:
        reported, upcoming = gdr.render_earnings_sections(_SAMPLE, True, {"state": "ok"})
        self._assert_tables_rectangular(reported, upcoming)
        self.assertIn("恒瑞医药", upcoming)
        self.assertIn("胜宏科技", reported)

    def test_empty_state_upcoming_row_has_five_cells(self) -> None:
        # 首版缺陷字面：`| 暂无 | N/A | N/A | N/A |`（4 格）
        _, upcoming = gdr.render_earnings_sections([], True, {"state": "ok"})
        empty_row = [ln for ln in upcoming.splitlines() if "暂无" in ln][0]
        self.assertEqual(len(_cells(empty_row)), 5)
        self.assertIn("暂无", _cells(empty_row)[0])


if __name__ == "__main__":
    unittest.main()
