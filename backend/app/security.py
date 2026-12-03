from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from .config import settings


SCRYPT_N = 2**14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_DKLEN = 32


class TokenError(ValueError):
    """Raised when a token is malformed, expired, or has an invalid signature."""


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(value + padding)


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        dklen=SCRYPT_DKLEN,
    )
    return (
        f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}"
        f"${_b64encode(salt)}${_b64encode(digest)}"
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        algorithm, n, r, p, salt_encoded, expected_encoded = encoded_hash.split("$")
        if algorithm != "scrypt":
            return False
        salt = _b64decode(salt_encoded)
        expected = _b64decode(expected_encoded)
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=int(n),
            r=int(r),
            p=int(p),
            dklen=len(expected),
        )
    except (TypeError, ValueError):
        return False
    return hmac.compare_digest(actual, expected)


def create_access_token(*, user_id: int, role: str) -> str:
    now = int(time.time())
    header = {"alg": "HS256", "typ": "JWT"}
    payload = {
        "sub": str(user_id),
        "role": role,
        "iat": now,
        "exp": now + settings.access_token_expire_minutes * 60,
    }
    header_part = _b64encode(
        json.dumps(header, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    payload_part = _b64encode(
        json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    )
    signing_input = f"{header_part}.{payload_part}".encode("ascii")
    signature = hmac.new(
        settings.jwt_secret.encode("utf-8"),
        signing_input,
        hashlib.sha256,
    ).digest()
    return f"{header_part}.{payload_part}.{_b64encode(signature)}"


def decode_access_token(token: str) -> dict[str, Any]:
    try:
        header_part, payload_part, signature_part = token.split(".")
        signer = hmac.new(
            settings.jwt_secret.encode("utf-8"),
            f"{header_part}.{payload_part}".encode("ascii"),
            hashlib.sha256,
        )
        if not hmac.compare_digest(
            signer.digest(),
            _b64decode(signature_part),
        ):
            raise TokenError("登录令牌签名无效")
        header = json.loads(_b64decode(header_part))
        payload = json.loads(_b64decode(payload_part))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise TokenError("登录令牌格式无效") from exc

    if header.get("alg") != "HS256" or header.get("typ") != "JWT":
        raise TokenError("登录令牌格式无效")
    if not isinstance(payload.get("sub"), str):
        raise TokenError("登录令牌缺少用户信息")
    if not isinstance(payload.get("exp"), int) or payload["exp"] <= int(time.time()):
        raise TokenError("登录已过期，请重新登录")
    return payload
