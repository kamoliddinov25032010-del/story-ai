"""Premium: the bot answers in groups, including a channel's discussion group.

It answers there as itself (Telegram business connections cover private chats only).
"""
from __future__ import annotations

import logging

from app.bot.plans import NEEDS
from app.bot.premium import in_work_hours, quick_answer
from app.bot.store import Group
from app.bot.texts import t
from app.errors import QuotaExceeded
from app.repositories import UserRecord

log = logging.getLogger("storyai.groups")
GROUP_MODES = ("mention", "all", "off")


class GroupFeatures:
    """Mixed into `Assistant`."""

    async def add_group(self, user: UserRecord, chat_id: int, title: str) -> list:
        from app.bot.assistant import Out

        lang, tg = user.language_code, user.telegram_id
        if user.is_banned:
            return []
        if not await self.allowed(user, "groups"):
            return self._buy(tg, lang, NEEDS["groups"])
        current = self.store.groups.get(chat_id)
        if current and current.owner_id != tg:
            return [Out(tg, t(lang, "group_taken"))]
        self.store.groups[chat_id] = Group(chat_id, tg, title[:80], current.mode if current else "mention")
        return [Out(tg, t(lang, "group_added", title=title[:80]))] + self.groups_panel(tg, lang)

    def remove_group(self, chat_id: int) -> None:
        self.store.groups.pop(chat_id, None)

    def groups_panel(self, tg: int, lang: str) -> list:
        from app.bot.assistant import Out

        rows = []
        for group in self.store.groups.values():
            if group.owner_id == tg:
                rows.append([("👥 " + group.title[:30] + " · " + t(lang, "gm_" + group.mode), f"g:{group.chat_id}")])
        if self.bot_username:
            rows.append([(t(lang, "b_add_group"), f"https://t.me/{self.bot_username}?startgroup=true")])
        return [Out(tg, t(lang, "groups_panel"), buttons=rows)]

    def group_button(self, tg: int, lang: str, value: str) -> list:
        """A press cycles the group's mode: on mention -> every message -> off."""
        from app.bot.assistant import Out

        group = self.store.groups.get(int(value)) if value.lstrip("-").isdecimal() else None
        if group is None or group.owner_id != tg:
            return [Out(tg, t(lang, "expired"))]
        group.mode = GROUP_MODES[(GROUP_MODES.index(group.mode) + 1) % len(GROUP_MODES)]
        return self.groups_panel(tg, lang)

    async def on_group_message(self, chat_id: int, message_id: int, sender_id: int, sender_name: str,
                               text: str, addressed: bool) -> list:
        from app.bot.assistant import MESSAGE_MAX, Out

        group = self.store.groups.get(chat_id)
        text = (text or "").strip()[:MESSAGE_MAX]
        if group is None or group.mode == "off" or not text or sender_id == group.owner_id:
            return []
        if group.mode == "mention" and not addressed:
            return []
        owner = self.store.owner(group.owner_id)
        user = await self.services.users.get_by_telegram_id(group.owner_id)
        if owner.mode == "off" or self.is_paused(owner) or user is None or user.is_banned or not await self.allowed(user, "groups"):
            return []
        if owner.reply_when and owner.work_start >= 0:
            if in_work_hours(owner, self.local_now()) != (owner.reply_when == "inside"):
                return []
        lang = user.language_code
        reply = quick_answer(owner, text)
        if not reply:
            if not owner.info or not self._customer_allowed((owner.telegram_id, chat_id)):
                return []
            self._seen[(owner.telegram_id, chat_id)] = self._clock()
            try:
                await self.services.usage.consume(user.id, "reply")
            except QuotaExceeded:
                return self._notify_once(owner.telegram_id, lang, "quota")
            try:
                result = (await self.services.ai.generate_reply(owner.info, [], text, owner.tone)).data
            except Exception:
                await self.services.usage.refund(user.id, "reply")
                log.exception("group reply failed owner=%s", owner.telegram_id)
                return self._notify_once(owner.telegram_id, lang, "ai_down")
            reply = (result.reply or "").strip()
            if not result.can_answer or not reply or not self._reply_is_safe(reply, owner.info):
                if not addressed:  # ordinary chatter: stay silent
                    return []
                who = (sender_name or "?")[:60]
                self.count_unanswered(owner, who, text)
                return [Out(owner.telegram_id, t(lang, "needs_you", who=who, message=text))]
        self.count_answer(owner)
        return [Out(chat_id, reply, reply_to=message_id)]
