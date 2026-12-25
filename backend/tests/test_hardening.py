"""Regression tests for the bot hardening: reply checks, customer limits, refunds, persistence."""
import asyncio
import json
from datetime import datetime, timedelta, timezone

from app.ai.service import AIService
from app.bot.assistant import CUSTOMER_HOURLY_LIMIT, Assistant
from app.bot.store import AssistantStore
from app.config import Settings
from app.container import build_services
from app.security.telegram_auth import TelegramUser
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService
from tests.test_ai import Scripted
from tests.test_assistant import CUSTOMER, INFO, NO, OWNER, YES, ask, setup


def test_reply_safety_blocks_unknown_links_and_long_text():
    safe = Assistant._reply_is_safe
    assert safe("Narxi 400 000 so'm", INFO)
    assert not safe("Sayt: https://evil.example", INFO)
    assert not safe("Kanalimiz t.me/spam_channel", INFO)
    assert safe("Manzil: Chilonzor", INFO)  # plain text from the owner's info is fine
    assert not safe("x" * 1001, INFO)


def test_refund_undoes_the_consumption_even_after_midnight():
    async def go():
        now = [datetime(2026, 12, 20, 23, 59, tzinfo=timezone.utc)]
        usage = UsageService(InMemoryPlanRepository(), InMemoryUsageStore(), clock=lambda: now[0])
        await usage.consume("u1", "reply")
        now[0] += timedelta(minutes=5)  # the day changes before the refund
        await usage.refund("u1", "reply")
        assert (await usage.snapshot("u1"))["features"]["reply"]["used"] == 0

    asyncio.run(go())


def test_customer_hourly_limit(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES] * (CUSTOMER_HOURLY_LIMIT + 1), mode="draft")
        for _ in range(CUSTOMER_HOURLY_LIMIT):
            assert await ask(bot)
        assert await ask(bot) == []  # the owner's quota is protected from one spammer

    asyncio.run(go())


def test_unsafe_model_reply_is_not_sent_to_customer(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [json.dumps({"can_answer": True, "reply": "t.me/evil_group"})], mode="auto")
        [out] = await ask(bot)
        assert out.chat_id == OWNER  # sent to the owner as "needs you", not to the customer

    asyncio.run(go())


def test_drafts_survive_restart(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES])
        [draft] = await ask(bot)
        bot.save()
        bot.flush()  # the hard write, as the bot does after each customer message
        data = draft.buttons[0][0][1]
        reopened = AssistantStore(str(tmp_path / "a.json"))
        assert len(reopened.drafts) == 1
        assert data.split(":", 1)[1] in reopened.drafts

    asyncio.run(go())
