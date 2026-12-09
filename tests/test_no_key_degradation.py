from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


class NoKeyDegradationTests(unittest.TestCase):
    def test_macro_fetcher_returns_empty_payload_without_fmp_key(self) -> None:
        env = os.environ.copy()
        # 置空而非 pop：脚本 load_env_file 会从 config/daily-watchlist.env 补回
        # 缺失的 key（dotenv 只跳过 os.environ 已存在的键）。空串既压住文件补回，
        # 又让 main() 走 not-configured 降级分支——与「无可用钥匙」语义等价。
        env["FMP_API_KEY"] = ""
        completed = subprocess.run(
            [sys.executable, "tools/daily-watch/scripts/fetch_macro_data.py"],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["macro"], {})
        self.assertEqual(payload["sentiment"], "Unknown")
        self.assertEqual(payload["meta"]["reason"], "FMP_API_KEY not set")


if __name__ == "__main__":
    unittest.main()
