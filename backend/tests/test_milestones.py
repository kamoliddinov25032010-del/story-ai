"""Answer milestones: queued when the count reaches a round number, sent once by the scheduler tick."""
import asyncio
from datetime import datetime, timezone

from tests.test_assistant import OWNER, setup


def test_milestone_is_sent_once_on_the_next_tick(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.stats_day = f"{bot.local_now():%Y-%m-%d}"  # same day, so the counter is not reset
        owner.answered = 9
        bot.count_answer(owner)  # reaches 10
        assert owner.milestones_due == [10]
        outs = bot.engagement_tick(owner, "uz", datetime.now(timezone.utc))
        texts = [o.text for o in outs if "10 ta javob" in o.text]
        assert len(texts) == 1 and "0.3 soat" in texts[0]
        assert owner.milestones_due == []
        again = bot.engagement_tick(owner, "uz", datetime.now(timezone.utc))
        assert not any("javob berildi" in o.text for o in again)
    asyncio.run(go())


def test_ordinary_counts_queue_nothing(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.stats_day = f"{bot.local_now():%Y-%m-%d}"
        owner.answered = 11
        bot.count_answer(owner)
        assert owner.milestones_due == []
    asyncio.run(go())
