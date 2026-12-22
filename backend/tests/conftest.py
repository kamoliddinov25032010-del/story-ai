import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest

from app.config import Settings

BOT_TOKEN = "123456:TEST-TOKEN-not-real"
SECRET = "s" * 48


def make_init_data(user: dict, bot_token: str = BOT_TOKEN, auth_date: int | None = None, tamper: bool = False) -> str:
    """Build a correctly signed initData string, the way Telegram does."""
    fields = {
        "auth_date": str(int(time.time()) if auth_date is None else auth_date),
        "query_id": "AAH-test",
        "user": json.dumps(user, separators=(",", ":")),
    }
    dcs = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, dcs.encode(), hashlib.sha256).hexdigest()
    if tamper:
        fields["user"] = json.dumps({**user, "id": 999999}, separators=(",", ":"))
    return urlencode(fields)


@pytest.fixture
def settings():
    return Settings(
        telegram_bot_token=BOT_TOKEN,
        session_secret=SECRET,
        admin_telegram_ids=frozenset({111}),
        auth_rate_limit_per_minute=5,
        rate_limit_per_minute=1000,
    )
