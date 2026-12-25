import asyncio
import json

from app.ai.providers import ProviderError
from app.ai.service import AIService
from app.bot.assistant import Assistant
from app.bot.store import AssistantStore
from app.bot.texts import t
from app.config import Settings
from app.container import build_services
from app.security.telegram_auth import TelegramUser
from tests.test_ai import Scripted

OWNER, CUSTOMER = 7, 99
INFO = "English course costs 400 000 UZS a month. Address: Chilonzor."
YES = json.dumps({"can_answer": True, "reply": "400 000"})
NO = json.dumps({"can_answer": False, "reply": ""})


async def setup(tmp_path, replies, mode="draft"):
    settings = Settings(telegram_bot_token="1:x", data_file=str(tmp_path / "s.json"))
    services = build_services(settings, ai=AIService([Scripted("p", list(replies))]), persist=True)
    bot = Assistant(services, settings, AssistantStore(str(tmp_path / "a.json")))
    await bot.on_connection(TelegramUser(id=OWNER, first_name="A", language_code="uz"), "c1", True, True)
    user = await services.users.get_by_telegram_id(OWNER)
    await bot.on_text(user, "/info")
    await bot.on_text(user, INFO)
    bot.store.owner(OWNER).mode = mode
    return bot, user


def ask(bot, text="narxi?", sender=CUSTOMER, **kw):
    return bot.on_customer_message("c1", CUSTOMER, sender, "Vali", text, **kw)


async def used(bot, user):
    return (await bot.services.usage.snapshot(user.id))["features"]["reply"]["used"]


def test_draft_is_sent_only_after_owner_approves(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES])
        [draft] = await ask(bot)
        assert draft.chat_id == OWNER and not draft.connection_id
        data = draft.buttons[0][0][1]
        stranger = await bot.services.users.upsert_from_telegram(TelegramUser(id=5, first_name="x"))
        assert all(not o.connection_id for o in await bot.on_button(stranger, data))
        sent = (await bot.on_button(user, data))[0]
        assert (sent.chat_id, sent.connection_id, sent.text) == (CUSTOMER, "c1", "400 000")
        assert (await bot.on_button(user, data))[0].text == t("uz", "expired")

    asyncio.run(go())


def test_auto_reply_unknown_question_and_off(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES, NO], mode="auto")
        [out] = await ask(bot)
        assert out.connection_id == "c1"
        [out] = await ask(bot, "chegirma bormi?")
        assert out.chat_id == OWNER and "chegirma" in out.text
        bot.store.owner(OWNER).mode = "off"
        assert await ask(bot) == []

    asyncio.run(go())


def test_owner_reply_pauses_and_bot_messages_are_ignored(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES], mode="auto")
        assert await ask(bot, "men javob berdim", sender=OWNER, by_bot=True) == []
        assert await ask(bot, "o'zim javob beraman", sender=OWNER) == []
        assert await ask(bot) == [] and await used(bot, user) == 0

    asyncio.run(go())


def test_only_latest_of_quick_messages_is_answered(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES], mode="auto")
        first, second = await asyncio.gather(ask(bot, "salom", delay=0.02), ask(bot, "narxi?", delay=0.02))
        assert first == [] and len(second) == 1 and await used(bot, user) == 1

    asyncio.run(go())


def test_failure_refunds_and_quota_notifies_once(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [ProviderError("x")])
        outs = await ask(bot)
        # the owner gets the customer's question and the one-time AI notice; nothing is silently dropped
        assert [o.text for o in outs][1:] == [t("uz", "ai_down")] and await used(bot, user) == 0
        assert outs[0].text == t("uz", "needs_you", who="Vali", message="narxi?")
        for _ in range(30):
            await bot.services.usage.consume(user.id, "reply")
        second = await ask(bot)
        assert [o.text for o in second][1:] == [t("uz", "quota")]
        third = await ask(bot)
        assert len(third) == 1 and third[0].text.startswith(t("uz", "needs_you", who="Vali", message="")[:5])
        assert len(bot.store.owner(OWNER).questions) == 3

    asyncio.run(go())


def test_premium_is_granted_once_and_persists(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        await bot.grant_premium(user, "charge1")
        until = (await bot.services.usage._plans.get_active_subscription(user.id)).expires_at
        await bot.grant_premium(user, "charge1")
        assert (await bot.services.usage._plans.get_active_subscription(user.id)).expires_at == until
        bot.save()
        again = build_services(bot.settings, persist=True)
        assert await again.usage.plan_for(user.id) == "pro"
        stored = AssistantStore(str(tmp_path / "a.json"))
        assert stored.owner(OWNER).info == INFO and "charge1" in stored.payments

    asyncio.run(go())
