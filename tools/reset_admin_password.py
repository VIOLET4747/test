#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重置站点控制台管理员密码。

用法：
    python tools/reset_admin_password.py

脚本会提示输入两次新密码，并把 PBKDF2 哈希写入 config/admin.json。
不会在磁盘上保存明文密码。
"""

import getpass
import hashlib
import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "admin.json"


def main():
    print("重置站点控制台管理员密码")
    password = getpass.getpass("新密码: ")
    if len(password) < 8:
        print("密码太短，至少需要 8 个字符。")
        return 1
    confirm = getpass.getpass("再次输入: ")
    if password != confirm:
        print("两次输入不一致。")
        return 1

    username = "admin"
    if CONFIG_PATH.exists():
        try:
            current = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            username = current.get("username", username)
        except (ValueError, OSError):
            pass

    salt = secrets.token_bytes(16)
    iterations = 310000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    config = {
        "username": username,
        "algorithm": "pbkdf2_sha256",
        "iterations": iterations,
        "salt": salt.hex(),
        "password_hash": digest.hex(),
    }

    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("密码已更新。请重启服务后生效。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
