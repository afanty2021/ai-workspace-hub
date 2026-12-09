"""凭据查询串掩码——单一实现（12-09 评审 r2 m3 三份同构合一）。

requests 异常字符串会内嵌完整请求 URL（apikey=/api_token=/token= 明文钥匙）；
任何落 stderr/stdout/JSON 的异常文本先过 ``sanitize_secrets``。历史上
fetch_market_data / fetch_macro_data / check_setup 各有一份同构正则、互不锁，
本模块自此是唯一权威版本——新脱敏需求一律 import 这里，不再复制正则。
"""

from __future__ import annotations

import re

SECRET_QUERY_PARAMS = ("apikey=", "api_token=", "token=")


def sanitize_secrets(text: object) -> str:
    """掩掉查询串里的凭据值（apikey=/api_token=/token= → ***），其余原样保留。"""
    out = str(text)
    for param in SECRET_QUERY_PARAMS:
        out = re.sub(rf"{param}[^&\s\"']+", f"{param}***", out)
    return out
