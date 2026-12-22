"""Setup wizard, ready answers (FAQ), feedback, guide and admin commands."""
import asyncio
from datetime import datetime, timezone

from app.ai.service import AIService
from app.bot.assistant import Assistant
from app.bot.extras import ADMIN_COMMANDS, FAQ_TOPICS, SETUP_STEPS
from app.bot.store import AssistantStore
from app.bot.texts import TEXTS
from app.config import Settings
from app.container import build_services
from app.security.telegram_auth import TelegramUser

OWNER, ADMIN, CUSTOMER = 7, 8, 5


def make(tmp_path, admins=frozenset({ADMIN})):
    settings = Settings(telegram_bot_token="1:x", data_file=str(tmp_path / "s.json"), admin_telegram_ids=admins)
    services = build_services(settings, ai=AIService([]), persist=True)
    return Assistant(services, settings, AssistantStore(str(tmp_path / "a.json")))


async def user_of(bot, tg, name="A"):
    return await bot.services.users.upsert_from_telegram(TelegramUser(id=tg, first_name=name, language_code="uz"))


def texts_of(outs):
    return [o.text for o in outs]


def test_every_language_has_the_new_keys():
    for lang in ("uz", "ru", "en"):
        for key in ("setup_intro", "guide", "faq_intro", "feedback_ask", "tools"):
            assert key in TEXTS[lang]
        for i in range(SETUP_STEPS):
            assert f"setup_q{i}" in TEXTS[lang] and f"setup_l{i}" in TEXTS[lang]


def test_setup_wizard_builds_the_owner_info(tmp_path):
    async def go():
        bot = make(tmp_path)
        owner = await user_of(bot, OWNER)
        assert "Chilonzor" not in bot.store.owner(OWNER).info
        await bot.on_text(owner, "/setup")
        answers = ["Ingliz tili kursi", "400 000 so'm", "Chilonzor 9-kvartal", "Du-Ju 9:00-18:00", "@centr", "-"]
        for answer in answers:
            await bot.on_text(owner, answer)
        info = bot.store.owner(OWNER).info
        assert "Chilonzor 9-kvartal" in info and "400 000 so'm" in info
        assert bot.store.owner(OWNER).setup_step == -1  # wizard finished

    asyncio.run(go())


def test_setup_stops_when_another_command_is_chosen(tmp_path):
    async def go():
        bot = make(tmp_path)
        owner = await user_of(bot, OWNER)
        await bot.on_text(owner, "/setup")
        await bot.on_text(owner, "/guide")
        assert bot.store.owner(OWNER).setup_step == -1

    asyncio.run(go())


def test_feedback_is_stored_and_visible_only_to_admin(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer = await user_of(bot, CUSTOMER, "Vali")
        await bot.on_text(customer, "/feedback")
        [thanks] = await bot.on_text(customer, "Bot juda foydali")
        assert thanks.text == TEXTS["uz"]["feedback_thanks"]
        assert bot.store.feedback[-1]["text"] == "Bot juda foydali"

        [hidden] = await bot.on_text(customer, "/feedbacks")
        assert "Bot juda foydali" not in hidden.text  # non-admins never see admin data

        admin = await user_of(bot, ADMIN, "Admin")
        [shown] = await bot.on_text(admin, "/feedbacks")
        assert "Bot juda foydali" in shown.text

    asyncio.run(go())


def test_admin_grants_and_revokes_premium(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer = await user_of(bot, CUSTOMER, "Vali")
        admin = await user_of(bot, ADMIN, "Admin")
        assert await bot.services.usage.plan_for(customer.id) == "free"
        await bot.on_text(admin, f"/grant {CUSTOMER} 10")
        assert await bot.services.usage.plan_for(customer.id) == "pro"
        assert bot.store.payment_log[-1]["days"] == 10
        await bot.on_text(admin, f"/revoke {CUSTOMER}")
        assert await bot.services.usage.plan_for(customer.id) == "free"

    asyncio.run(go())


def test_admin_bans_and_unbans(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer = await user_of(bot, CUSTOMER, "Vali")
        admin = await user_of(bot, ADMIN, "Admin")
        await bot.on_text(admin, f"/ban {CUSTOMER}")
        assert (await bot.services.users.get_by_telegram_id(CUSTOMER)).is_banned
        await bot.on_text(admin, f"/unban {CUSTOMER}")
        assert not (await bot.services.users.get_by_telegram_id(CUSTOMER)).is_banned
        await bot.on_text(admin, f"/ban {ADMIN}")  # an admin cannot be banned
        assert not (await bot.services.users.get_by_telegram_id(ADMIN)).is_banned

    asyncio.run(go())


def test_non_admin_cannot_use_admin_commands(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer = await user_of(bot, CUSTOMER, "Vali")
        await bot.on_text(customer, f"/grant {CUSTOMER} 365")
        assert await bot.services.usage.plan_for(customer.id) == "free"
        assert ADMIN_COMMANDS  # sanity: the list is not empty

    asyncio.run(go())


def test_faq_saves_ready_answer_for_premium_only(tmp_path):
    async def go():
        bot = make(tmp_path)
        owner = await user_of(bot, OWNER)
        [out] = await bot.on_button(owner, "faq:price")
        assert out.text == TEXTS["uz"]["premium_only"]  # free users are asked to buy Premium
        await bot.services.usage.set_plan(owner.id, "pro", datetime(2099, 1, 1, tzinfo=timezone.utc))
        await bot.on_button(owner, "faq:price")
        await bot.on_text(owner, "400 000 so'm oyiga")
        assert bot.store.owner(OWNER).quick["narx"] == "400 000 so'm oyiga"
        assert set(FAQ_TOPICS["price"]) <= set(bot.store.owner(OWNER).quick)

    asyncio.run(go())
