"""Verification of Telegram Mini App `initData`.

Algorithm (https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app):
  secret_key = HMAC_SHA256(key="WebAppData", msg=bot_token)
  expected   = HMAC_SHA256(key=secret_key, msg=data_check_string).hex()
where data_check_string is every received field except `hash`, as `key=value`
lines sorted alphabetically and joined by "\n".

Stdlib only, so it is easy to audit and test.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl

from app.errors import Unauthorized


@dataclass(frozen=True)
class TelegramUser:
    id: int
    first_name: str
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None


def verify_init_data(
    init_data: str,
    bot_token: str,
    max_age_seconds: int = 3600,
    now: float | None = None,
) -> TelegramUser:
    if not init_data or not bot_token or len(init_data) > 4096:
        raise Unauthorized("Invalid Telegram login data.")

    try:
        pairs = parse_qsl(init_data, keep_blank_values=True, strict_parsing=True)
    except ValueError:
        raise Unauthorized("Invalid Telegram login data.") from None

    fields = dict(pairs)
    if len(fields) != len(pairs):  # duplicate keys are never legitimate
        raise Unauthorized("Invalid Telegram login data.")

    received_hash = fields.pop("hash", None)
    if not received_hash:
        raise Unauthorized("Invalid Telegram login data.")

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(expected, received_hash):
        raise Unauthorized("Invalid Telegram login data.")

    try:
        auth_date = int(fields["auth_date"])
    except (KeyError, ValueError):
        raise Unauthorized("Invalid Telegram login data.") from None

    current = time.time() if now is None else now
    if auth_date > current + 60 or current - auth_date > max_age_seconds:
        raise Unauthorized("Login data has expired. Please reopen the app.")

    try:
        user = json.loads(fields["user"])
        return TelegramUser(
            id=int(user["id"]),
            first_name=str(user.get("first_name", "")),
            last_name=user.get("last_name"),
            username=user.get("username"),
            language_code=user.get("language_code"),
        )
    except (KeyError, ValueError, TypeError):
        raise Unauthorized("Invalid Telegram login data.") from None
