"""Mini App home, direct replies, customers, ready answers, and the counting bugs they exposed."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from app.miniapp.api import MiniApi
from tests.test_assistant import CUSTOMER, OWNER, setup

PRICES = {"start": 75, "plus": 150, "business": 400}


def make(bot, sent, **kwargs):
    return MiniApi(bot.store, PRICES, sender=bot.send_draft, replier=bot.answer_question,
                   deliver=sent.append, local_now=bot.local_now, **kwargs)


def waiting_question(bot, chat=CUSTOMER, text="Manzil qayerda?"):
    owner = bot.store.owner(OWNER)
    owner.connection_id, owner.can_reply = "c1", True
    return owner, bot.add_question(owner, chat, "c1", "Ali", text)


def test_owner_answers_from_the_app_and_can_teach_the_bot(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        sent = []
        api = make(bot, sent)
        owner, qid = waiting_question(bot)
        owner.info = "Ish vaqti 9-18"
        bot.note_customer_chat(owner, CUSTOMER, "Ali", "Manzil qayerda?")
        status, body = api.handle("POST", f"/api/questions/{qid}/reply",
                                  {"text": "Chilonzor 5", "learn": True}, OWNER)
        assert status == 200 and body["learned"]
        assert sent[0].chat_id == CUSTOMER and sent[0].connection_id == "c1" and sent[0].actor == OWNER
        assert owner.questions == [] and str(CUSTOMER) not in owner.open_chats
        assert "Javob: Chilonzor 5" in owner.info
        assert bot.store.histories[f"{OWNER}:{CUSTOMER}"][-1] == ["owner", "Chilonzor 5"]
    asyncio.run(go())


def test_reply_keeps_the_question_when_the_connection_is_gone(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        sent = []
        api = make(bot, sent)
        owner, qid = waiting_question(bot)
        owner.can_reply = False
        status, _ = api.handle("POST", f"/api/questions/{qid}/reply", {"text": "x"}, OWNER)
        assert status == 409 and len(owner.questions) == 1 and sent == []
        assert api.handle("POST", f"/api/questions/{qid}/reply", {"text": "x"}, OWNER + 1)[0] == 404
    asyncio.run(go())


def test_milestones_count_all_answers_not_just_today(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.days = {"2026-12-01": 6, "2026-12-02": 3}  # saved before totals were kept
        bot.count_answer(owner)
        assert owner.total_answered == 10 and owner.milestones_due == [10] and owner.answered == 1
    asyncio.run(go())


def test_weekly_digest_includes_today(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        bot.count_answer(owner)
        _, home = make(bot, []).handle("GET", "/api/home", {}, OWNER)
        assert home["today"] == 1 and home["week"] == 1 and home["days"][-1]["count"] == 1
        assert "1" in bot.digest_text(owner, "uz", bot.local_now())
    asyncio.run(go())


def test_an_empty_day_is_not_activity(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.days = {f"{datetime.now(timezone.utc):%Y-%m-%d}": 0}
        assert bot.active_owners(f"{datetime.now(timezone.utc):%Y-%m-%d}") == []
    asyncio.run(go())


def test_customers_stay_listed_after_being_answered(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        api = make(bot, [])
        owner = bot.store.owner(OWNER)
        bot._remember_contact(owner, CUSTOMER, "Ali")
        bot._remember((OWNER, CUSTOMER), "customer", "Salom")
        bot._remember((OWNER, CUSTOMER), "owner", "Assalomu alaykum")
        _, body = api.handle("GET", "/api/customers", {}, OWNER)
        row = body["customers"][0]
        assert (row["name"], row["waiting"], row["last_role"]) == ("Ali", False, "owner")
        _, detail = api.handle("GET", f"/api/customers/{CUSTOMER}", {}, OWNER)
        assert [m["role"] for m in detail["history"]] == ["customer", "owner"]
        assert api.handle("GET", f"/api/customers/{CUSTOMER}", {}, OWNER + 1)[0] == 404
        assert api.handle("POST", f"/api/customers/{CUSTOMER}/mute", {"muted": True}, OWNER)[0] == 200
        assert str(CUSTOMER) in bot.live_mutes(owner)
    asyncio.run(go())


def test_ready_answers_need_a_paid_plan(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        free = make(bot, [], premium=lambda uid: False)
        assert free.handle("POST", "/api/quick", {"key": "Narx", "answer": "100"}, OWNER)[0] == 402
        paid = make(bot, [], premium=lambda uid: True)
        assert paid.handle("POST", "/api/quick", {"key": "Narx", "answer": "100"}, OWNER)[0] == 200
        assert bot.store.owner(OWNER).quick == {"narx": "100"}
        assert paid.handle("POST", "/api/quick/delete", {"key": "NARX"}, OWNER)[0] == 200
    asyncio.run(go())


def test_banned_owner_is_refused_and_pause_is_limited(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        assert make(bot, [], banned=lambda uid: True).handle("GET", "/api/home", {}, OWNER)[0] == 403
        api = make(bot, [])
        assert api.handle("POST", "/api/pause", {"hours": 999}, OWNER)[0] == 400
        assert api.handle("POST", "/api/pause", {"hours": 1}, OWNER)[0] == 200
        assert bot.is_paused(bot.store.owner(OWNER))
        api.handle("POST", "/api/pause", {"hours": 0}, OWNER)
        assert not bot.is_paused(bot.store.owner(OWNER))
    asyncio.run(go())


def test_post_text_without_a_time_is_not_thrown_away(tmp_path):
    async def go():
        from app.bot.store import Group
        bot, _ = await setup(tmp_path, [])
        bot.store.groups[-100] = Group(-100, OWNER, "G", daily_time=600, daily_text="eski")
        status, _ = make(bot, []).handle("POST", "/api/groups/-100/post", {"time": "", "text": "yangi"}, OWNER)
        assert status == 400 and bot.store.groups[-100].daily_text == "eski"
    asyncio.run(go())
