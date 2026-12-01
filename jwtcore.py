#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""极简 JWT（HS256）实现，只使用标准库。

项目不引入第三方依赖，因此这里手写签发与校验逻辑，方便逐行阅读：

    token = header.payload.signature
    signature = HMAC-SHA256(secret, base64url(header) + "." + base64url(payload))

注意：本文件只提供机制，不决定策略。是否使用弱密钥、是否校验 exp/iss/scope，
由调用方（portal.py）根据当前鉴权模式决定。
"""

import base64
import hashlib
import hmac
import json
import time


class JWTError(Exception):
    """token 解析或校验失败。"""


def b64url_encode(raw):
    """bytes -> base64url（去掉填充）。"""
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def b64url_decode(text):
    """base64url -> bytes，自动补齐填充。"""
    if not isinstance(text, str):
        raise JWTError("字段类型错误")
    padding = "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(text + padding)
    except (ValueError, TypeError) as exc:
        raise JWTError("Base64 解码失败") from exc


def _json_segment(segment):
    try:
        data = json.loads(b64url_decode(segment).decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise JWTError("JSON 解析失败") from exc
    if not isinstance(data, dict):
        raise JWTError("字段结构错误")
    return data


def encode(payload, secret, header=None):
    """签发 token。默认 HS256。"""
    if not isinstance(payload, dict):
        raise JWTError("payload 必须是字典")
    header = dict(header or {})
    header.setdefault("alg", "HS256")
    header.setdefault("typ", "JWT")

    segments = [
        b64url_encode(json.dumps(header, separators=(",", ":"), sort_keys=True).encode("utf-8")),
        b64url_encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")),
    ]
    signing_input = ".".join(segments).encode("ascii")
    signature = hmac.new(str(secret).encode("utf-8"), signing_input, hashlib.sha256).digest()
    segments.append(b64url_encode(signature))
    return ".".join(segments)


def decode(token, secret, *, verify_exp=True, issuer=None, allowed_algorithms=("HS256",)):
    """校验并解析 token，返回 (header, payload)。

    任何失败都会抛出 JWTError，调用方不应吞掉具体原因后继续放行。
    """
    if not token or token.count(".") != 2:
        raise JWTError("token 结构错误")

    header_segment, payload_segment, signature_segment = token.split(".")
    header = _json_segment(header_segment)

    # 只接受白名单算法，避免 alg=none / 算法混淆。
    if header.get("alg") not in allowed_algorithms:
        raise JWTError("不支持的签名算法")

    signing_input = ("%s.%s" % (header_segment, payload_segment)).encode("ascii")
    expected = hmac.new(str(secret).encode("utf-8"), signing_input, hashlib.sha256).digest()
    if not hmac.compare_digest(expected, b64url_decode(signature_segment)):
        raise JWTError("签名校验失败")

    payload = _json_segment(payload_segment)

    if issuer is not None and payload.get("iss") != issuer:
        raise JWTError("签发者不匹配")

    if verify_exp:
        exp = payload.get("exp")
        if not isinstance(exp, (int, float)):
            raise JWTError("缺少有效期")
        if float(exp) < time.time():
            raise JWTError("token 已过期")

    return header, payload
