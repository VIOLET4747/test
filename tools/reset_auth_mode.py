#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把平台 JWT 鉴权恢复为默认的弱密钥模式（教学用）。

用法：
    python tools/reset_auth_mode.py

等价于把 data/auth.json 写成 {"vuln": true}。鉴权模式是每次请求实时读取的，
不需要重启服务；但密钥变化后旧 token 会立即失效，需要重新登录。
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_PATH = ROOT / "data" / "auth.json"


def main():
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps({"vuln": True}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("已恢复弱密钥模式：%s" % STATE_PATH)
    print("无需重启服务；已签发的旧 token 会失效，请重新登录门户或控制台。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
