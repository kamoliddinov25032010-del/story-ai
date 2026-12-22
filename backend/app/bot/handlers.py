"""Thin aiogram 3 layer: Telegram updates in, `Dialog` replies out."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import (BufferedInputFile, CallbackQuery, ErrorEvent, InlineKeyboardButton, InlineKeyboardMarkup,
                           KeyboardButton, Message, ReplyKeyboardMarkup)

from app.bot.dialog import Dialog, Reply
from app.bot.texts import MENU, t
from app.repositories import UserRecord
from app.security.telegram_auth import TelegramUser

log = logging.getLogger("storyai.bot")
router = Router()
router.message.filter(F.chat.type == ChatType.PRIVATE)
MESSAGE_LIMIT = 4000  # Telegram allows 4096 UTF-16 units; emoji take two


async def _load_user(tg, dialog: Dialog) -> UserRecord | None:
    if tg is None or tg.is_bot:
        return None
    return await dialog.services.users.upsert_from_telegram(TelegramUser(
        id=tg.id, first_name=tg.first_name or "", last_name=tg.last_name, username=tg.username,
        language_code=tg.language_code))


def _split(text: str) -> list[str]:
    parts = []
    while len(text) > MESSAGE_LIMIT:
        cut = text.rfind("\n", 0, MESSAGE_LIMIT)
        cut = cut if cut > 0 else MESSAGE_LIMIT
        parts.append(text[:cut])
        text = text[cut:].lstrip("\n")
    return parts + [text]


def _markup(reply: Reply, lang: str):
    if reply.buttons:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=data) for label, data in row] for row in reply.buttons])
    if reply.menu:
        labels = list(MENU[lang].values())
        return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
            [KeyboardButton(text=x) for x in labels[i:i + 2]] for i in range(0, len(labels), 2)])
    return None


async def _send(message: Message, reply: Reply, user: UserRecord) -> None:
    markup = _markup(reply, user.language_code)
    if reply.photo is not None:
        ext = "png" if reply.photo.startswith(b"\x89PNG") else "jpg"
        await message.answer_photo(BufferedInputFile(reply.photo, f"story.{ext}"), caption=reply.text, reply_markup=markup)
        return
    parts = _split(reply.text)
    for index, part in enumerate(parts):
        # plain text on purpose: user and AI content is never interpreted as markup
        await message.answer(part, reply_markup=markup if index == len(parts) - 1 else None)


@router.message()
async def on_message(message: Message, dialog: Dialog):
    user = await _load_user(message.from_user, dialog)
    if user is None:
        return
    async for reply in dialog.on_text(user, message.text or ""):
        await _send(message, reply, user)
    dialog.services.save()


@router.callback_query()
async def on_callback(callback: CallbackQuery, dialog: Dialog):
    await callback.answer()  # first: generation may take longer than Telegram allows for the answer
    user = await _load_user(callback.from_user, dialog)
    if user is None or callback.message is None or callback.message.chat.type != ChatType.PRIVATE:
        return
    async for reply in dialog.on_button(user, callback.data or ""):
        await _send(callback.message, reply, user)
    dialog.services.save()


@router.errors()
async def on_error(event: ErrorEvent):
    log.error("update failed", exc_info=event.exception)
    message = event.update.message or (event.update.callback_query and event.update.callback_query.message)
    if message:
        await message.answer(t("uz", "error"))
