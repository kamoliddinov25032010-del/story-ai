import asyncio
from datetime import datetime, timedelta, timezone

from app.bot.texts import MENU, TEXTS, t
from tests.test_extras import ADMIN, CUSTOMER, OWNER, make, user_of


def plan_of(bot, user):
    return bot.services.usage.plan_for(user.id)


async def days_left(bot, user):
    sub = await bot.services.usage.subscription(user.id)
    return (sub.expires_at - datetime.now(timezone.utc)).total_seconds() / 86400


def test_each_plan_unlocks_only_its_features(tmp_path):
    async def go():
        for plan, open_, closed in (("start", ["quick"], ["profile", "groups"]),
                                    ("plus", ["quick", "profile"], ["groups"]),
                                    ("business", ["quick", "profile", "groups"], [])):
            path = tmp_path / plan
            path.mkdir()
            bot = make(path)
            user = await user_of(bot, OWNER)
            await bot.grant_premium(user, "c", plan)
            for action in open_:
                assert (await bot.on_text(user, MENU["uz"][action]))[0].text != t("uz", "premium_only"), (plan, action)
            for action in closed:
                assert (await bot.on_text(user, MENU["uz"][action]))[0].text == t("uz", "premium_only"), (plan, action)

    asyncio.run(go())


def test_upgrade_converts_time_and_downgrade_is_refused(tmp_path):
    async def go():
        bot = make(tmp_path)
        user = await user_of(bot, OWNER)
        await bot.grant_premium(user, "a", "start")
        await bot.grant_premium(user, "b", "plus")
        assert await plan_of(bot, user) == "plus" and 44 < await days_left(bot, user) < 46  # 30 * 75/150 + 30
        assert not await bot.can_take(user, "start")
        assert bot.store.payment_log[0]["stars"] == 75

    asyncio.run(go())


def test_trial_once_and_promo_codes(tmp_path):
    async def go():
        bot = make(tmp_path)
        user, other, admin = await user_of(bot, OWNER), await user_of(bot, CUSTOMER), await user_of(bot, ADMIN)
        await bot.on_button(user, "tr:")
        assert await plan_of(bot, user) == "plus"
        await bot.services.usage.set_plan(user.id, "free", None)
        await bot.on_button(user, "tr:")
        assert await plan_of(bot, user) == "free"

        assert (await bot.on_button(other, "a:promo:business:30:1"))[0].text == t("uz", "expired")
        await bot.on_button(admin, "a:promo:business:30:1")
        [code] = bot.store.growth["promos"]
        await bot.on_button(other, "pc:")
        await bot.on_text(other, code.lower())
        assert await plan_of(bot, other) == "business"
        await bot.on_button(user, "pc:")
        assert (await bot.on_text(user, code))[0].text == t("uz", "promo_bad")

    asyncio.run(go())


def test_referral_ad_link_price_and_admin_reports(tmp_path):
    async def go():
        bot = make(tmp_path)
        admin, inviter = await user_of(bot, ADMIN), await user_of(bot, OWNER)
        await bot.on_text(inviter, "/start")
        await bot.on_button(admin, "a:newad")
        await bot.on_text(admin, "kanal1")
        friend, visitor = await user_of(bot, CUSTOMER), await user_of(bot, 99)
        await bot.on_text(friend, f"/start ref_{OWNER}")
        await bot.on_text(visitor, "/start ad_kanal1")
        assert bot.store.growth["sources"]["kanal1"] == [99]
        outs = await bot.grant_premium(friend, "x", "start")
        assert any(o.chat_id == OWNER for o in outs) and await plan_of(bot, inviter) == "start"
        await bot.grant_premium(friend, "y", "start")
        assert await days_left(bot, inviter) < 8  # rewarded once

        await bot.on_button(admin, "a:price:start")
        await bot.on_text(admin, "90")
        assert bot.price("start") == 90
        for data in ("a:revenue", "a:ads", "a:prices", "a:promo"):
            assert (await bot.on_button(admin, data))[0].text
        assert (await bot.on_button(admin, "a:export"))[0].document[0] == "users.csv"
        assert all(len(TEXTS[lang]["guide"]) < 4000 for lang in TEXTS)

    asyncio.run(go())


def test_expiry_reminder_is_sent_once(tmp_path):
    async def go():
        bot = make(tmp_path)
        user = await user_of(bot, OWNER)
        await bot.services.usage.set_plan(user.id, "start", datetime.now(timezone.utc) + timedelta(days=2))
        assert len(await bot.expiry_reminder(user)) == 1 and await bot.expiry_reminder(user) == []

    asyncio.run(go())
