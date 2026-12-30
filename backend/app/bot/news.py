"""📰 Yangiliklar: admins publish posts (text, video, photo, file, audio); everyone reads them.

Posts are kept in `store.growth["news"]` as JSON dicts:
{"id", "kind", "text", "entities", "file_id", "at"} — a post shipped with the code has "file"
(a name in bot/media) instead of "file_id" until Telegram has given it one.
"""
from __future__ import annotations

import uuid
from pathlib import Path

MEDIA_DIR = Path(__file__).resolve().parent / "media"
BUILTIN_VIDEO = "news.mp4"
BUILTIN_TEXT = ("🚀 AVTO javobberuvchi bilan boshlang!\n\nTelegram Business uchun AI yordamchi: mijoz yozganda "
                "siz band bo'lsangiz ham javob tayyor, nazorat esa sizda.")
KINDS = ("video", "photo", "animation", "document", "audio", "voice", "video_note", "text")
KEEP = 20  # posts stored
SHOWN = 5  # posts a reader gets at once

# key -> (uz, ru, en)
_ROWS = {
    "empty": ("📰 Hozircha yangilik yo'q.", "📰 Новостей пока нет.", "📰 No news yet."),
    "button": ("📰 Yangiliklar", "📰 Новости", "📰 News"),
    "panel": ("📰 Yangiliklar ({count})\n\n📣 — hammaga yuborish, 🗑 — o'chirish.",
              "📰 Новости ({count})\n\n📣 — отправить всем, 🗑 — удалить.",
              "📰 News ({count})\n\n📣 sends to everyone, 🗑 deletes."),
    "add": ("➕ Yangilik qo'shish", "➕ Добавить новость", "➕ Add news"),
    "ask": ("Yangilikni yuboring: video, rasm, fayl, audio yoki oddiy matn. Media ostiga matn (izoh) ham yozishingiz mumkin. Bitta xabarda bitta fayl.",
            "Пришлите новость: видео, фото, файл, аудио или текст. К медиа можно добавить подпись. Один файл в сообщении.",
            "Send the news: a video, photo, file, audio or text. Media can have a caption. One file per message."),
    "bad": ("Bu turdagi xabarni qo'sha olmayman. Video, rasm, fayl, audio yoki matn yuboring.",
            "Такой тип не поддерживается.", "That kind of message is not supported."),
    "preview": ("👆 Yangilik shunday ko'rinadi. Nima qilamiz?", "👆 Так выглядит новость. Что делать?", "👆 This is how it looks. What next?"),
    "send": ("📣 Qo'shish va hammaga yuborish", "📣 Добавить и отправить всем", "📣 Add and send to everyone"),
    "save": ("💾 Faqat bo'limga qo'shish", "💾 Только добавить в раздел", "💾 Only add to the section"),
    "cancel": ("❌ Bekor qilish", "❌ Отмена", "❌ Cancel"),
    "saved": ("✅ Yangilik qo'shildi.", "✅ Новость добавлена.", "✅ News added."),
    "confirm": ("Bu yangilik {count} kishiga yuborilsinmi?", "Отправить эту новость {count} пользователям?", "Send this post to {count} people?"),
    "yes": ("✅ Ha, yuborilsin", "✅ Да, отправить", "✅ Yes, send"),
    "older": ("⬅️ Oldingi yangiliklar", "⬅️ Предыдущие новости", "⬅️ Older news"),
    "turn_off": ("🔕 Yangilik xabarlarini o'chirish", "🔕 Не присылать новости", "🔕 Stop news messages"),
    "turn_on": ("🔔 Yangilik xabarlarini yoqish", "🔔 Присылать новости", "🔔 Send me news"),
    "state_on": ("🔔 Yangi e'lonlar sizga yuboriladi.", "🔔 Новые объявления будут приходить вам.", "🔔 New announcements will be sent to you."),
    "state_off": ("🔕 E'lonlar yuborilmaydi. Ularni shu bo'limda o'qing.", "🔕 Объявления не приходят. Читайте их в этом разделе.", "🔕 Announcements are not sent. Read them in this section."),
}


def s(lang: str, key: str, **kwargs) -> str:
    return _ROWS[key][("uz", "ru", "en").index(lang) if lang in ("uz", "ru", "en") else 0].format(**kwargs)


def posts(assistant) -> list[dict]:
    """Newest last. The video that came with the bot is put in once; deleting it keeps it deleted."""
    growth = assistant.store.growth
    if not growth.get("news_seeded") and (MEDIA_DIR / BUILTIN_VIDEO).is_file():
        growth["news_seeded"] = True
        growth["news"] = [{"id": "builtin", "kind": "video", "file": BUILTIN_VIDEO, "text": BUILTIN_TEXT,
                           "entities": [], "file_id": "", "at": assistant.now().isoformat()}] + growth.get("news", [])
        assistant.save()
    return growth.get("news", [])


def _find(assistant, post_id: str) -> dict | None:
    return next((p for p in posts(assistant) if p["id"] == post_id), None)


def _out(assistant, chat_id: int, post: dict):
    from app.bot.assistant import Out

    return Out(chat_id, post["text"], post=post)


def show(assistant, tg: int, lang: str, skip: int = 0) -> list:
    """SHOWN posts ending `skip` posts before the newest, then the buttons for older ones and announcements."""
    from app.bot.assistant import Out

    items = posts(assistant)
    if not items:
        return [Out(tg, s(lang, "empty"), menu=lang)]
    end = max(0, len(items) - max(0, skip))
    page = items[max(0, end - SHOWN):end]
    return [_out(assistant, tg, p) for p in page] + [controls(assistant, tg, lang, skip + len(page))]


def controls(assistant, tg: int, lang: str, shown: int):
    from app.bot.assistant import Out

    off = assistant.store.owner(tg).news_off
    rows = [[(s(lang, "older"), f"nw:{shown}")]] if shown < len(posts(assistant)) else []
    rows.append([(s(lang, "turn_on" if off else "turn_off"), "nw:on" if off else "nw:off")])
    return Out(tg, s(lang, "state_off" if off else "state_on"), buttons=rows)


def button(assistant, tg: int, lang: str, value: str) -> list:
    if value in ("on", "off"):
        assistant.store.owner(tg).news_off = value == "off"
        return [controls(assistant, tg, lang, len(posts(assistant)))]
    return show(assistant, tg, lang, int(value) if value.isdecimal() else 0)


def title(post: dict) -> str:
    icon = {"video": "🎬", "photo": "🖼", "text": "📝", "audio": "🎵", "voice": "🎤"}.get(post["kind"], "📎")
    words = " ".join(post["text"].split())
    return f"{icon} {words[:30] or post['at'][:10]}"


def panel(assistant, tg: int, lang: str) -> list:
    from app.bot.assistant import Out
    from app.bot.texts import t

    items = posts(assistant)
    rows = [[(title(p), f"a:news_view:{p['id']}"), ("📣", f"a:news_resend:{p['id']}"), ("🗑", f"a:news_del:{p['id']}")]
            for p in reversed(items)]
    rows += [[(s(lang, "add"), "a:news_add")], [(t(lang, "b_back"), "a:panel")]]
    return [Out(tg, s(lang, "panel", count=len(items)), buttons=rows)]


def draft_received(assistant, tg: int, lang: str, kind: str, file_id: str, text: str, entities: list) -> list:
    """What the admin sent is shown back before anything is published."""
    from app.bot.assistant import Out

    if kind not in KINDS or (kind == "text" and not text.strip()) or (kind != "text" and not file_id):
        assistant._pending[tg] = ("news", "")
        return [Out(tg, s(lang, "bad"), buttons=[[(s(lang, "cancel"), "x:")]])]
    post = {"id": uuid.uuid4().hex[:10], "kind": kind, "file_id": file_id, "text": text, "entities": entities,
            "at": assistant.now().isoformat()}
    assistant._pending.pop(tg, None)
    assistant._news_draft[tg] = post
    return [_out(assistant, tg, post), Out(tg, s(lang, "preview"), buttons=[
        [(s(lang, "send"), "a:news_send")], [(s(lang, "save"), "a:news_save")], [(s(lang, "cancel"), "a:news")]])]


async def audience(assistant) -> list[int]:
    """Everyone who has ever used the bot, except the banned and those who switched news off."""
    ids = []
    for telegram_id in list(assistant.store.owners):
        record = await assistant.services.users.get_by_telegram_id(telegram_id)
        if record and not record.is_banned and not assistant.store.owners[telegram_id].news_off:
            ids.append(telegram_id)
    return ids


async def _broadcast(assistant, tg: int, lang: str, post: dict):
    from app.bot.assistant import Out
    from app.bot.texts import t

    return Out(tg, t(lang, "sent_count", sent="{sent}", total="{total}"),
               broadcast=(await audience(assistant), ""), post=post)


async def admin(assistant, tg: int, lang: str, action: str, rest: str) -> list:
    """Buttons of the admin panel. The caller has checked that `tg` is an admin."""
    from app.bot.assistant import Out

    if action == "news_add":
        return assistant._ask(tg, lang, "news", s(lang, "ask"))
    if action in ("news_send", "news_save"):
        post = assistant._news_draft.pop(tg, None)  # taken at once: a second press does nothing
        if post is None:
            return panel(assistant, tg, lang)
        growth = assistant.store.growth
        growth["news"] = (posts(assistant) + [post])[-KEEP:]
        assistant.flush()
        saved = [Out(tg, s(lang, "saved"))]
        return saved + ([await _broadcast(assistant, tg, lang, post)] if action == "news_send" else panel(assistant, tg, lang))
    assistant._news_draft.pop(tg, None)
    post = _find(assistant, rest)
    if post is not None:
        if action == "news_view":
            return [_out(assistant, tg, post)]
        if action == "news_del":
            assistant.store.growth["news"] = [p for p in posts(assistant) if p["id"] != rest]
            assistant.flush()
        elif action == "news_resend":
            return [_out(assistant, tg, post), Out(tg, s(lang, "confirm", count=len(await audience(assistant))), buttons=[
                [(s(lang, "yes"), f"a:news_go:{rest}")], [(s(lang, "cancel"), "a:news")]])]
        elif action == "news_go":
            return [await _broadcast(assistant, tg, lang, post)]
    return panel(assistant, tg, lang)
