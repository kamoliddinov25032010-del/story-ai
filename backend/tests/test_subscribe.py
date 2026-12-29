"""Required subscription."""
import asyncio
import json
from types import SimpleNamespace as NS

from app.bot import subscribe
from app.bot.store import AssistantStore
from app.miniapp.api import MiniApi
from tests.test_assistant import OWNER, setup

ADMIN, CHANNEL = 1, -1001234567


class FakeBot:
    def __init__(self, username="news", bot_status="administrator"):
        self.username, self.bot_status, self.members, self.error, self.sent = username, bot_status, set(), None, []

    async def get_chat(self, ref):
        if ref not in (CHANNEL, "@news"):
            raise RuntimeError("chat not found")
        return NS(id=CHANNEL, title="Yangiliklar", type="channel", username=self.username, invite_link=None)

    async def get_chat_member(self, chat_id, user_id):
        if user_id == 0:
            return NS(status=self.bot_status)
        if self.error:
            raise RuntimeError(self.error)
        return NS(status="member" if user_id in self.members else "left")

    async def create_chat_invite_link(self, chat_id):
        return NS(invite_link="https://t.me/+abc")

    async def send_message(self, chat_id, text):
        self.sent.append(chat_id)


async def start(tmp_path):
    bot, user = await setup(tmp_path, [])
    bot.settings = NS(**{**bot.settings.__dict__, "admin_telegram_ids": frozenset({ADMIN})})
    return bot, user


def test_admin_adds_and_users_must_join(tmp_path):
    async def go():
        bot, _ = await start(tmp_path)
        telegram = FakeBot()
        assert await subscribe.add_chat(telegram, bot, OWNER, CHANNEL) == []  # not an admin
        await subscribe.add_chat(telegram, bot, ADMIN, subscribe.parse_ref("https://t.me/news"))
        assert subscribe.required(bot.store) == [{"id": CHANNEL, "title": "Yangiliklar", "link": "https://t.me/news"}]
        [screen] = subscribe.gate_screen(bot, OWNER, "uz", await subscribe.missing(telegram, bot, OWNER))
        assert screen.buttons[0][0][1] == "https://t.me/news" and screen.buttons[-1][0][1] == subscribe.CHECK
        assert await subscribe.missing(telegram, bot, ADMIN) == []
        telegram.members.add(OWNER)
        assert await subscribe.missing(telegram, bot, OWNER) == []  # "Check" works at once
        assert AssistantStore(str(tmp_path / "a.json")).growth["required"][0]["id"] == CHANNEL  # survives restart
        subscribe.remove(bot, str(CHANNEL))
        telegram.members.clear()
        assert await subscribe.missing(telegram, bot, OWNER) == []

    asyncio.run(go())


def test_private_chat_needs_a_link_and_the_bot_must_be_admin(tmp_path):
    async def go():
        bot, _ = await start(tmp_path)
        await subscribe.add_chat(FakeBot(bot_status="member"), bot, ADMIN, CHANNEL)
        assert subscribe.required(bot.store) == [] and bot._pending[ADMIN] == ("sub_add", "")
        await subscribe.add_chat(FakeBot(username=None), bot, ADMIN, CHANNEL)
        assert subscribe.required(bot.store)[0]["link"] == "https://t.me/+abc" and ADMIN not in bot._pending

    asyncio.run(go())


def test_a_broken_chat_does_not_lock_everyone_out(tmp_path):
    async def go():
        bot, _ = await start(tmp_path)
        telegram = FakeBot()
        await subscribe.add_chat(telegram, bot, ADMIN, CHANNEL)
        telegram.error = "Bad Request: user not found"
        assert len(await subscribe.missing(telegram, bot, OWNER)) == 1
        telegram.error = "Forbidden: bot was kicked from the channel chat"
        assert await subscribe.missing(telegram, bot, 2) == []
        assert await subscribe.missing(telegram, bot, 3) == []
        assert telegram.sent == [ADMIN]  # warned once

    asyncio.run(go())


def test_admin_panel_and_mini_app(tmp_path):
    async def go():
        bot, user = await start(tmp_path)
        admin = NS(telegram_id=ADMIN, language_code="uz", is_banned=False)
        assert bot.admin_panel(ADMIN, "uz")[0].buttons[-1][0][1] == "a:subs"
        await bot.on_button(admin, "a:subs_add")
        [out] = await bot.on_text(admin, "@news")
        assert out.mod == ("require", "@news") and out.actor == ADMIN
        refused = await bot.on_button(user, "a:subs_add")
        assert bot._pending.get(OWNER) is None and not refused[0].buttons

    asyncio.run(go())
    api = MiniApi(AssistantStore(), {}, unsubscribed=lambda uid: uid == 5)
    assert api.handle("GET", "/api/me", {}, 5)[0] == 403


