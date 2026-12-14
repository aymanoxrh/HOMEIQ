from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import time


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).decode("ascii").rstrip("=")


def _b64decode(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def credentials_match(
    username: str, password: str, owner_user: str, owner_pass: str
) -> bool:
    if not owner_user or not owner_pass:
        return False
    return secrets.compare_digest(username, owner_user) and secrets.compare_digest(
        password, owner_pass
    )


def create_session_token(username: str, secret: str, hours: int) -> str:
    expiry = int(time.time()) + max(1, hours) * 3600
    payload = f"{_b64encode(username.encode('utf-8'))}.{expiry}"
    signature = hmac.new(
        secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256
    ).digest()
    return f"{payload}.{_b64encode(signature)}"


def verify_session_token(token: str | None, secret: str, owner_user: str) -> bool:
    if not token:
        return False
    try:
        encoded_user, expiry_text, supplied_signature = token.split(".", 2)
        payload = f"{encoded_user}.{expiry_text}"
        expected = hmac.new(
            secret.encode("utf-8"), payload.encode("ascii"), hashlib.sha256
        ).digest()
        if not hmac.compare_digest(_b64decode(supplied_signature), expected):
            return False
        if int(expiry_text) < int(time.time()):
            return False
        username = _b64decode(encoded_user).decode("utf-8")
        return secrets.compare_digest(username, owner_user)
    except Exception:
        return False
