"""Check the signed initData string Telegram passes to a Mini App.

The algorithm is Telegram's: the secret key is HMAC-SHA256("WebAppData", bot token),
and the hash is HMAC-SHA256(secret, "key=value" lines sorted by key, without "hash").
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl

MAX_AGE_SECONDS = 24 * 3600


class AuthError(Exception):
    pass


def verify_init_data(init_data: str, bot_token: str, now: float | None = None,
                     max_age: int = MAX_AGE_SECONDS) -> int:
    """Return the Telegram user id of a valid, fresh initData string, or raise AuthError."""
    if not bot_token:
        raise AuthError("Bot tokeni sozlanmagan")
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received = pairs.pop("hash", "")
    if not received:
        raise AuthError("Imzo yo'q")
    check = "\n".join(f"{key}={pairs[key]}" for key in sorted(pairs))
    secret = hmac.new(b"WebAppData", bot_token.encode("utf-8"), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), received.encode()):  # str form rejects non-ASCII with TypeError
        raise AuthError("Imzo noto'g'ri")
    try:
        auth_date = int(pairs.get("auth_date", ""))
    except ValueError:
        raise AuthError("Sana noto'g'ri")
    current = time.time() if now is None else now
    if current - auth_date > max_age or auth_date > current + 60:
        raise AuthError("Sessiya eskirgan. Ilovani qayta oching")
    try:
        user = json.loads(pairs.get("user", ""))
    except json.JSONDecodeError:
        raise AuthError("Foydalanuvchi ma'lumoti noto'g'ri")
    user_id = user.get("id") if isinstance(user, dict) else None
    if not isinstance(user_id, int) or isinstance(user_id, bool):
        raise AuthError("Foydalanuvchi ma'lumoti noto'g'ri")
    return user_id
