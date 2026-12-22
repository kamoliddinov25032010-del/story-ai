import time

import pytest

from app.config import ConfigError, Settings
from app.errors import RateLimited, Unauthorized
from app.security.rate_limit import RateLimiter
from app.security.session import issue_token, verify_token
from app.security.telegram_auth import verify_init_data
from tests.conftest import BOT_TOKEN, SECRET, make_init_data

USER = {"id": 42, "first_name": "Ali", "username": "ali", "language_code": "uz"}


# ---------------------------------------------------------- Telegram initData
def test_valid_init_data_returns_user():
    user = verify_init_data(make_init_data(USER), BOT_TOKEN)
    assert user.id == 42 and user.username == "ali"


def test_tampered_user_id_is_rejected():
    with pytest.raises(Unauthorized):
        verify_init_data(make_init_data(USER, tamper=True), BOT_TOKEN)


def test_wrong_bot_token_is_rejected():
    with pytest.raises(Unauthorized):
        verify_init_data(make_init_data(USER, bot_token="999:other"), BOT_TOKEN)


def test_expired_init_data_is_rejected():
    old = int(time.time()) - 7200
    with pytest.raises(Unauthorized):
        verify_init_data(make_init_data(USER, auth_date=old), BOT_TOKEN, max_age_seconds=3600)


def test_future_dated_init_data_is_rejected():
    with pytest.raises(Unauthorized):
        verify_init_data(make_init_data(USER, auth_date=int(time.time()) + 3600), BOT_TOKEN)


@pytest.mark.parametrize("garbage", ["", "hash=abc", "a=b", "user=%7B%7D&hash=zz", "x" * 5000])
def test_garbage_init_data_is_rejected(garbage):
    with pytest.raises(Unauthorized):
        verify_init_data(garbage, BOT_TOKEN)


def test_missing_hash_is_rejected():
    data = make_init_data(USER)
    without_hash = "&".join(p for p in data.split("&") if not p.startswith("hash="))
    with pytest.raises(Unauthorized):
        verify_init_data(without_hash, BOT_TOKEN)


# ------------------------------------------------------------ session tokens
def test_session_roundtrip():
    token = issue_token(42, SECRET, 60)
    assert verify_token(token, SECRET) == 42


def test_session_wrong_secret_rejected():
    with pytest.raises(Unauthorized):
        verify_token(issue_token(42, SECRET, 60), "x" * 48)


def test_session_expired_rejected():
    token = issue_token(42, SECRET, 60, now=1000)
    with pytest.raises(Unauthorized):
        verify_token(token, SECRET, now=1061)


def test_session_payload_tampering_rejected():
    payload, sig = issue_token(42, SECRET, 60).split(".")
    forged = issue_token(1, "y" * 48, 60).split(".")[0]  # payload for another user, same old signature
    with pytest.raises(Unauthorized):
        verify_token(f"{forged}.{sig}", SECRET)


@pytest.mark.parametrize("bad", ["", "abc", "a.b", "...", "e30.e30"])
def test_session_garbage_rejected(bad):
    with pytest.raises(Unauthorized):
        verify_token(bad, SECRET)


# -------------------------------------------------------------- rate limiting
def test_rate_limit_blocks_then_recovers():
    now = [0.0]
    rl = RateLimiter(limit=3, window_seconds=60, clock=lambda: now[0])
    for _ in range(3):
        rl.hit("k")
    with pytest.raises(RateLimited) as exc:
        rl.hit("k")
    assert exc.value.retry_after >= 1
    now[0] = 61
    rl.hit("k")  # window slid, allowed again


def test_rate_limit_is_per_key():
    rl = RateLimiter(limit=1, window_seconds=60)
    rl.hit("a")
    rl.hit("b")
    with pytest.raises(RateLimited):
        rl.hit("a")


# --------------------------------------------------------------------- config
def test_config_requires_secrets():
    with pytest.raises(ConfigError):
        Settings().validate()


def test_config_rejects_non_numeric_admin_ids():
    with pytest.raises(ConfigError):
        Settings.from_env({"ADMIN_TELEGRAM_IDS": "12,abc"})


def test_config_parses_admin_ids():
    assert Settings.from_env({"ADMIN_TELEGRAM_IDS": "12, 34"}).admin_telegram_ids == {12, 34}
