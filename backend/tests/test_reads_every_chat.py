"""The bot reads every customer message: media is not dropped, limits and pauses are visible or kept in history."""
import asyncio

from app.bot.assistant import CUSTOMER_HOURLY_LIMIT, OWNER_PAUSE_SECONDS
from app.bot.store import AssistantStore
from app.bot.texts import t
from tests.test_assistant import CUSTOMER, OWNER, YES, ask, setup


def test_voice_message_is_read_and_passed_to_owner(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        outs = await bot.on_customer_message("c1", CUSTOMER, CUSTOMER, "Vali", "", kind="voice")
        assert len(outs) == 1 and "[voice]" in outs[0].text
        assert len(bot.store.owner(OWNER).questions) == 1
        assert list(bot._history[(OWNER, CUSTOMER)])[-1] == ("customer", "[voice]")
    asyncio.run(go())


def test_hourly_limit_is_silent_but_queued_for_owner(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES] * (CUSTOMER_HOURLY_LIMIT + 1))
        for _ in range(CUSTOMER_HOURLY_LIMIT):
            await ask(bot)
        assert await ask(bot) == []  # no reply and no ping for a spammer...
        assert bot.store.owner(OWNER).questions[-1]["text"] == "narxi?"  # ...but the owner sees it in the queue
    asyncio.run(go())


def test_owner_pause_is_kept_in_history_not_answered(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        bot._paused[(OWNER, CUSTOMER)] = bot._clock() + OWNER_PAUSE_SECONDS
        assert await ask(bot) == []
        assert list(bot._history[(OWNER, CUSTOMER)])[-1] == ("customer", "narxi?")
    asyncio.run(go())


def test_chat_history_survives_restart(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        await ask(bot, text="birinchi savol")
        bot.save()
        bot.flush()
        fresh = AssistantStore(str(tmp_path / "a.json"))
        assert fresh.histories[f"{OWNER}:{CUSTOMER}"][-1] == ["customer", "birinchi savol"]
    asyncio.run(go())
