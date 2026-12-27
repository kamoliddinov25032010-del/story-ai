"""Privacy and security rules."""
import asyncio

import pytest

from app.ai.prompts import reply_prompt
from app.config import ConfigError, Settings
from tests.test_assistant import CUSTOMER, OWNER, YES, ask, setup


def test_card_and_phone_numbers_do_not_reach_the_ai():
    _, user = reply_prompt("Narx: 400 000 so'm", [("customer", "+998 90 123 45 67")],
                           "karta 8600 1234 5678 9012, narx 400 000 000?")
    assert "8600" not in user and "123 45 67" not in user
    assert "400 000 000" in user


def test_owner_can_erase_customer_data(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES])
        await ask(bot, "Narxi qancha?")
        owner = bot.store.owner(OWNER)
        info = owner.info
        assert owner.contacts and bot.store.histories
        await bot.on_button(user, "pv:ask")
        assert owner.contacts  # asking deletes nothing
        await bot.on_button(user, "pv:yes")
        assert not owner.contacts and not bot.store.histories and not bot.store.drafts
        assert not bot._history.get((OWNER, CUSTOMER)) and owner.info == info

    asyncio.run(go())


def test_plain_http_provider_is_refused():
    with pytest.raises(ConfigError):
        Settings(telegram_bot_token="t", text_provider_base_url="http://example.com/v1").validate_bot()
    Settings(telegram_bot_token="t", text_provider_base_url="http://localhost:8000/v1").validate_bot()


def test_secrets_are_not_printed_with_the_settings():
    text = repr(Settings(telegram_bot_token="SECRET1", text_provider_api_key="SECRET2"))
    assert "SECRET" not in text
