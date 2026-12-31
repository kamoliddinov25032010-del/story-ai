"""New screens are buttons: templates, digest, active users, paged user list, group FAQ post, guide chapter."""
import asyncio
from datetime import datetime, timedelta, timezone

from app.bot.guide import GUIDE
from app.bot.texts import menu_action
from app.bot.ui_texts import MENU_LABELS
from tests.test_assistant import CUSTOMER, OWNER, setup

TODAY = f"{datetime.now(timezone.utc):%Y-%m-%d}"
LONG_AGO = f"{datetime.now(timezone.utc) - timedelta(days=60):%Y-%m-%d}"


def test_template_is_a_button_and_applies_once(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.store.owner(OWNER).info = ""
        menu = bot.template_menu(OWNER, "uz")[0]
        assert [row[0][1] for row in menu.buttons] == ["tpl:1", "tpl:2", "tpl:3", "tpl:4", "tpl:5", "tpl:6"]
        assert "qo'shildi" in bot.template_callback(OWNER, "uz", "1")[0].text
        assert "allaqachon" in bot.template_callback(OWNER, "uz", "2")[0].text
    asyncio.run(go())


def test_menu_labels_map_to_the_new_actions():
    assert "digest" in MENU_LABELS and "templates" in MENU_LABELS
    assert menu_action(MENU_LABELS["digest"][0]) == "digest"
    assert menu_action(MENU_LABELS["templates"][0]) == "templates"


def test_group_faq_post_goes_to_the_group(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        owner = bot.store.owner(OWNER)
        owner.quick = {"narx": "400 000"}
        from app.bot.store import Group
        bot.store.groups[-100] = Group(chat_id=-100, owner_id=OWNER, title="G")
        outs = bot.group_action(OWNER, "uz", "-100:faqpost")
        assert outs[0].chat_id == -100 and "• narx" in outs[0].text
        assert outs[1].chat_id == OWNER
    asyncio.run(go())


def test_active_users_are_last_7_days_only(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        recent = bot.store.owner(OWNER)
        recent.days = {TODAY: 2}
        old = bot.store.owner(CUSTOMER)
        old.days = {LONG_AGO: 9}
        active = bot.active_owners(TODAY)
        assert [o.telegram_id for o in active] == [OWNER]
        outs = await bot.active_page(OWNER, "uz")
        assert "Faol" in outs[0].text or "7 kunda" in outs[0].text
    asyncio.run(go())


def test_user_list_pages(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        from app.bot.store import Owner
        for n in range(20):
            bot.store.owners[1000 + n] = Owner(telegram_id=1000 + n)
        first = await bot.users_page(OWNER, "uz", 0)
        nav = [b for row in first[0].buttons for b in row if b[1].startswith("a:users:")]
        assert [b[1] for b in nav] == ["a:users:1"]  # next only on the first page
        second = await bot.users_page(OWNER, "uz", 1)
        assert any(b[1] == "a:users:0" for row in second[0].buttons for b in row)
    asyncio.run(go())


def test_last_activity_shown_on_user_card(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        from dataclasses import replace
        bot.settings = replace(bot.settings, admin_telegram_ids=frozenset({OWNER}))
        bot.store.owner(OWNER).days = {TODAY: 1}
        card = await bot.admin_card(OWNER, "uz", str(OWNER))
        assert TODAY in card[0].text
    asyncio.run(go())


def test_guide_has_the_growth_chapter_in_three_languages():
    assert set(GUIDE["growth"]) == {"uz", "ru", "en"}
