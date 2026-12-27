"""Business: group moderation and announcements.

Nothing here talks to Telegram. Actions are returned as `Out.mod`, and the thin
layer performs them only while the group's owner is still an admin of that group.
"""
from __future__ import annotations

import re
from collections import deque

from app.bot.premium import in_work_hours, parse_hours
from app.bot.store import Group, Owner
from app.bot.engagement import _s
from app.bot.texts import t
from app.repositories import UserRecord

WARN_LIMIT, WARN_MUTE_MINUTES = 3, 60
FLOOD_MESSAGES, FLOOD_SECONDS, FLOOD_MUTE_MINUTES = 6, 10, 10
WORDS_MAX = 100
TOGGLES = ("swear", "links", "flood", "clean")
# stems matched at the start of a word; owners add their own words in the panel
SWEAR_STEMS = ("jalab", "qanjiq", "qanjik", "haromi", "dalbayob", "dalban", "gandon", "qotoq", "kotak",
               "блят", "бляд", "сука", "хуй", "хуе", "пизд", "ебат", "ебан", "ёбан", "мудак", "пидор", "гандон",
               "fuck", "asshole", "cunt", "motherf")
# matched as whole words only: as stems they would catch ordinary words ("sukunat", "shitob")
SWEAR_WORDS = frozenset({"suka", "blyat", "shit", "bitch"})
LINK = re.compile(r"(https?://|t\.me/|www\.|(?<!\w)@\w{5,})", re.IGNORECASE)


def _normalise(text: str) -> str:
    text = text.casefold().translate(str.maketrans({"@": "a", "$": "s", "0": "o"}))
    return re.sub(r"(\w)\1{2,}", r"\1", text)  # "suuuka" -> "suka"


def has_swear(text: str, extra: list[str]) -> bool:
    words = re.findall(r"\w+", _normalise(text))
    if any(w in SWEAR_WORDS or w.startswith(SWEAR_STEMS) for w in words):
        return True
    lowered = text.casefold()
    return any(re.search(rf"(?<!\w){re.escape(w)}(?!\w)", lowered) for w in extra)


class ModerationFeatures:
    """Mixed into `Assistant`."""

    async def moderated_group(self, chat_id: int) -> Group | None:
        group = self.store.groups.get(chat_id)
        if group is None:
            return None
        user = await self.services.users.get_by_telegram_id(group.owner_id)
        if user is None or user.is_banned or not await self.allowed(user, "groups"):
            return None
        return group

    def violation(self, group: Group, sender_id: int, text: str, edited: bool = False) -> str:
        if sender_id == group.owner_id:
            return ""
        if group.night_start >= 0 and in_work_hours(
                Owner(0, work_start=group.night_start, work_end=group.night_end), self.local_now()):
            return "night"
        if group.swear and has_swear(text, group.words):
            return "swear"
        # mentioning this bot is how members ask it a question, so it does not count as a link
        linked = re.sub(rf"@{re.escape(self.bot_username)}(?!\w)", "", text, flags=re.IGNORECASE) \
            if self.bot_username else text
        if group.links and LINK.search(linked):
            return "link"
        if group.flood and not edited:
            hits = self._flood.setdefault((group.chat_id, sender_id), deque())
            now = self._clock()
            hits.append(now)
            while hits and now - hits[0] > FLOOD_SECONDS:
                hits.popleft()
            if len(hits) >= FLOOD_MESSAGES:
                hits.clear()
                return "flood"
        return ""

    async def punish(self, group: Group, message_id: int, sender_id: int, sender_name: str, kind: str) -> list:
        from app.bot.assistant import Out

        user = await self.services.users.get_by_telegram_id(group.owner_id)
        lang = user.language_code
        who = (sender_name or "?")[:40]

        def mod(*action):
            return Out(group.chat_id, "", mod=action, actor=group.owner_id, fail=t(lang, "mod_failed", title=group.title))

        outs = [mod("delete", message_id)]
        group.deleted += 1
        if kind == "night":
            return outs
        if kind == "flood":
            group.muted += 1
            return outs + [mod("mute", sender_id, FLOOD_MUTE_MINUTES),
                           Out(group.chat_id, t(lang, "warn_flood", who=who, minutes=FLOOD_MUTE_MINUTES))]
        count = group.warns.get(str(sender_id), 0) + 1
        if count >= WARN_LIMIT:
            group.warns.pop(str(sender_id), None)
            group.muted += 1
            return outs + [mod("mute", sender_id, WARN_MUTE_MINUTES),
                           Out(group.chat_id, t(lang, "warn_muted", who=who, minutes=WARN_MUTE_MINUTES))]
        group.warns[str(sender_id)] = count
        return outs + [Out(group.chat_id, t(lang, "warn_" + kind, who=who, count=count, limit=WARN_LIMIT))]

    def welcome(self, group: Group, names: list[str]) -> list:
        from app.bot.assistant import Out

        if not group.welcome or not names:
            return []
        return [Out(group.chat_id, group.welcome.replace("{ism}", ", ".join(names)[:100]))]

    # ------------------------------------------------------------ owner's screens
    def group_menu(self, group: Group, lang: str) -> list:
        from app.bot.assistant import Out

        g = f"g:{group.chat_id}"
        b = lambda key, action: (t(lang, key), f"{g}:{action}")
        mark = lambda key, on: (("✅ " if on else "⬜️ ") + t(lang, "tg_" + key), f"{g}:tg:{key}")
        hours = "—" if group.night_start < 0 else "{:02d}:{:02d}-{:02d}:{:02d}".format(
            *divmod(group.night_start, 60), *divmod(group.night_end, 60))
        daily = "—" if group.daily_time < 0 else "{:02d}:{:02d}".format(*divmod(group.daily_time, 60))
        text = t(lang, "group_panel", title=group.title, deleted=group.deleted, muted=group.muted,
                 night=hours, daily=daily, words=len(group.words))
        return [Out(group.owner_id, text, buttons=[
            [(t(lang, "b_answers") + t(lang, "gm_" + group.mode), f"{g}:mode")],
            [mark("swear", group.swear), mark("links", group.links)],
            [mark("flood", group.flood), mark("clean", group.clean)],
            [b("b_words", "words"), b("b_night", "night")],
            [b("b_welcome", "welcome"), b("b_daily", "daily")],
            [b("b_group_profile", "profile")],
            [b("b_post", "post"), b("b_edit_post", "edit")],
            [b("b_pin", "pin"), b("b_del_post", "delpost")],
            [b("b_forgive", "forgive"), b("b_leave", "off")],
            [(_s(lang)["btn_faqpost"], f"{g}:faqpost")],
            [(t(lang, "b_back"), "p:groups")]])]

    def group_action(self, tg: int, lang: str, value: str) -> list:
        from app.bot.assistant import Out

        chat, _, rest = value.partition(":")
        group = self.store.groups.get(int(chat)) if chat.lstrip("-").isdecimal() else None
        if group is None or group.owner_id != tg:
            return [Out(tg, t(lang, "expired"))]
        action, _, arg = rest.partition(":")
        back = [[(t(lang, "b_back"), f"g:{group.chat_id}")]]
        if action == "faqpost":
            owner = self.store.owners.get(group.owner_id)
            if owner is None:
                return [Out(tg, t(lang, "expired"))]
            return [Out(group.chat_id, self.group_faq_text(owner, lang)),
                    Out(tg, _s(lang)["faq_posted"], buttons=back)]
        if action == "profile":  # this group's business type; "-" means the owner's type is used
            from app.bot import profiles

            if arg == "":
                rows = [[(profiles.title(key, lang), f"g:{group.chat_id}:profile:{key}")] for key in profiles.KEYS]
                rows.append([(t(lang, "b_profile_inherit"), f"g:{group.chat_id}:profile:-")])
                return [Out(tg, t(lang, "group_profile_ask"), buttons=rows + back)]
            if arg == "-":
                group.profile = ""
            elif arg in profiles.PROFILES:
                group.profile = arg
            else:
                return [Out(tg, t(lang, "profile_unknown"), buttons=back)]
            return self.group_menu(group, lang)
        if action == "mode":
            modes = ("mention", "all", "off")
            group.mode = modes[(modes.index(group.mode) + 1) % len(modes)]
        elif action == "tg" and arg in TOGGLES:
            setattr(group, arg, not getattr(group, arg))
        elif action == "forgive":
            group.warns = {}
        elif action == "off":
            if arg != "yes":
                return [Out(tg, t(lang, "confirm_leave", title=group.title), buttons=[
                    [(t(lang, "b_yes_delete"), f"g:{group.chat_id}:off:yes")]] + back)]
            del self.store.groups[group.chat_id]
            # the bot itself leaves the group (performed by the thin layer), then the owner sees the list again
            leave = Out(group.chat_id, "", mod=("leave",), actor=tg, fail=t(lang, "mod_failed", title=group.title))
            return [leave] + self.groups_panel(tg, lang)
        elif action in ("words", "night", "welcome", "daily", "post", "edit"):
            if action == "edit" and not group.last_post:
                return [Out(tg, t(lang, "no_post"), buttons=back)]
            extra = []
            if action in ("words", "night", "welcome", "daily"):
                extra = [[(t(lang, "b_stop"), f"g:{group.chat_id}:clear:{action}")]]
            out = self._ask(tg, lang, "group", t(lang, "ask_g_" + action), extra, data=f"{group.chat_id}:{action}")
            return out
        elif action == "clear":
            if arg == "words":
                group.words = []
            elif arg == "night":
                group.night_start = group.night_end = -1
            elif arg == "welcome":
                group.welcome = ""
            elif arg == "daily":
                group.daily_time, group.daily_text = -1, ""
        elif action in ("pin", "delpost"):
            if not group.last_post:
                return [Out(tg, t(lang, "no_post"), buttons=back)]
            kind = "pin" if action == "pin" else "delete"
            out = Out(group.chat_id, "", mod=(kind, group.last_post), actor=tg,
                      fail=t(lang, "mod_failed", title=group.title))
            if action == "delpost":
                group.last_post = 0
            return [out, Out(tg, t(lang, "done"), buttons=back)]
        return self.group_menu(group, lang)

    def group_input(self, user: UserRecord, data: str, text: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        chat, _, action = data.partition(":")
        group = self.store.groups.get(int(chat))
        if group is None or group.owner_id != tg:
            return [Out(tg, t(lang, "expired"))]
        back = [[(t(lang, "b_back"), f"g:{group.chat_id}")]]
        text = text.strip()

        def again() -> list:
            return self._ask(tg, lang, "group", t(lang, "ask_g_" + action), data=data)

        if not text:
            return again()
        if action == "words":
            new = [w.strip().casefold() for w in text.split(",") if 1 < len(w.strip()) <= 30]
            group.words = list(dict.fromkeys(group.words + new))[:WORDS_MAX]
        elif action == "night":
            hours = parse_hours(text)
            if not hours:
                return again()
            group.night_start, group.night_end = hours
        elif action == "welcome":
            group.welcome = text[:1000]
        elif action == "daily":
            when, _, body = text.partition(" ")
            match = re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", when)
            if not match or not body.strip():
                return again()
            group.daily_time = int(match.group(1)) * 60 + int(match.group(2))
            group.daily_text, group.daily_sent = body.strip()[:2000], ""
        elif action in ("post", "edit"):
            fail = t(lang, "mod_failed", title=group.title)
            if action == "post":
                out = Out(group.chat_id, text[:4000], mod=("post",), actor=tg, fail=fail)
            else:
                out = Out(group.chat_id, text[:4000], mod=("edit", group.last_post), actor=tg, fail=fail)
            return [out, Out(tg, t(lang, "done"), buttons=back)]
        return [Out(tg, t(lang, "saved"), buttons=back)]

    async def daily_posts(self) -> list:
        from app.bot.assistant import Out

        outs = []
        now = self.local_now()
        today, minute = f"{now:%Y-%m-%d}", now.hour * 60 + now.minute
        for chat_id in list(self.store.groups):
            group = await self.moderated_group(chat_id)
            if group is None or group.daily_time < 0 or group.daily_sent == today:
                continue
            if 0 <= minute - group.daily_time < 30:  # a restart must not post hours late
                group.daily_sent = today
                user = await self.services.users.get_by_telegram_id(group.owner_id)
                outs.append(Out(chat_id, group.daily_text, mod=("post",), actor=group.owner_id,
                                fail=t(user.language_code, "mod_failed", title=group.title)))
        return outs
