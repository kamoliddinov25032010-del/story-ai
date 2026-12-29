"""📰 Yangiliklar."""
import asyncio
from types import SimpleNamespace as NS

from app.bot import news
from app.bot.store import AssistantStore
from app.bot.texts import MENU
from tests.test_subscribe import ADMIN, OWNER, start


def test_builtin_video_admin_publishes_and_everyone_gets_it(tmp_path):
    async def go():
        bot, user = await start(tmp_path)
        admin = NS(telegram_id=ADMIN, language_code="uz", is_banned=False)
        [video] = await bot.on_text(user, MENU["uz"]["news"])
        assert video.post["file"] == news.BUILTIN_VIDEO and (news.MEDIA_DIR / video.post["file"]).is_file()

        await bot.on_button(admin, "a:news_add")
        preview, ask = news.draft_received(bot, ADMIN, "uz", "photo", "F1", "Yangi narx", [])
        assert preview.post["file_id"] == "F1" and ask.buttons[0][0][1] == "a:news_send"
        assert len(news.posts(bot)) == 1  # nothing is published before the button
        outs = await bot.on_button(admin, "a:news_send")
        assert OWNER in outs[-1].broadcast[0] and outs[-1].post["text"] == "Yangi narx"
        assert not [o for o in await bot.on_button(admin, "a:news_send") if o.broadcast]  # once
        assert [o.post["text"] for o in await bot.on_text(user, MENU["uz"]["news"])][-1] == "Yangi narx"

        refused = await bot.on_button(user, "a:news_del:builtin")  # not an admin
        assert len(news.posts(bot)) == 2 and not refused[0].buttons
        await bot.on_button(admin, "a:news_del:builtin")
        assert [p["text"] for p in news.posts(bot)] == ["Yangi narx"]  # stays deleted
        assert AssistantStore(str(tmp_path / "a.json")).growth["news"][0]["file_id"] == "F1"

    asyncio.run(go())


def test_text_news_and_resend_needs_a_yes(tmp_path):
    async def go():
        bot, _ = await start(tmp_path)
        admin = NS(telegram_id=ADMIN, language_code="uz", is_banned=False)
        await bot.on_button(admin, "a:news_add")
        await bot.on_text(admin, "Ertaga yangilanish")
        outs = await bot.on_button(admin, "a:news_save")
        assert not [o for o in outs if o.broadcast]
        post = news.posts(bot)[-1]["id"]
        assert not [o for o in await bot.on_button(admin, f"a:news_resend:{post}") if o.broadcast]
        assert (await bot.on_button(admin, f"a:news_go:{post}"))[0].broadcast

    asyncio.run(go())
