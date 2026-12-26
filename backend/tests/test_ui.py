import asyncio

import pytest

from app.bot.texts import MENU, menu_action, t
from app.bot.ui_texts import ADMIN_LABEL, SECTIONS, TOP_ACTIONS
from tests.test_assistant import OWNER, YES, ask, setup, used
from tests.test_extras import ADMIN, CUSTOMER, make, user_of
from tests.test_premium import premium_setup


def datas(outs):
    return [data for out in outs for row in out.buttons for _, data in row]


def test_every_menu_button_works_for_free_and_premium(tmp_path):
    async def go():
        for folder, make_bot in (("free", lambda p: setup(p, [])), ("paid", premium_setup)):
            path = tmp_path / folder
            path.mkdir()
            bot, user = await make_bot(path)
            for lang in ("uz", "ru", "en"):
                for label in MENU[lang].values():
                    outs = await bot.on_text(user, label)
                    assert outs and outs[0].text, label
                    assert all(len(data.encode()) <= 64 for data in datas(outs) if not data.startswith("https://"))

    asyncio.run(go())


def test_quick_reply_and_name_by_buttons(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path)
        await bot.on_button(user, "qa:")
        await bot.on_text(user, "Narx")
        await bot.on_text(user, "100 ming")
        assert bot.store.owner(OWNER).quick == {"narx": "100 ming"}
        [panel] = await bot.on_text(user, MENU["uz"]["quick"])
        await bot.on_button(user, panel.buttons[0][0][1])
        assert bot.store.owner(OWNER).quick == {}
        await bot.on_button(user, "p:name")
        assert (await bot.on_text(user, "x" * 70))[0].text == t("uz", "name_usage")
        assert (await bot.on_text(user, "Ali | Valiyev"))[0].profile == ("name", ("Ali", "Valiyev"))
        await bot.on_button(user, "p:bio")
        await bot.on_button(user, "x:")
        assert (await bot.on_text(user, "oddiy matn"))[0].text == t("uz", "use_menu")

    asyncio.run(go())


def test_admin_panel_is_hidden_and_protected(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer, admin = await user_of(bot, CUSTOMER), await user_of(bot, ADMIN)
        bot.store.owner(CUSTOMER)
        assert not (await bot.on_text(customer, "/start"))[-1].admin  # the welcome message comes after the intro video
        assert (await bot.on_text(admin, "/start"))[-1].admin
        for data in ("a:stats", f"a:grant:{CUSTOMER}:30", f"a:ban:{ADMIN}"):
            assert (await bot.on_button(customer, data))[0].text == t("uz", "expired")
        assert await bot.services.usage.plan_for(customer.id) == "free"
        assert "a:users" in datas(await bot.on_text(admin, ADMIN_LABEL["uz"]))
        await bot.on_button(admin, f"a:grant:{CUSTOMER}:90")
        assert await bot.services.usage.plan_for(customer.id) == "pro"
        await bot.on_button(admin, f"a:ban:{CUSTOMER}")
        assert (await bot.services.users.get_by_telegram_id(CUSTOMER)).is_banned

    asyncio.run(go())


def test_groups(tmp_path):
    async def go():
        bot, user = await premium_setup(tmp_path, [YES])
        await bot.add_group(user, -100, "Guruh")
        assert await bot.on_group_message(-100, 1, 5, "V", "narxi?", addressed=False) == []
        [out] = await bot.on_group_message(-100, 2, 5, "V", "narxi?", addressed=True)
        assert (out.chat_id, out.reply_to, out.text) == (-100, 2, "400 000") and await used(bot, user) == 1
        other = await bot.services.users.upsert_from_telegram(
            __import__("app.security.telegram_auth").security.telegram_auth.TelegramUser(id=55, first_name="B"))
        assert (await bot.on_button(other, "g:-100"))[0].text == t("uz", "premium_only")
        await bot.on_button(user, "g:-100:mode")
        await bot.on_button(user, "g:-100:mode")
        assert bot.store.groups[-100].mode == "off"
        assert await bot.on_group_message(-100, 3, 5, "V", "narxi?", addressed=True) == []

    asyncio.run(go())


def test_keyboard_has_two_layers(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        for section, actions in SECTIONS.items():
            [out] = await bot.on_text(user, MENU["uz"][section])
            assert out.section == section
            [inner] = await bot.on_text(user, MENU["uz"][actions[-1]])
            assert not inner.menu or inner.section == section  # stays in the same layer
        assert (await bot.on_text(user, MENU["uz"]["back"]))[0].section == ""
        assert set(MENU["uz"]) == set(SECTIONS) | {"back"} | set(TOP_ACTIONS) | {a for actions in SECTIONS.values() for a in actions}


def test_questions_is_on_the_main_keyboard_and_old_labels_still_work(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        for lang in ("uz", "ru", "en"):
            assert menu_action(MENU[lang]["questions"]) == "questions"
        # an old label from a keyboard already on someone's phone still opens the same screen
        assert menu_action("❔ Narx va manzil javobi") == "faq"
        [main] = await bot.on_text(user, MENU["uz"]["back"])
        assert main.menu and main.section == ""
        [out] = await bot.on_text(user, MENU["uz"]["questions"])
        assert out.text  # empty or not, the screen answers at once with the questions list
    asyncio.run(go())

    asyncio.run(go())


def test_try_pause_and_week(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES], mode="auto")
        await bot.on_text(user, MENU["uz"]["test"])
        [out] = await bot.on_text(user, "narxi qancha?")
        assert out.chat_id == OWNER and "400 000" in out.text and await used(bot, user) == 1
        await bot.on_button(user, "pz:1")
        assert await ask(bot) == []
        await bot.on_button(user, "pz:0")
        assert not bot.is_paused(bot.store.owner(OWNER))
        assert "7" in (await bot.on_text(user, MENU["uz"]["week"]))[0].text
        await bot.on_button(user, "ci:ask")
        assert bot.store.owner(OWNER).info
        await bot.on_button(user, "ci:yes")
        assert not bot.store.owner(OWNER).info

    asyncio.run(go())


def test_broadcast_needs_admin_and_one_confirmation(tmp_path):
    async def go():
        bot = make(tmp_path)
        customer, admin = await user_of(bot, CUSTOMER), await user_of(bot, ADMIN)
        bot.store.owner(CUSTOMER).info = "Biz ta'lim markazimiz, narxlar oylik 400 000 so'm."  # a real user, not a button-presser
        assert not (await bot.on_button(customer, "a:broadcast"))[0].broadcast
        await bot.on_button(admin, "a:broadcast")
        await bot.on_text(admin, "Yangilik")
        [out] = await bot.on_button(admin, "a:send")
        assert CUSTOMER in out.broadcast[0] and out.broadcast[1] == "📣 Yangilik"
        assert not (await bot.on_button(admin, "a:send"))[0].broadcast
        await bot.on_button(admin, f"a:msg:{CUSTOMER}")
        [message] = await bot.on_text(admin, "Salom")
        assert message.broadcast[0] == [CUSTOMER]
        for data in ("a:premium", "a:banned", "a:feedbacks"):
            assert (await bot.on_button(admin, data))[0].buttons

    asyncio.run(go())


def test_start_sends_the_intro_video_first_then_the_welcome(tmp_path):
    from app.bot.assistant import INTRO_VIDEO
    async def go():
        bot = make(tmp_path)
        customer = await user_of(bot, CUSTOMER)
        outs = await bot.on_text(customer, "/start")
        assert INTRO_VIDEO.is_file()
        assert outs[0].video == str(INTRO_VIDEO) and outs[0].text
        assert outs[-1].video == "" and outs[-1].menu == "uz"
    asyncio.run(go())


def test_miniapp_is_its_own_button_when_the_url_is_set(tmp_path, monkeypatch):
    pytest.importorskip("aiogram")  # the keyboard is built with aiogram; skipped where the bot library is absent
    from aiogram.types import WebAppInfo
    from app.bot.assistant import Out
    from app.bot.handlers import _markup
    monkeypatch.setenv("MINIAPP_URL", "https://app.example/")
    keyboard = _markup(Out(1, "x", menu="uz"))
    buttons = [b for row in keyboard.keyboard for b in row]
    miniapp = [b for b in buttons if b.text == MENU["uz"]["miniapp"]]
    assert len(miniapp) == 1 and isinstance(miniapp[0].web_app, WebAppInfo)
    assert miniapp[0].web_app.url == "https://app.example/"
    # the button sits at the top, before the categories
    assert buttons[0].text == MENU["uz"]["miniapp"]


def test_miniapp_button_is_hidden_without_an_https_url(tmp_path, monkeypatch):
    pytest.importorskip("aiogram")
    from app.bot.assistant import Out
    from app.bot.handlers import _markup
    for value in ("", "http://insecure.example", "not a url"):
        monkeypatch.setenv("MINIAPP_URL", value)
        texts = [b.text for row in _markup(Out(1, "x", menu="uz")).keyboard for b in row]
        assert MENU["uz"]["miniapp"] not in texts
