"""Windows 用户用记事本改股票池和配置时，文件可能是 GBK、UTF-16 或带 BOM 的 UTF-8。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools/daily-watch/scripts"))

from fetch_market_data import load_config as fetch_load_config  # noqa: E402
from fetch_market_data import load_env_file as fetch_load_env_file  # noqa: E402
from fetch_market_data import parse_watchlist  # noqa: E402
from generate_daily_report import load_env_file as report_load_env_file  # noqa: E402
from workspace_paths import read_user_text  # noqa: E402

STARTER = (
    Path(__file__).resolve().parents[1]
    / "tools/daily-watch/config-examples/daily-watchlist.watchlist.starter.md"
)

CONFIG_YAML = 'daily-watch:\n  trade_date: "2026-12-09"\n'
ENV_KEY = "HUB_TEST_ENCODING_KEY"
ENV_TEXT = f"{ENV_KEY}=abc123\n"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "gb18030"])
def test_watchlist_reads_in_common_windows_encodings(tmp_path: Path, encoding: str) -> None:
    target = tmp_path / "watchlist.md"
    target.write_bytes(STARTER.read_text(encoding="utf-8").encode(encoding))
    rows = parse_watchlist(target)
    assert len(rows) == 17
    catl = next(row for row in rows if row["ticker"] == "300750.SZ")
    assert catl["name"] == "宁德时代"
    assert catl["hypothesis"] == "H0"


def test_unreadable_file_gives_chinese_hint(tmp_path: Path) -> None:
    target = tmp_path / "bad.yaml"
    target.write_bytes(b"\x81\xff\xfe\x00bad")
    with pytest.raises(ValueError, match="UTF-8"):
        read_user_text(target)


# ---------------------------------------------------------------------------
# 12-09 评审 I-1：`read_user_text` 在配置/env 装载路径上的采用锁。
# 函数本身与股票池路径（parse_watchlist）已有测试锁死，但 load_config /
# load_env_file 三个调用点的采用此前零锁——变异回退成 UTF-8 硬编码读取时
# 全量 pytest 照样全绿，GBK 配置会在生产 cron 上直接崩 fetch main。
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "gb18030"])
def test_fetch_load_config_reads_common_windows_encodings(
    tmp_path: Path, encoding: str
) -> None:
    target = tmp_path / "daily-watchlist.yaml"
    target.write_bytes(CONFIG_YAML.encode(encoding))
    data = fetch_load_config(target)
    assert data["daily-watch"]["trade_date"] == "2026-12-09"


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "gb18030"])
def test_report_load_env_file_reads_common_windows_encodings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, encoding: str
) -> None:
    # 预置同名 env 为哨兵：load_env_file 见 key 已在 environ 就不改写，
    # 断言 os.environ 仍是哨兵即「函数没有污染进程环境」。
    monkeypatch.setenv(ENV_KEY, "sentinel")
    target = tmp_path / "keys.env"
    target.write_bytes(ENV_TEXT.encode(encoding))
    values = report_load_env_file(target)
    assert values[ENV_KEY] == "abc123"
    assert os.environ[ENV_KEY] == "sentinel"


def test_fetch_load_env_file_reads_gbk_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_KEY, "sentinel")
    target = tmp_path / "keys.env"
    target.write_bytes(ENV_TEXT.encode("gb18030"))
    fetch_load_env_file(target)  # GBK .env 不得抛 UnicodeDecodeError
    assert os.environ[ENV_KEY] == "sentinel"
