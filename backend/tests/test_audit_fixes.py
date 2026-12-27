"""Regressions found in a full code audit."""
import asyncio
import json
from datetime import datetime, timezone

from app.ai.providers import OpenAICompatTextProvider, ProviderError
from app.bot.store import AssistantStore, Group
from app.miniapp.api import MiniApi
from tests.test_assistant import CUSTOMER, OWNER, YES, ask, setup

PRICES = {"start": 75, "plus": 150, "business": 400}


def run(coro):
    return asyncio.run(coro)


def test_flush_writes_changes_that_were_never_marked_dirty(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.store._path = tmp_path / "assistant.json"
        bot.flush()
        bot.store.payments.add("charge-1")  # as grant_premium does, with no save() call
        bot.flush()
        assert "charge-1" in json.loads((tmp_path / "assistant.json").read_text(encoding="utf-8"))["payments"]

    run(go())


def test_pruning_keeps_the_chat_history(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        await ask(bot, "Narxi qancha?")
        key = (OWNER, CUSTOMER)
        before = list(bot._history[key])
        bot._seen[key] = -10**9
        bot._prune(datetime.now(timezone.utc))
        assert list(bot._history[key]) == before

    run(go())


def test_daily_notice_is_not_repeated_after_local_midnight(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.now = lambda: datetime(2026, 12, 26, 21, 0, tzinfo=timezone.utc)  # 02:00 on the 27th in Tashkent
        assert bot._notify_once(OWNER, "uz", "quota")
        bot._prune(bot.local_now())
        assert bot._notify_once(OWNER, "uz", "quota") == []

    run(go())


def test_mentioning_the_bot_is_not_a_forbidden_link(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.bot_username = "story_bot"
        group = Group(-100, OWNER, links=True)
        assert bot.violation(group, CUSTOMER, "@Story_Bot narxi qancha?") == ""
        assert bot.violation(group, CUSTOMER, "@story_bot_2 ga yozing") == "link"

    run(go())


def test_business_type_screen_shows_the_current_type(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        text = bot.profile_panel(OWNER, "en", bot.store.owner(OWNER))[0].text
        assert text.startswith("🏷 Business type:")

    run(go())


def test_group_answer_does_not_create_a_customer(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        qid = bot.add_question(owner, -100, "", "Ali", "Narxi?")
        assert bot.answer_question(OWNER, qid, "400 000")[0] == "ok"
        assert f"{OWNER}:-100" not in bot.store.histories

    run(go())


def test_mini_app_applies_the_plan_knowledge_limit():
    store = AssistantStore()
    api = MiniApi(store, PRICES, info_limit=lambda uid: 1500)
    assert api.handle("GET", "/api/kb", {}, 1)[1]["limit"] == 1500
    assert api.handle("POST", "/api/kb", {"info": "a" * 1501}, 1)[0] == 400
    store.owner(1).info = "a" * 3000  # saved on a bigger plan: shortening stays possible
    assert api.handle("POST", "/api/kb", {"info": "a" * 2000}, 1)[0] == 200


def test_provider_reply_without_text_is_a_provider_error():
    class Response:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": None}}]}

    class Client:
        async def post(self, *args, **kwargs):
            return Response()

    provider = OpenAICompatTextProvider("x", "https://example.invalid", "k", "m", client=Client())
    try:
        run(provider.complete("s", "u"))
    except ProviderError:
        return
    raise AssertionError("expected ProviderError")
