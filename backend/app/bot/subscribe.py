"""Required subscription: channels and groups an admin adds, which everyone else must join to use the bot.

The list is kept in `store.growth["required"]` as [{"id", "title", "link"}].
`bot` is passed in and only needs get_chat, get_chat_member, create_chat_invite_link and send_message,
so this module does not depend on aiogram.
"""
from __future__ import annotations

import logging
import re

log = logging.getLogger("storyai.subscribe")

MAX_CHATS = 10
CACHE_SECONDS = 60  # only "is subscribed" is remembered, so the check button works at once
CHECK = "req:check"
# a user Telegram has never seen in the chat is reported as an error rather than as "left"
NOT_MEMBER_ERRORS = ("user not found", "member not found", "participant_id_invalid", "user_not_participant")

# key -> (uz, ru, en)
_ROWS = {
    "need": ("🔒 Botdan foydalanish uchun quyidagilarga obuna bo'ling, so'ng «✅ Tekshirish» tugmasini bosing.",
             "🔒 Чтобы пользоваться ботом, подпишитесь и нажмите «✅ Проверить».",
             "🔒 To use the bot, join these first, then press “✅ Check”."),
    "check": ("✅ Tekshirish", "✅ Проверить", "✅ Check"),
    "panel": ("📢 Majburiy obuna ({count}/{limit})\n\nFoydalanuvchi shularga obuna bo'lmasa, bot ishlamaydi. O'chirish uchun 🗑 ni bosing.",
              "📢 Обязательная подписка ({count}/{limit})\n\nБез подписки бот не работает. 🗑 — убрать.",
              "📢 Required subscription ({count}/{limit})\n\nThe bot does not work without it. Press 🗑 to remove."),
    "add": ("➕ Kanal yoki guruh qo'shish", "➕ Добавить канал или группу", "➕ Add a channel or group"),
    "ask": ("1) Botni kanal yoki guruhga ADMIN qiling.\n2) Kanaldan bitta xabarni shu yerga uzating (forward), yoki @username / -100... ID yuboring.\n\nYopiq guruh uchun: botni guruhga admin qilib qo'shsangiz, o'zim tugma yuboraman.",
            "1) Сделайте бота АДМИНОМ канала или группы.\n2) Перешлите сюда сообщение из канала или отправьте @username / ID -100...\n\nДля закрытой группы: добавьте бота админом, и я пришлю кнопку.",
            "1) Make the bot an ADMIN of the channel or group.\n2) Forward a channel message here, or send @username / the -100... id.\n\nFor a private group: add the bot as admin and I will send a button."),
    "added": ("✅ «{title}» majburiy obunaga qo'shildi.", "✅ «{title}» добавлен в обязательную подписку.", "✅ “{title}” is now required."),
    "offer": ("«{title}» ni majburiy obunaga qo'shaymi?", "Добавить «{title}» в обязательную подписку?", "Require subscription to “{title}”?"),
    "offer_yes": ("📢 Ha, qo'sh", "📢 Да, добавить", "📢 Yes, add it"),
    "not_found": ("Topilmadi. Bot o'sha kanal yoki guruhda borligini va @username / ID to'g'riligini tekshiring.",
                  "Не найдено. Проверьте, что бот добавлен и @username / ID верны.", "Not found. Check that the bot is in it and the @username / id is right."),
    "forward_user": ("Guruhdagi oddiy xabarni uzatsangiz, Telegram guruhni ko'rsatmaydi. Guruhning @username yoki ID sini yuboring, yoki botni guruhga admin qilib qayta qo'shing.",
                     "По пересланному сообщению участника группу не узнать. Отправьте @username или ID группы.",
                     "A forwarded member message does not show the group. Send the group's @username or id."),
    "not_admin": ("Bot «{title}» da admin emas. Avval admin qiling, keyin qayta yuboring.", "Бот не админ в «{title}».", "The bot is not an admin in “{title}”."),
    "no_link": ("«{title}» uchun havola olib bo'lmadi. Botga «havola orqali taklif qilish» huquqini bering.",
                "Не удалось получить ссылку «{title}». Дайте боту право приглашать по ссылке.",
                "Could not get a link for “{title}”. Give the bot the invite-by-link right."),
    "full": ("Ko'pi bilan {limit} ta.", "Не больше {limit}.", "At most {limit}."),
    "broken": ("⚠️ Majburiy obunani «{title}» da tekshirib bo'lmadi. Bot hali admin ekanini tekshiring. Hozircha bu chat o'tkazib yuborilyapti.",
               "⚠️ Не удаётся проверить подписку в «{title}». Проверьте права бота. Пока чат пропускается.",
               "⚠️ Cannot check subscription in “{title}”. Check the bot's rights. The chat is skipped for now."),
}


def s(lang: str, key: str, **kwargs) -> str:
    row = _ROWS[key]
    return row[("uz", "ru", "en").index(lang) if lang in ("uz", "ru", "en") else 0].format(**kwargs)


def required(store) -> list[dict]:
    return store.growth.get("required", [])


def parse_ref(text: str) -> int | str | None:
    """"@name", "t.me/name" or a chat id; None when it is none of these."""
    text = (text or "").strip()
    if re.fullmatch(r"-\d{5,20}", text):
        return int(text)
    match = re.fullmatch(r"(?:@|(?:https?://)?t\.me/)([A-Za-z][A-Za-z0-9_]{3,31})/?", text)
    return "@" + match.group(1) if match else None


def gate_screen(assistant, tg: int, lang: str, chats: list[dict]) -> list:
    from app.bot.assistant import Out

    rows = [[("➕ " + chat["title"][:40], chat["link"])] for chat in chats]
    return [Out(tg, s(lang, "need"), buttons=rows + [[(s(lang, "check"), CHECK)]])]


def panel(assistant, tg: int, lang: str) -> list:
    from app.bot.assistant import Out
    from app.bot.texts import t

    chats = required(assistant.store)
    rows = [[(chat["title"][:40], chat["link"]), ("🗑", f"a:subs_del:{chat['id']}")] for chat in chats]
    rows += [[(s(lang, "add"), "a:subs_add")], [(t(lang, "b_back"), "a:panel")]]
    return [Out(tg, s(lang, "panel", count=len(chats), limit=MAX_CHATS), buttons=rows)]


def remove(assistant, chat_id: str) -> None:
    assistant.store.growth["required"] = [c for c in required(assistant.store) if str(c["id"]) != chat_id]
    assistant.flush()


def offer(assistant, admin_id: int, lang: str, chat_id: int, title: str) -> list:
    """A button an admin presses to require a chat the bot has just met."""
    from app.bot.assistant import Out

    if any(c["id"] == chat_id for c in required(assistant.store)):
        return []
    return [Out(admin_id, s(lang, "offer", title=title[:80]),
                buttons=[[(s(lang, "offer_yes"), f"a:subs_ref:{chat_id}")]])]


async def add_chat(bot, assistant, tg: int, ref) -> list:
    """Verify the chat with Telegram and require it. Only for admins."""
    from app.bot.assistant import Out

    if tg not in assistant.settings.admin_telegram_ids:
        return []
    user = await assistant.services.users.get_by_telegram_id(tg)
    lang = user.language_code if user else "uz"

    def again(key: str, **kw) -> list:  # keep waiting for a better one
        assistant._pending[tg] = ("sub_add", "")
        return [Out(tg, s(lang, key, **kw), buttons=[[("❌", "x:")]])]

    try:
        chat = await bot.get_chat(ref)
        if chat.type not in ("channel", "group", "supergroup"):
            return again("not_found")
    except Exception:
        log.info("required chat not found: %r", ref, exc_info=True)
        return again("not_found")
    title = (chat.title or "?")[:80]
    try:
        mine = await bot.get_chat_member(chat.id, assistant.bot_id)
        if mine.status not in ("creator", "administrator"):
            return again("not_admin", title=title)
    except Exception:
        return again("not_admin", title=title)
    if chat.username:
        link = f"https://t.me/{chat.username}"
    else:
        link = chat.invite_link
        if not link:
            try:  # an extra link: the chat's own links stay valid
                link = (await bot.create_chat_invite_link(chat.id)).invite_link
            except Exception:
                return again("no_link", title=title)
    chats = [c for c in required(assistant.store) if c["id"] != chat.id]
    if len(chats) >= MAX_CHATS:
        return [Out(tg, s(lang, "full", limit=MAX_CHATS))]
    assistant.store.growth["required"] = chats + [{"id": chat.id, "title": title, "link": link}]
    assistant._pending.pop(tg, None)
    assistant.flush()
    return [Out(tg, s(lang, "added", title=title))] + panel(assistant, tg, lang)


async def missing(bot, assistant, tg: int) -> list[dict]:
    """The required chats this person has not joined. Admins are never asked."""
    chats = required(assistant.store)
    if not chats or tg in assistant.settings.admin_telegram_ids:
        return []
    signature = tuple(c["id"] for c in chats)
    seen = assistant._subscribed.get(tg)
    if seen and seen[1] == signature and assistant._clock() - seen[0] < CACHE_SECONDS:
        return []
    absent = []
    for chat in chats:
        try:
            member = await bot.get_chat_member(chat["id"], tg)
        except Exception as error:
            if any(mark in str(error).lower() for mark in NOT_MEMBER_ERRORS):
                absent.append(chat)
            else:  # our problem (bot removed, chat deleted): do not lock everybody out
                await _warn(bot, assistant, chat)
            continue
        status = member.status
        if not (status in ("creator", "administrator", "member")
                or (status == "restricted" and getattr(member, "is_member", False))):
            absent.append(chat)
    if not absent:
        assistant._subscribed[tg] = (assistant._clock(), signature)
    return absent


async def _warn(bot, assistant, chat: dict) -> None:
    """Tell the admins, once a day per chat."""
    mark = (chat["id"], f"{assistant.local_now():%Y-%m-%d}")
    log.warning("cannot check subscription chat=%s", chat["id"])
    if mark in assistant._sub_warned:
        return
    assistant._sub_warned.add(mark)
    for admin in assistant.settings.admin_telegram_ids:
        try:
            await bot.send_message(admin, s("uz", "broken", title=chat["title"]))
        except Exception:
            log.info("could not warn admin=%s", admin)
