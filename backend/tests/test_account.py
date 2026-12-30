"""Mini App account routes, and the fixes made together with them."""
import asyncio
import json

from app.ai.grounding import reply_problem
from app.ai.providers import OpenAICompatTextProvider
from app.bot.premium import quick_answer
from app.bot.store import Owner
from app.miniapp.account import AccountApi
from tests.test_assistant import OWNER, setup

run = asyncio.run


async def make(tmp_path, replies=()):
    bot, _ = await setup(tmp_path, list(replies))

    async def invoice(uid, lang, plan, stars):
        return f"https://t.me/$inv-{plan}-{stars}"

    return bot, AccountApi(bot, invoice, run=None)


def test_status_trial_and_buy(tmp_path):
    async def go():
        bot, api = await make(tmp_path)
        _, before = await api.dispatch("GET", "/api/account", {}, OWNER)
        assert before["plan"] == "free" and before["trial"]
        assert [p["id"] for p in before["plans"]] == ["start", "plus", "business"]
        assert (await api.dispatch("POST", "/api/account/trial", {}, OWNER))[0] == 200
        assert (await api.dispatch("POST", "/api/account/trial", {}, OWNER))[0] == 409
        _, after = await api.dispatch("GET", "/api/account", {}, OWNER)
        assert after["plan"] == "plus" and after["days_left"] == 3 and not after["trial"]
        assert (await api.dispatch("POST", "/api/account/buy", {"plan": "start"}, OWNER))[0] == 409
        _, bought = await api.dispatch("POST", "/api/account/buy", {"plan": "business"}, OWNER)
        assert bought["link"].endswith("business-400")
        assert (await api.dispatch("POST", "/api/account/buy", {"plan": "pro"}, OWNER))[0] == 400
        assert (await api.dispatch("POST", "/api/account/promo", {"code": "NOPE"}, OWNER))[0] == 409
        assert (await api.dispatch("GET", "/api/account", {}, 999999))[0] == 409

    run(go())


def test_reply_test_sends_and_stores_nothing(tmp_path):
    async def go():
        answer = json.dumps({"can_answer": True, "confidence": 95, "reply": "Narxi 777000 so'm."})
        bot, api = await make(tmp_path, [answer])
        bot.store.owner(OWNER).info = "Kurs narxi 400000 so'm."
        status, result = await api.dispatch("POST", "/api/account/try", {"text": "Narxi qancha?"}, OWNER)
        assert status == 200 and not result["answered"] and result["why"]
        assert not bot.store.drafts and not bot.store.owner(OWNER).questions

    run(go())


def test_short_invented_prices_are_blocked():
    info = "Kurs 2 oy. Narxi 25 ming so'm."
    assert reply_problem("Narxi 25 ming so'm.", info) is None
    assert reply_problem("Narxi 99$.", info)
    assert reply_problem("20% arzon.", info)
    assert reply_problem("2 ta guruh bor.", info) is None


def test_ready_answers_match_uzbek_endings():
    owner = Owner(1, quick={"narx": "N", "manzil": "M"})
    assert quick_answer(owner, "Narxi qancha?") == "N"
    assert quick_answer(owner, "manzilingizni yuboring") == "M"
    assert quick_answer(owner, "narxoz universiteti") == ""


class Reply:
    def __init__(self, status):
        self.status_code = status

    def json(self):
        return {"choices": [{"message": {"content": "ok"}}]}


class Client:
    def __init__(self, *statuses):
        self.statuses, self.bodies = list(statuses), []

    async def post(self, url, headers, json):
        self.bodies.append(json)
        return Reply(self.statuses.pop(0))


def test_free_chat_is_not_forced_into_json_and_busy_provider_is_retried():
    async def go():
        client = Client(429, 200, 200)
        provider = OpenAICompatTextProvider("x", "https://x", "k", "m", client=client, retry_delay=0)
        assert (await provider.complete("You are an assistant", "salom")).text == "ok"
        assert "response_format" not in client.bodies[0]
        await provider.complete("Reply with a JSON object", "salom")
        assert client.bodies[-1]["response_format"] == {"type": "json_object"}

    run(go())
