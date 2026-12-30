"""Business profiles (soha): templates, AI context, the greeting for new customers, and their buttons and API."""
import asyncio

from app.bot import profiles
from app.bot.store import AssistantStore, Group
from app.bot.texts import MENU, t
from app.miniapp.api import MiniApi
from tests.test_assistant import CUSTOMER, OWNER, YES, ask, setup, used


class Plain:
    """A stand-in owner or group: only the fields the profile code reads."""
    def __init__(self, profile="", info=""):
        self.profile = profile
        self.info = info


def test_the_kind_is_the_groups_own_profile_first_then_the_owners():
    owner = Plain("clinic")
    assert profiles.kind_of(owner) == profiles.PROFILES["clinic"]["kind"]
    assert profiles.kind_of(owner, Plain("education")) == profiles.PROFILES["education"]["kind"]
    assert profiles.kind_of(owner, Plain("")) == profiles.PROFILES["clinic"]["kind"]  # "" = inherit
    assert profiles.kind_of(Plain("")) == ""


def test_applying_a_profile_fills_the_template_only_into_an_empty_knowledge_base():
    owner = Plain()
    assert profiles.apply(owner, "education") and owner.profile == "education"
    assert "Ingliz tili kursi" in owner.info
    kept = Plain(info="Mening o'z matnim")
    profiles.apply(kept, "shop")
    assert kept.info == "Mening o'z matnim"
    other = Plain()
    profiles.apply(other, "other")  # no template for "other"
    assert other.info == ""
    assert profiles.apply(Plain(), "unknown") is False


def test_the_ai_gets_the_business_kind_for_a_customer_reply(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        seen = {}
        original = bot.services.ai.generate_reply

        async def spy(info, history, message, tone="normal", kind="", now=""):
            seen["kind"] = kind
            return await original(info, history, message, tone, kind, now)

        bot.services.ai.generate_reply = spy
        bot.store.owner(OWNER).profile = "clinic"
        await ask(bot)
        assert seen["kind"] == profiles.PROFILES["clinic"]["kind"]
    asyncio.run(go())


def test_greeting_goes_first_to_a_new_customer_only_and_is_not_counted(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [YES, YES])
        owner = bot.store.owner(OWNER)
        owner.profile, owner.greet_new, owner.greet_lang = "salon", True, "uz"
        outs = await ask(bot)
        assert outs[0].chat_id == CUSTOMER and outs[0].connection_id == "c1"
        assert outs[0].text == profiles.greeting(owner)
        assert await used(bot, user) == 1  # the greeting costs no reply quota; only the AI answer does
        again = await ask(bot, "yana savol")
        assert all(o.text != profiles.greeting(owner) for o in again)
    asyncio.run(go())


def test_no_greeting_when_it_is_switched_off(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [YES])
        owner = bot.store.owner(OWNER)
        owner.profile, owner.greet_new = "shop", False
        outs = await ask(bot)
        assert all(o.text != profiles.greeting(owner) for o in outs)
    asyncio.run(go())


def test_profile_and_greeting_by_buttons(tmp_path):
    async def go():
        bot, user = await setup(tmp_path, [])
        [panel] = await bot.on_text(user, MENU["uz"]["biztype"])
        assert {b[1] for row in panel.buttons for b in row} == {f"sp:{k}" for k in profiles.KEYS}
        info_before = bot.store.owner(OWNER).info
        [done] = await bot.on_button(user, "sp:clinic")
        owner = bot.store.owner(OWNER)
        assert owner.profile == "clinic"
        assert owner.info == info_before  # the knowledge base already had text: nothing overwritten
        [greet] = await bot.on_text(user, MENU["uz"]["greet"])
        assert {b[1] for row in greet.buttons for b in row} == {"gt:1"}
        await bot.on_button(user, "gt:1")
        assert owner.greet_new is True and owner.greet_lang == "uz"
    asyncio.run(go())


def make_api():
    store = AssistantStore("")
    api = MiniApi(store, {"start": 75, "plus": 150, "business": 400}, now=lambda: 1_800_000_000.0)
    store.owner(1)
    store.groups[-100] = Group(-100, 1, title="Biz guruhi")
    return api, store


def test_profile_api_sets_and_rejects_unknown_keys():
    api, store = make_api()
    code, data = api.handle("POST", "/api/profile", {"key": "education"}, 1)
    assert code == 200 and data["profile"] == "education" and store.owner(1).profile == "education"
    assert api.handle("POST", "/api/profile", {"key": "nope"}, 1)[0] == 400
    assert api.handle("GET", "/api/profile", {}, 1)[1]["profile"] == "education"


def test_group_profile_can_be_set_inherited_and_is_owner_only():
    api, store = make_api()
    assert api.handle("POST", "/api/groups/-100/profile", {"key": "shop"}, 1)[0] == 200
    assert store.groups[-100].profile == "shop"
    assert api.handle("POST", "/api/groups/-100/profile", {"key": ""}, 1)[0] == 200  # back to the owner's
    assert store.groups[-100].profile == ""
    assert api.handle("POST", "/api/groups/-100/profile", {"key": "bad"}, 1)[0] == 400
    assert api.handle("POST", "/api/groups/-100/profile", {"key": "shop"}, 2)[0] == 404  # another owner's group


def test_greeting_api_needs_a_real_boolean():
    api, store = make_api()
    assert api.handle("POST", "/api/greeting", {"on": True}, 1)[0] == 200 and store.owner(1).greet_new is True
    assert api.handle("POST", "/api/greeting", {"on": "yes"}, 1)[0] == 400


def test_group_profile_is_chosen_from_the_group_menu(tmp_path):
    async def go():
        bot, _ = await setup(tmp_path, [])
        bot.store.groups[-100] = Group(chat_id=-100, owner_id=OWNER, title="G")
        group = bot.store.groups[-100]
        [menu] = bot.group_action(OWNER, "uz", "-100:profile")  # the groups plan is checked by the button layer
        assert {b[1] for row in menu.buttons for b in row} >= (
            {f"g:-100:profile:{k}" for k in profiles.KEYS} | {"g:-100:profile:-"})
        [back] = bot.group_action(OWNER, "uz", "-100:profile:shop")
        assert group.profile == "shop" and back.chat_id == OWNER
        assert profiles.kind_of(bot.store.owner(OWNER), group) == profiles.PROFILES["shop"]["kind"]
        bot.group_action(OWNER, "uz", "-100:profile:-")
        assert group.profile == ""  # back to the owner's own business type
        [refused] = bot.group_action(OWNER, "uz", "-100:profile:nope")
        assert refused.text == t("uz", "profile_unknown") and group.profile == ""
    asyncio.run(go())


def test_featured_buttons_only_name_real_menu_actions():
    from app.bot.ui_texts import SECTIONS, TOP_ACTIONS
    known = set(TOP_ACTIONS) | {a for actions in SECTIONS.values() for a in actions}
    for key, actions in profiles.FEATURED.items():
        assert key in profiles.PROFILES
        assert set(actions) <= known, key
    assert profiles.featured("unknown") == () and profiles.featured("") == ()


def test_the_main_keyboard_puts_the_profile_buttons_first_and_drops_none(tmp_path):
    import pytest

    pytest.importorskip("aiogram")
    from app.bot.handlers import _featured, _markup
    from app.bot.assistant import Out
    from app.bot.texts import MENU

    async def go():
        bot, user = await setup(tmp_path, [])
        bot.store.owner(OWNER).profile = "clinic"
        base = [b.text for row in _markup(Out(OWNER, "x", menu="uz")).keyboard for b in row]
        featured = _featured(Out(OWNER, "x", menu="uz"), bot)
        assert featured == profiles.featured("clinic")
        top = [b.text for row in _markup(Out(OWNER, "x", menu="uz"), featured).keyboard for b in row]
        assert sorted(top) == sorted(base)  # same buttons, only the order changes
        assert top[0] == MENU["uz"]["questions"] and top[1] == MENU["uz"]["faq"]  # clinic: questions, then faq
        customer = Out(CUSTOMER, "x", menu="uz", connection_id="c1")
        assert _featured(customer, bot) == ()  # customers keep the plain layout
    asyncio.run(go())
