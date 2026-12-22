"""Short-lived signed session tokens issued after initData verification.

Format: base64url(json payload) + "." + base64url(HMAC_SHA256(secret, payload_b64)).
The payload only carries the Telegram user id and expiry. Roles (admin) and
subscription status are NEVER stored in the token; they are looked up on the
server for each request, so a leaked or old token cannot grant privileges.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from app.errors import Unauthorized


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _sign(secret: str, payload_b64: str) -> str:
    return _b64(hmac.new(secret.encode(), payload_b64.encode(), hashlib.sha256).digest())


def issue_token(telegram_id: int, secret: str, ttl_seconds: int, now: float | None = None) -> str:
    issued = int(time.time() if now is None else now)
    payload = _b64(json.dumps({"sub": telegram_id, "iat": issued, "exp": issued + ttl_seconds}, separators=(",", ":")).encode())
    return f"{payload}.{_sign(secret, payload)}"


def verify_token(token: str, secret: str, now: float | None = None) -> int:
    """Return the Telegram user id, or raise Unauthorized."""
    try:
        payload_b64, signature = token.split(".", 1)
    except ValueError:
        raise Unauthorized() from None

    if not hmac.compare_digest(_sign(secret, payload_b64), signature):
        raise Unauthorized()

    try:
        payload = json.loads(_unb64(payload_b64))
        subject, expires = int(payload["sub"]), int(payload["exp"])
    except (ValueError, KeyError, TypeError):
        raise Unauthorized() from None

    if (time.time() if now is None else now) >= expires:
        raise Unauthorized("Session expired. Please reopen the app.")
    return subject
