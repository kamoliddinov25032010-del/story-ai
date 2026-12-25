"""Engagement features: weekly digest, repeated-question and stale-lead alerts, templates, inline, group FAQ."""
import asyncio
from datetime import datetime, timedelta, timezone

from app.bot.engagement import GAP_THRESHOLD, LEAD_HOURS, TEMPLATES
from app.bot.texts import t
from tests.test_assistant import CUSTOMER, NO, OWNER, YES, ask, setup

MONDAY_MORNING = datetime(2026, 12, 28, 10, 0, tzinfo=timezone(timedelta(hours=5)))  # a Monday, Tashkent time


def test_weekly_digest_once_per_week(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        owner = bot.store.owner(OWNER)
        owner.days = {"2026-12-26": 4}
        owner.unanswered_days = {"2026-12-27": 1}
        outs = bot.engagement_tick(owner, "uz", MONDAY_MORNING)
        assert len(outs) == 1
        assert "Javoblar: 4" in outs[0].text and "80%" in outs[0].text and "Tejalgan vaqt: taxminan 0.1" in outs[0].text
        assert bot.engagement_tick(owner, "uz", MONDAY_MORNING) == []  # not again this week
    asyncio.run(go())


def test_no_digest_on_other_days(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        owner = bot.store.owner(OWNER)
        owner.answered = 3
        assert bot.engagement_tick(owner, "uz", MONDAY_MORNING + timedelta(days=1)) == []
    asyncio.run(go())


def test_repeated_unanswered_question_reported_once(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        for _ in range(GAP_THRESHOLD):
            bot.note_gap(owner, "Yetkazib berish bormi?")
        outs = bot.engagement_tick(owner, "uz", MONDAY_MORNING)
        assert any("yetkazib berish bormi" in o.text and "3 marta" in o.text for o in outs)
        assert not [o for o in bot.engagement_tick(owner, "uz", MONDAY_MORNING) if "marta" in o.text]
    asyncio.run(go())


def test_media_and_short_texts_are_not_gaps(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        bot.note_gap(owner, "[voice]")
        bot.note_gap(owner, "ok")
        assert owner.gap_counts == {}
    asyncio.run(go())


def test_price_lead_waiting_48_hours_gets_a_suggestion(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        old = (datetime.now(timezone.utc) - timedelta(hours=LEAD_HOURS + 5)).isoformat()
        owner.open_chats = {str(CUSTOMER): {"at": old, "who": "Vali", "text": "kurs narxi qancha?"},
                            "5": {"at": old, "who": "Ali", "text": "rahmat"}}  # not about price: no alert
        outs = bot.engagement_tick(owner, "uz", MONDAY_MORNING)
        leads = [o for o in outs if "Vali" in o.text]
        assert len(leads) == 1 and "Assalomu alaykum, Vali" in leads[0].text
        assert not [o for o in outs if "Ali" in o.text]
        assert [o for o in bot.engagement_tick(owner, "uz", MONDAY_MORNING) if "Vali" in o.text] == []
    asyncio.run(go())


def test_owner_reply_clears_open_chat(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [NO])
        await ask(bot, text="narx qancha?")
        assert str(CUSTOMER) in bot.store.owner(OWNER).open_chats
        await bot.on_customer_message("c1", CUSTOMER, OWNER, "A", "javob", delay=0)  # owner answered by hand
        assert str(CUSTOMER) not in bot.store.owner(OWNER).open_chats
    asyncio.run(go())


def test_template_applies_only_to_empty_knowledge_base(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.info = ""
        assert "Kurs" in bot.template_reply(OWNER, "uz", "")
        assert "qo'shildi" in bot.template_reply(OWNER, "uz", "1")
        assert owner.info == TEMPLATES["1"][1]
        assert "allaqachon" in bot.template_reply(OWNER, "uz", "2")
        assert "yo'q" in bot.template_reply(OWNER, "uz", "9")
    asyncio.run(go())


def test_inline_returns_only_the_owners_quick_answers(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.quick = {"narx": "400 000 so'm", "manzil": "Chilonzor"}
        assert bot.inline_results(OWNER, "nar") == [("narx", "400 000 so'm")]
        assert len(bot.inline_results(OWNER, "")) == 2
        assert bot.inline_results(12345, "") == []  # someone else's answers are never shown
    asyncio.run(go())


def test_group_faq_lists_quick_answers(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        assert "yo'q" in bot.group_faq_text(owner, "uz")
        owner.quick = {"narx": "400 000"}
        assert "• narx" in bot.group_faq_text(owner, "uz")
    asyncio.run(go())
