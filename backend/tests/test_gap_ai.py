"""AI draft for a repeated unanswered question: suggested to the owner, saved only after approval."""
import asyncio
from types import SimpleNamespace

from app.bot.engagement import gap_hash
from tests.test_assistant import OWNER, setup


class FakeAI:
    text_configured = True

    def __init__(self, can_answer=True, reply="Chilonzor, 5-uy"):
        self.calls = []
        self.result = SimpleNamespace(can_answer=can_answer, reply=reply)

    async def generate_reply(self, info, history, message, tone="normal", kind="", now=""):
        self.calls.append((info, message))
        return SimpleNamespace(data=self.result)


def _owner_with_gap(bot, question="manzil qayerda"):
    owner = bot.store.owner(OWNER)
    owner.info = "Ish vaqti: 9:00-18:00"
    owner.gap_counts[question] = 4
    return owner, gap_hash(question)


def test_draft_is_only_a_suggestion_until_approved(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        ai = FakeAI()
        bot.services.ai = ai
        owner, h = _owner_with_gap(bot)
        before = owner.info
        outs = await bot.ui_button(_user(), "aiq", h)
        assert ai.calls and ai.calls[0][1] == "manzil qayerda"
        assert "Chilonzor" in outs[0].text
        assert owner.info == before  # nothing saved yet
        bot.gap_ai_accept(OWNER, "uz", h)
        assert "Savol: manzil qayerda\nJavob: Chilonzor, 5-uy" in owner.info
        assert "manzil qayerda" not in owner.gap_counts
        assert h not in owner.gap_suggestions
    asyncio.run(go())


def test_reject_discards_the_draft(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.services.ai = FakeAI()
        owner, h = _owner_with_gap(bot)
        before = owner.info
        await bot.gap_ai_draft(OWNER, "uz", h)
        bot.gap_ai_reject(OWNER, "uz", h)
        assert owner.info == before and h not in owner.gap_suggestions
    asyncio.run(go())


def test_no_answer_found_is_reported_without_a_draft(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.services.ai = FakeAI(can_answer=False, reply="")
        owner, h = _owner_with_gap(bot)
        outs = await bot.gap_ai_draft(OWNER, "uz", h)
        assert "topa olmadi" in outs[0].text and not outs[0].buttons
        assert h not in owner.gap_suggestions
    asyncio.run(go())


def test_expired_question_is_handled(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.services.ai = FakeAI()
        outs = await bot.gap_ai_draft(OWNER, "uz", "0000000000")
        assert "eskirgan" in outs[0].text
    asyncio.run(go())


def _user():
    return SimpleNamespace(telegram_id=OWNER, language_code="uz", id=OWNER)


def test_draft_counts_against_the_daily_limit(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        ai = bot.services.ai = FakeAI()
        _, h = _owner_with_gap(bot)

        async def used():
            return (await bot.services.usage.snapshot(user.id))["features"]["reply"]["used"]

        await bot.gap_ai_draft(OWNER, "uz", h)
        assert await used() == 1
        while await used() < 30:
            await bot.services.usage.consume(user.id, "reply")
        outs = await bot.gap_ai_draft(OWNER, "uz", h)
        assert len(ai.calls) == 1 and not outs[0].buttons  # no AI call past the limit
    asyncio.run(go())
