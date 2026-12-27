import asyncio
from datetime import datetime, timedelta, timezone

from app.bot.premium import in_work_hours, parse_hours, quick_answer
from app.bot.store import AssistantStore, Owner
from app.bot.texts import t
from app.security.telegram_auth import TelegramUser
from tests.test_assistant import OWNER, YES, ask, setup, used

PERSON = TelegramUser(id=OWNER, first_name="A", language_code="uz")


def clock(bot, hour):
    """Fix the local (UTC+5) time."""
    bot.now = lambda: datetime(2026, 12, 22, hour, tzinfo=timezone(timedelta(hours=5)))


async def premium_setup(tmp_path, replies=(), mode="auto"):
    bot, user = await setup(tmp_path, list(replies), mode=mode)
    await bot.on_connection(PERSON, "c1", True, True, ("name", "bio", "photo"))
    await bot.grant_premium(user, "charge")
    clock(bot, 12)
    return bot, user


def test_hours_and_keywords():
    assert parse_hours("09:00-18:00") == (540, 1080)
    assert parse_hours("25:00-18:00") is None and parse_hours("09:00-09:00") is None
    night = Owner(1, work_start=22 * 60, work_end=6 * 60)
    assert in_work_hours(night, datetime(2026, 1, 1, 23)) and not in_work_hours(night, datetime(2026, 1, 1, 12))
    owner = Owner(1, quick={"narx": "A", "kurs narx": "B"})
    assert quick_answer(owner, "Kurs NARX qancha?") == "B"
    assert quick_answer(owner, "narxlar") == ""


def test_free_plan_cannot_use_premium(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        for command in ("/bio salom", "/quick a = b", "/hours 09:00-18:00", "/report"):
            assert (await bot.on_text(user, command))[0].text == t("uz", "premium_only")
        assert (await bot.on_button(user, "tone:short"))[0].text == t("uz", "premium_only")
        assert bot.store.owner(OWNER).quick == {}

    asyncio.run(go())


def test_profile_commands_need_rights(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        [out] = await bot.on_text(user, "/name Ali | Valiyev")
        assert out.profile == ("name", ("Ali", "Valiyev")) and out.profile_connection == "c1"
        assert (await bot.on_text(user, "/bio salom dunyo"))[0].profile == ("bio", "salom dunyo")
        assert not (await bot.on_text(user, "/bio " + "x" * 141))[0].profile
        assert not (await bot.on_photo(user, "f1"))[0].profile  # /photo was not asked for
        await bot.on_text(user, "/photo")
        assert (await bot.on_photo(user, "f1"))[0].profile == ("photo", "f1")
        await bot.on_connection(PERSON, "c1", True, True)
        assert (await bot.on_text(user, "/bio salom"))[0].text == t("uz", "no_right")

    asyncio.run(go())


def test_quick_reply_uses_no_quota_and_work_hours_apply(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path, [YES])
        await bot.on_text(user, "/quick manzil = Chilonzor")
        [out] = await ask(bot, "Manzil qayerda?")
        assert out.text == "Chilonzor" and await used(bot, user) == 0
        await bot.on_text(user, "/hours 09:00-18:00")
        await bot.on_button(user, "when:outside")
        assert await ask(bot, "manzil?") == []
        clock(bot, 20)
        assert (await ask(bot, "manzil?"))[0].text == "Chilonzor"

    asyncio.run(go())


def test_bio_schedule_and_report_run_once(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        await bot.on_text(user, "/quick salom = Salom!")
        await bot.on_text(user, "/hours 09:00-18:00")
        await bot.on_text(user, "/biotime work Ishdaman")
        await bot.on_text(user, "/biotime off Uydaman")
        assert [o.profile for o in await bot.tick()] == [("bio", "Ishdaman")]
        assert await bot.tick() == []
        await ask(bot, "salom")
        clock(bot, 21)
        bio, report = await bot.tick()
        assert bio.profile == ("bio", "Uydaman") and not bio.text
        assert report.text == t("uz", "report", answered=1, questions="—")
        assert await bot.tick() == []
        bot.flush()  # save() is throttled; flush() writes now
        assert AssistantStore(str(tmp_path / "a.json")).owner(OWNER).quick == {"salom": "Salom!"}

    asyncio.run(go())
