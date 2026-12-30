"""📰 Yangiliklar."""
import asyncio
from types import SimpleNamespace as NS

from app.bot import news
from app.bot.store import AssistantStore
from app.bot.texts import MENU
from app.miniapp.api import MiniApi
from tests.test_subscribe import ADMIN, OWNER, start


def test_builtin_video_admin_publishes_and_everyone_gets_it(tmp_path):
    async def go():
        bot, user = await start(tmp_path)
        admin = NS(telegram_id=ADMIN, language_code="uz", is_banned=False)
        video, controls = await bot.on_text(user, MENU["uz"]["news"])
        assert controls.buttons[-1][0][1] == "nw:off"
        assert video.post["file"] == news.BUILTIN_VIDEO and (news.MEDIA_DIR / video.post["file"]).is_file()

        await bot.on_button(admin, "a:news_add")
        preview, ask = news.draft_received(bot, ADMIN, "uz", "photo", "F1", "Yangi narx", [])
        assert preview.post["file_id"] == "F1" and ask.buttons[0][0][1] == "a:news_send"
        assert len(news.posts(bot)) == 1  # nothing is published before the button
        outs = await bot.on_button(admin, "a:news_send")
        assert OWNER in outs[-1].broadcast[0] and outs[-1].post["text"] == "Yangi narx"
        assert not [o for o in await bot.on_button(admin, "a:news_send") if o.broadcast]  # once
        assert (await bot.on_text(user, MENU["uz"]["news"]))[-2].post["text"] == "Yangi narx"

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


def test_mini_app_news_command_guide_and_scores():
    sent, commands = [], []
    post = {"id": "p1", "kind": "video", "text": "salom", "file_id": "secret", "entities": [], "at": "2026-12-29"}
    store = AssistantStore()
    api = MiniApi(store, {}, deliver=sent.append, news=lambda: [post],
                  command=lambda uid, text: commands.append((uid, text)))
    status, data = api.handle("GET", "/api/news", {}, 5)
    assert status == 200 and "secret" not in str(data)
    assert api.handle("POST", "/api/news/p1/send", {}, 5)[0] == 200 and sent[0].chat_id == 5
    assert api.handle("POST", "/api/agent", {"text": " "}, 5)[0] == 400
    assert api.handle("POST", "/api/agent", {"text": "hisobot"}, 5)[0] == 200 and commands == [(5, "hisobot")]
    assert len(api.handle("GET", "/api/guide", {}, 5)[1]["chapters"]) >= 10
    for bad in (-1, 10**9, "5", 1.5, True):
        assert api.handle("POST", "/api/game/score", {"score": bad}, 5)[0] == 400
    api.handle("POST", "/api/game/score", {"score": 300}, 5)
    api.handle("POST", "/api/game/score", {"score": 500}, 6)
    result = api.handle("POST", "/api/game/score", {"score": 100}, 5)[1]
    assert (result["best"], result["rank"], result["players"]) == (300, 2, 2)


def test_older_pages_and_switching_announcements_off(tmp_path):
    async def go():
        bot, user = await start(tmp_path)
        bot.store.growth.update(news_seeded=True, news=[
            {"id": str(n), "kind": "text", "text": f"n{n}", "entities": [], "file_id": "", "at": "2026-12-30"}
            for n in range(8)])
        *page, controls = await bot.on_text(user, MENU["uz"]["news"])
        assert [o.post["text"] for o in page] == ["n3", "n4", "n5", "n6", "n7"]
        assert controls.buttons[0][0][1] == "nw:5"
        *older, controls = await bot.on_button(user, "nw:5")
        assert [o.post["text"] for o in older] == ["n0", "n1", "n2"] and len(controls.buttons) == 1
        await bot.on_button(user, "nw:off")
        assert user.telegram_id not in await news.audience(bot)
        await bot.on_button(user, "nw:on")
        assert user.telegram_id in await news.audience(bot)

    asyncio.run(go())
