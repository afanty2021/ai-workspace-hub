"""冻结插件金丝雀伴生模块：白名单之外的普通模块，用 from-import 绑定读时钟。

test_freeze_canary.py f 项的探针——_freeze_date_plugin 全局一致版必须连这种
模块的 date 绑定也替换掉（白名单版会漏，造出「测试侧冻结、脚本侧真钟」的不一致）。
"""
from __future__ import annotations

from datetime import date


def today():
    return date.today()
