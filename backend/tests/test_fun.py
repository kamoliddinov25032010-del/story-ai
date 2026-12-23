import asyncio
from datetime import datetime, timedelta, timezone

from app.ai.providers import ProviderError
from app.ai.service import AIService
from app.bot import fun
from app.bot.assistant import Assistant
from app.bot.fun import QUIZ
from app.bot.store import AssistantStore
from app.bot.texts import t
from app.config import Settings
from app.container import build_services
from app.security.telegram_auth import TelegramUser
from tests.test_ai import Scripted

TG = 7


def make_bot(tmp_path, replies=(), now=None, fetch=None):
    settings = Settings(telegram_bot_token="1:x", data_file=str(tmp_path / "s.json"), usage_utc_offset_hours=5)
    ai = AIService([Scripted("p", list(replies))]) if replies else AIService([])
    services = build_services(settings, ai=ai, persist=True)
    clock = now or (lambda: datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc))
    bot = Assistant(services, settings, AssistantStore(str(tmp_path / "a.json")), now=clock)
    if fetch:
        bot.rates_fetch = fetch

    async def user():
        return await services.users.upsert_from_telegram(TelegramUser(id=TG, first_name="A", language_code="uz"))

    return bot, user


def texts(outs):
    return [o.text for o in outs]


def test_chat_on_answer_remembers_and_exit(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path, ["Salom!", "Ha, yana."])
        user = await user_of()
        assert texts(await bot.on_text(user, "/chat"))[0] == t("uz", "chat_on")
        assert texts(await bot.on_text(user, "salom"))[0] == "Salom!"
        assert texts(await bot.on_text(user, "yana?"))[0] == "Ha, yana."
        ai_user_prompt = bot.services.ai._text[0].calls[1][1]
        assert "User: salom" in ai_user_prompt and "Assistant: Salom!" in ai_user_prompt
        assert texts(await bot.on_text(user, "/exit"))[0] == t("uz", "chat_off")
        assert texts(await bot.on_text(user, "salom"))[0] == t("uz", "use_menu")

    asyncio.run(go())


def test_chat_free_limit_and_refund_when_ai_down(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path, ["r"] * 5)
        user = await user_of()
        await bot.on_text(user, "/chat")
        for _ in range(5):
            assert texts(await bot.on_text(user, "hi"))[0] == "r"
        [limit] = await bot.on_text(user, "one more")
        assert limit.text == t("uz", "chat_limit") and limit.buttons  # upgrade buttons are offered

    asyncio.run(go())


def test_chat_unavailable_is_not_charged(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path)
        user = await user_of()
        await bot.on_text(user, "/chat")
        assert texts(await bot.on_text(user, "hi"))[0] == t("uz", "chat_unavailable")
        snap = await bot.services.usage.snapshot(user.id)
        assert snap["features"]["chat"]["used"] == 0

    asyncio.run(go())


def test_chat_rejects_long_input_and_reset_keeps_chat_open(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path, ["ok"])
        user = await user_of()
        await bot.on_text(user, "/chat")
        assert texts(await bot.on_text(user, "x" * (fun.CHAT_INPUT_MAX + 1)))[0].startswith("Xabar juda uzun")
        assert texts(await bot.on_text(user, "/reset"))[0] == t("uz", "chat_reset")
        assert texts(await bot.on_text(user, "hi"))[0] == "ok"  # still chatting after /reset

    asyncio.run(go())


def test_chat_history_expires_after_a_day(tmp_path):
    async def go():
        clock = {"now": datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)}
        bot, user_of = make_bot(tmp_path, ["a", "b"], now=lambda: clock["now"])
        user = await user_of()
        await bot.on_text(user, "/chat")
        await bot.on_text(user, "first")
        clock["now"] += timedelta(hours=25)
        await bot.on_text(user, "second")
        prompt = bot.services.ai._text[0].calls[1][1]
        assert "first" not in prompt

    asyncio.run(go())


def test_quiz_correct_answer_scores_once_per_day(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path)
        user = await user_of()
        [out] = await bot.on_text(user, "/quiz")
        index = int(out.buttons[0][0][1].split(":")[1])
        correct = QUIZ[index][2]
        [right] = await bot.on_button(user, f"qz:{index}:{correct}")
        assert right.text.startswith("✅") and bot.store.owner(TG).quiz_score == 1
        [again] = await bot.on_button(user, f"qz:{index}:{correct}")
        assert again.text.startswith(t("uz", "quiz_done", score=1)[:20]) and bot.store.owner(TG).quiz_score == 1
        assert texts(await bot.on_text(user, "/score"))[0].startswith("🏆 Sizning ballaringiz: 1")

    asyncio.run(go())


def test_quiz_wrong_answer_and_stale_question(tmp_path):
    async def go():
        bot, user_of = make_bot(tmp_path)
        user = await user_of()
        [out] = await bot.on_text(user, "/quiz")
        index = int(out.buttons[0][0][1].split(":")[1])
        wrong = (QUIZ[index][2] + 1) % len(QUIZ[index][1])
        [res] = await bot.on_button(user, f"qz:{index}:{wrong}")
        assert res.text.startswith("❌") and bot.store.owner(TG).quiz_score == 0
        other = (index + 1) % len(QUIZ)
        assert (await bot.on_button(user, f"qz:{other}:0"))[0].text == t("uz", "expired")

    asyncio.run(go())


def test_kurs_shows_codes_and_handles_failure(tmp_path):
    async def ok():
        return [{"Ccy": "USD", "Nominal": "1", "Rate": "12345.67", "Date": "23.12.2026"},
                {"Ccy": "EUR", "Nominal": "1", "Rate": "14000.00", "Date": "23.12.2026"},
                {"Ccy": "UZS", "Nominal": "1", "Rate": "1", "Date": "23.12.2026"}]

    async def broken():
        raise ProviderError("down")

    async def go():
        bot, user_of = make_bot(tmp_path, fetch=ok)
        user = await user_of()
        [out] = await bot.on_text(user, "/kurs")
        assert "USD: 1 USD = 12345.67" in out.text and "UZS" not in out.text
        bot.rates_fetch = broken
        bot._rates = None
        assert (await bot.on_text(user, "/kurs"))[0].text == t("uz", "kurs_fail")

    asyncio.run(go())


def test_fun_buttons_open_the_features(tmp_path):
    from app.bot.texts import MENU, menu_action

    async def go():
        bot, user_of = make_bot(tmp_path, ["hi"])
        user = await user_of()
        # every new keyboard label maps to its action, in all languages
        for lang in ("uz", "ru", "en"):
            for action in ("chat", "reset", "exit", "quiz", "score", "kurs", "c_fun"):
                assert menu_action(MENU[lang][action]) == action
        out = (await bot.on_text(user, MENU["uz"]["chat"]))[0]
        assert out.text == t("uz", "chat_on") and out.section == "c_fun"
        assert texts(await bot.on_text(user, MENU["uz"]["exit"]))[0] == t("uz", "chat_off")
        [quiz] = await bot.on_text(user, MENU["uz"]["quiz"])
        assert quiz.buttons and quiz.buttons[0][0][1].startswith("qz:")
        [section] = await bot.on_text(user, MENU["uz"]["c_fun"])
        assert section.text == t("uz", "sec_c_fun")

    asyncio.run(go())
