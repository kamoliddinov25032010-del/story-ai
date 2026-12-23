import asyncio

from app.bot.guide import GUIDE
from app.bot.moderation import has_swear
from app.bot.texts import TEXTS
from tests.test_assistant import OWNER
from tests.test_premium import PERSON, clock, premium_setup


def every_button(outs):
    return [data for out in outs for row in out.buttons for _, data in row]


def test_swear_filter():
    assert has_swear("sen suuuka", []) and has_swear("FUCK you", []) and has_swear("bu yomonsoz", ["yomonsoz"])
    for clean in ("salom, narxi qancha?", "kotta rahmat", "хулиган", "a shirt", "Scunthorpe", "sukanat", "shitob bilan"):
        assert not has_swear(clean, []), clean


def test_group_moderation_and_posts(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        await bot.add_group(user, -100, "Guruh")
        group = await bot.moderated_group(-100)
        assert bot.violation(group, 5, "fuck") == ""  # switched off by default
        for key in ("swear", "links", "flood"):
            await bot.on_button(user, f"g:-100:tg:{key}")
        assert bot.violation(group, 5, "fuck") == "swear" and bot.violation(group, 5, "t.me/x") == "link"
        assert bot.violation(group, OWNER, "fuck") == ""
        for _ in range(2):
            outs = await bot.punish(group, 1, 5, "V", "swear")
            assert [o.mod[0] for o in outs if o.mod] == ["delete"]
        outs = await bot.punish(group, 2, 5, "V", "swear")
        assert [o.mod[0] for o in outs if o.mod] == ["delete", "mute"]
        assert all(o.actor == OWNER for o in outs if o.mod)

        await bot.on_button(user, "g:-100:post")
        post, _ = await bot.on_text(user, "Yangilik")
        assert post.mod == ("post",) and post.chat_id == -100
        group.last_post = 7
        await bot.on_button(user, "g:-100:edit")
        edit, _ = await bot.on_text(user, "Tuzatildi")
        assert edit.mod == ("edit", 7)
        await bot.on_button(user, "g:-100:daily")
        await bot.on_text(user, "12:00 Salom")
        clock(bot, 12)
        assert [o.text for o in await bot.daily_posts()] == ["Salom"] and await bot.daily_posts() == []
        for data in every_button(bot.group_menu(group, "uz")):
            assert len(data.encode()) <= 64

    asyncio.run(go())


def test_profile_automation(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        await bot.on_connection(PERSON, "c1", True, True, ("name", "bio", "photo", "username"))
        await bot.on_button(user, "pf:new")
        await bot.on_text(user, "Tatil | Ali | V | Dam olyapman")
        [menu] = await bot.on_button(user, "pf:presets")
        outs = await bot.on_button(user, menu.buttons[0][0][1])
        assert [o.profile[0] for o in outs if o.profile] == ["name", "bio"]

        for bio in ("bir", "ikki"):
            await bot.on_button(user, "pf:rotate:add")
            await bot.on_text(user, bio)
        await bot.on_button(user, "pf:rotate:1")
        owner = bot.store.owner(OWNER)
        assert [o.profile for o in bot.scheduled_profile(owner, "uz")] == [("bio", "bir")]
        assert bot.scheduled_profile(owner, "uz") == []

        await bot.on_text(user, "/hours 09:00-18:00")
        await bot.on_button(user, "pf:phototime:work")
        await bot.on_photo(user, "file1")
        await bot.on_button(user, "pf:nametime:work")
        await bot.on_text(user, "Ali | ishda")
        assert [o.profile[0] for o in bot.scheduled_profile(owner, "uz")] == ["name", "photo"]
        await bot.on_button(user, "pf:username")
        assert (await bot.on_text(user, "@ali_valiyev"))[0].profile == ("username", "ali_valiyev")
        assert (await bot.on_button(user, "pf:nophoto"))[0].profile == ()

    asyncio.run(go())


def test_guide_chapters(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        [menu] = await bot.on_text(user, "/guide")
        for data in every_button([menu]):
            [page] = await bot.on_button(user, data)
            assert page.buttons and 50 < len(page.text) < 4000
        for chapter in GUIDE.values():
            assert set(chapter) == set(TEXTS)

    asyncio.run(go())
