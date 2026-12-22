"""Thin aiogram 3 layer: Telegram updates in, `Assistant` results out."""
from __future__ import annotations

import logging

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.types import (BufferedInputFile, BusinessConnection, CallbackQuery, ErrorEvent, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputProfilePhotoStatic, KeyboardButton, LabeledPrice, Message,
                           PreCheckoutQuery, ReplyKeyboardMarkup)

from app.bot.assistant import PREMIUM_DAYS, Assistant, Out
from app.bot.texts import MENU, t
from app.security.telegram_auth import TelegramUser

log = logging.getLogger("storyai.bot")
router = Router()
router.message.filter(F.chat.type == ChatType.PRIVATE)
PAYLOAD = "premium30"


def _tg_user(tg) -> TelegramUser:
    return TelegramUser(id=tg.id, first_name=tg.first_name or "", last_name=tg.last_name, username=tg.username,
                        language_code=tg.language_code)


def _markup(out: Out):
    if out.buttons:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=label, callback_data=data) for label, data in row] for row in out.buttons])
    if out.menu:
        labels = list(MENU[out.menu].values())
        return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
            [KeyboardButton(text=x) for x in labels[i:i + 2]] for i in range(0, len(labels), 2)])
    return None


async def _edit_profile(bot: Bot, out: Out) -> bool:
    kind, value = out.profile
    try:
        if kind == "name":
            await bot.set_business_account_name(business_connection_id=out.profile_connection,
                                                first_name=value[0], last_name=value[1])
        elif kind == "bio":
            await bot.set_business_account_bio(business_connection_id=out.profile_connection, bio=value)
        else:
            data = await bot.download(value)
            photo = InputProfilePhotoStatic(photo=BufferedInputFile(data.read(), filename="profile.jpg"))
            await bot.set_business_account_profile_photo(business_connection_id=out.profile_connection, photo=photo)
    except Exception:
        log.exception("profile edit failed owner=%s kind=%s", out.chat_id, kind)
        return False
    return True


async def send(bot: Bot, outs: list[Out]) -> None:
    for out in outs:
        if out.profile:
            if not await _edit_profile(bot, out):
                out.text = out.fail
            if not out.text:  # a scheduled change that worked: nothing to say
                continue
        # plain text on purpose: customer and AI content is never interpreted as markup
        await bot.send_message(out.chat_id, out.text[:4000], reply_markup=_markup(out),
                               business_connection_id=out.connection_id or None)


def _can_reply(connection: BusinessConnection) -> bool:
    rights = getattr(connection, "rights", None)  # newer Bot API; older versions had `can_reply`
    return bool(rights.can_reply) if rights else bool(getattr(connection, "can_reply", False))


def _profile_rights(connection: BusinessConnection) -> tuple[str, ...]:
    rights = getattr(connection, "rights", None)
    names = {"name": "can_edit_name", "bio": "can_edit_bio", "photo": "can_edit_profile_photo"}
    return tuple(part for part, attr in names.items() if getattr(rights, attr, False))


async def _connect(bot: Bot, assistant: Assistant, connection: BusinessConnection, announce: bool = True) -> None:
    outs = await assistant.on_connection(_tg_user(connection.user), connection.id, connection.is_enabled,
                                         _can_reply(connection), _profile_rights(connection))
    assistant.save()
    if announce:
        await send(bot, outs)


@router.business_connection()
async def on_connection(connection: BusinessConnection, bot: Bot, assistant: Assistant):
    await _connect(bot, assistant, connection)


@router.business_message()
async def on_business_message(message: Message, bot: Bot, assistant: Assistant):
    connection_id = message.business_connection_id
    if assistant.store.by_connection(connection_id) is None:  # the connection update can be missed
        await _connect(bot, assistant, await bot.get_business_connection(connection_id), announce=False)
    sender = message.from_user
    if sender is None or sender.is_bot:
        return
    outs = await assistant.on_customer_message(
        connection_id, message.chat.id, sender.id, sender.full_name, message.text or message.caption or "",
        by_bot=message.sender_business_bot is not None, delay=assistant.settings.reply_delay_seconds)
    await send(bot, outs)
    assistant.save()


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery, assistant: Assistant):
    valid = (query.invoice_payload == PAYLOAD and query.currency == "XTR"
             and query.total_amount == assistant.settings.premium_stars)
    await query.answer(ok=valid, error_message=None if valid else "Please request a new invoice: /premium")


@router.message(F.successful_payment)
async def on_paid(message: Message, bot: Bot, assistant: Assistant):
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    outs = await assistant.grant_premium(user, message.successful_payment.telegram_payment_charge_id)
    assistant.save()  # before the confirmation: the purchase must not be lost
    await send(bot, outs)


@router.message(F.photo)
async def on_photo(message: Message, bot: Bot, assistant: Assistant):
    if message.from_user is None or message.from_user.is_bot:
        return
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    await send(bot, await assistant.on_photo(user, message.photo[-1].file_id))
    assistant.save()


@router.message()
async def on_message(message: Message, bot: Bot, assistant: Assistant):
    if message.from_user is None or message.from_user.is_bot:
        return
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    await send(bot, await assistant.on_text(user, message.text or ""))
    assistant.save()


@router.callback_query()
async def on_callback(callback: CallbackQuery, bot: Bot, assistant: Assistant):
    await callback.answer()
    user = await assistant.services.users.upsert_from_telegram(_tg_user(callback.from_user))
    if callback.data == "buy" and not user.is_banned:
        await bot.send_invoice(
            chat_id=user.telegram_id, title="Premium", description=t(user.language_code, "invoice", days=PREMIUM_DAYS),
            payload=PAYLOAD, currency="XTR", provider_token="",
            prices=[LabeledPrice(label="Premium", amount=assistant.settings.premium_stars)])
        return
    await send(bot, await assistant.on_button(user, callback.data or ""))
    assistant.save()


@router.errors()
async def on_error(event: ErrorEvent):
    log.error("update failed", exc_info=event.exception)
