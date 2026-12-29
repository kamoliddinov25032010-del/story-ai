"""Thin aiogram 3 layer: Telegram updates in, `Assistant` results out."""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import (BufferedInputFile, BusinessConnection, CallbackQuery, ChatPermissions, ChatMemberUpdated, ErrorEvent, InlineKeyboardButton,
                           InlineKeyboardMarkup, InputProfilePhotoStatic, KeyboardButton, LabeledPrice, Message,
                           PreCheckoutQuery, ReplyKeyboardMarkup, ReplyParameters, FSInputFile, WebAppInfo)

from app.bot.store import answers_by_day, total_answers
from app.bot.assistant import PREMIUM_DAYS, Assistant, Out
from app.bot import news, profiles, subscribe
from app.bot.plans import NAMES, SOLD
from app.bot.texts import ADMIN_LABEL, MENU, menu_action, t
from app.bot.ui_texts import SECTIONS, TOP_ACTIONS
from app.config import miniapp_url
from app.security.telegram_auth import TelegramUser

log = logging.getLogger("storyai.bot")
from aiogram.types import InlineQuery, InlineQueryResultArticle, InputTextMessageContent

router = Router()
router.message.filter(F.chat.type == ChatType.PRIVATE)
PAYLOAD = "sub:"  # followed by the plan
groups = Router()
GROUP_TYPES = {ChatType.GROUP, ChatType.SUPERGROUP}
groups.message.filter(F.chat.type.in_(GROUP_TYPES))
groups.edited_message.filter(F.chat.type.in_(GROUP_TYPES))


def _tg_user(tg) -> TelegramUser:
    return TelegramUser(id=tg.id, first_name=tg.first_name or "", last_name=tg.last_name, username=tg.username,
                        language_code=tg.language_code)


def _markup(out: Out, featured: tuple = ()):
    if out.buttons:
        return InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=label, url=data) if data.startswith("https://")
             else InlineKeyboardButton(text=label, callback_data=data) for label, data in row] for row in out.buttons])
    if out.menu:
        names = MENU[out.menu]
        # top layer: the Mini App and the most needed buttons first, then the categories
        # the business profile's own buttons come right after the Mini App; nothing is dropped
        layer = SECTIONS[out.section] if out.section else tuple(dict.fromkeys(
            ("miniapp", *featured, *TOP_ACTIONS, *SECTIONS)))
        url = miniapp_url()
        buttons = [KeyboardButton(text=names[action], web_app=WebAppInfo(url=url)) if action == "miniapp"
                   else KeyboardButton(text=names[action])
                   for action in layer if action != "miniapp" or url]
        if out.section:
            buttons.append(KeyboardButton(text=names["back"]))
        elif out.admin:
            buttons.append(KeyboardButton(text=ADMIN_LABEL[out.menu]))
        return ReplyKeyboardMarkup(resize_keyboard=True, is_persistent=True, keyboard=[
            buttons[i:i + 2] for i in range(0, len(buttons), 2)])
    return None


async def _edit_profile(bot: Bot, out: Out) -> bool:
    kind, value = out.profile
    try:
        if kind == "name":
            await bot.set_business_account_name(business_connection_id=out.profile_connection,
                                                first_name=value[0], last_name=value[1])
        elif kind == "username":
            await bot.set_business_account_username(business_connection_id=out.profile_connection, username=value)
        elif kind == "photo_remove":
            await bot.remove_business_account_profile_photo(business_connection_id=out.profile_connection)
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


async def _send_post(bot: Bot, chat_id: int, post: dict, assistant: Assistant | None) -> None:
    """One news post. A file shipped with the bot is uploaded once, then reused by its Telegram id."""
    kind, text, entities = post["kind"], post["text"], post.get("entities") or None
    if kind == "text":
        await bot.send_message(chat_id, text[:4096], entities=entities)
        return
    media = post.get("file_id") or FSInputFile(str(news.MEDIA_DIR / post["file"]))
    extra = {} if kind == "video_note" else {"caption": text[:1024] or None, "caption_entities": entities}
    sent = await getattr(bot, f"send_{kind}")(chat_id, media, **extra)
    if not post.get("file_id"):
        uploaded = getattr(sent, kind, None)
        if uploaded is not None:
            post["file_id"] = uploaded.file_id
            if assistant is not None:
                assistant.save()


async def _broadcast(bot: Bot, chat_ids: list[int], text: str, post: dict | None = None,
                     assistant: Assistant | None = None) -> int:
    sent = 0
    for chat_id in chat_ids:
        for _ in range(2):
            try:
                if post:
                    await _send_post(bot, chat_id, post, assistant)
                else:
                    await bot.send_message(chat_id, text[:4000])
                sent += 1
                break
            except Exception as error:
                wait = getattr(error, "retry_after", None)  # Telegram asks to slow down
                if not wait:  # blocked the bot, deleted account, ...
                    break
                await asyncio.sleep(wait)
        await asyncio.sleep(0.05)  # stay under Telegram's bulk limit
    return sent


async def _is_admin(bot: Bot, chat_id: int, user_id: int) -> bool:
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except Exception:
        return False
    return member.status in ("creator", "administrator")


async def _moderate(bot: Bot, out: Out, assistant: Assistant | None) -> None:
    """Perform a group action, only while its owner is still an admin of the group."""
    kind, *args = out.mod
    try:
        if not await _is_admin(bot, out.chat_id, out.actor):
            raise PermissionError("owner is not a group admin")
        if kind == "delete":
            await bot.delete_message(out.chat_id, args[0])
        elif kind == "purge":
            ids = args[0]
            for start in range(0, len(ids), 100):  # Telegram takes 100 per call
                await bot.delete_messages(out.chat_id, ids[start:start + 100])
            group = assistant.store.groups.get(out.chat_id) if assistant else None
            if group:  # forgotten only once Telegram accepted it, so a failed cleaning can be retried
                gone = set(ids)
                group.recent = [row for row in group.recent if row[0] not in gone]
                assistant.save()
        elif kind == "mute":
            await bot.restrict_chat_member(out.chat_id, args[0], ChatPermissions(can_send_messages=False),
                                           until_date=timedelta(minutes=args[1]))
        elif kind == "pin":
            await bot.pin_chat_message(out.chat_id, args[0])
        elif kind == "edit":
            await bot.edit_message_text(text=out.text, chat_id=out.chat_id, message_id=args[0])
        elif kind == "leave":
            await bot.leave_chat(out.chat_id)
        elif kind == "post":
            sent = await bot.send_message(out.chat_id, out.text)
            group = assistant.store.groups.get(out.chat_id) if assistant else None
            if group:
                group.last_post = sent.message_id
                assistant.save()
    except Exception:
        log.warning("group action %s failed chat=%s", kind, out.chat_id, exc_info=True)
        try:
            await bot.send_message(out.actor, out.fail)
        except Exception:
            log.info("could not tell owner=%s", out.actor)


async def _refund(bot: Bot, out: Out, assistant: Assistant | None) -> None:
    """Return Telegram Stars, then revoke the plan. The plan stays if Telegram refuses."""
    _, user_id, charge_id = out.mod
    try:
        await bot.refund_star_payment(user_id=user_id, telegram_payment_charge_id=charge_id)
    except Exception:
        log.exception("star refund failed user=%s", user_id)
        await bot.send_message(out.actor, out.fail)
        return
    if assistant is None:
        return
    record = await assistant.services.users.get_by_telegram_id(user_id)
    if record is not None:
        await assistant.services.usage.set_plan(record.id, "free", None)
    for entry in assistant.store.payment_log:
        if entry.get("charge") == charge_id:
            entry["refunded"] = True
    assistant.flush()


def _featured(out: Out, assistant: Assistant | None) -> tuple:
    """Main-keyboard emphasis for the owner's business profile; customer messages keep the plain layout."""
    if assistant is None or out.connection_id or not out.menu:
        return ()
    owner = assistant.store.owners.get(out.chat_id)
    return profiles.featured(owner.profile) if owner else ()


async def _warn_undelivered(bot: Bot, out: Out, assistant: Assistant | None) -> None:
    """A message for a customer did not arrive: give the owner the text, so it can be sent by hand."""
    owner_id, lang = out.actor, "uz"
    try:
        if assistant is not None:
            if not owner_id:
                owner = assistant.store.by_connection(out.connection_id)
                owner_id = owner.telegram_id if owner else 0
            user = await assistant.services.users.get_by_telegram_id(owner_id)
            lang = user.language_code if user else lang
        if owner_id:
            await bot.send_message(owner_id, t(lang, "send_failed", text=out.text)[:4000])
    except Exception:
        log.exception("could not warn owner=%s about a failed send", owner_id)


async def send(bot: Bot, outs: list[Out], assistant: Assistant | None = None) -> None:
    undelivered = False
    for out in outs:
        if out.confirm and undelivered:  # never say "sent" after a failed send
            continue
        if out.mod and out.mod[0] == "refund":
            await _refund(bot, out, assistant)
            continue
        if out.mod and out.mod[0] == "require":
            if assistant is not None:
                await send(bot, await subscribe.add_chat(bot, assistant, out.actor, out.mod[1]), assistant)
            continue
        if out.mod:
            await _moderate(bot, out, assistant)
            continue
        if out.broadcast:
            chat_ids, body = out.broadcast
            out.text = out.text.format(sent=await _broadcast(bot, chat_ids, body, out.post, assistant),
                                       total=len(chat_ids))
        elif out.post:
            try:
                await _send_post(bot, out.chat_id, out.post, assistant)
            except Exception:  # one broken post must not stop the rest
                log.exception("a news post could not be sent")
            continue
        if out.profile:
            if not await _edit_profile(bot, out):
                out.text = out.fail
            if not out.text:  # a scheduled change that worked: nothing to say
                continue
        if out.video:  # the intro: a failed upload must not stop the welcome message that follows
            try:
                await bot.send_video(out.chat_id, FSInputFile(out.video), caption=out.text[:1024] or None)
            except Exception:
                log.exception("the intro video could not be sent")
            continue
        if out.document:
            name, content = out.document
            await bot.send_document(out.chat_id, BufferedInputFile(content, filename=name), caption=out.text)
            continue
        # plain text on purpose: customer and AI content is never interpreted as markup
        try:
            await bot.send_message(out.chat_id, out.text[:4000], reply_markup=_markup(out, _featured(out, assistant)),
                                   business_connection_id=out.connection_id or None,
                                   reply_parameters=ReplyParameters(message_id=out.reply_to,
                                                                    allow_sending_without_reply=True)
                                   if out.reply_to else None)
        except Exception:
            # a customer message: sent for the owner, or the owner's own answer into a group
            if not (out.connection_id or (out.actor and out.actor != out.chat_id)):
                raise
            log.exception("a message to a customer was not delivered")
            undelivered = True
            await _warn_undelivered(bot, out, assistant)


def _can_reply(connection: BusinessConnection) -> bool:
    rights = getattr(connection, "rights", None)  # newer Bot API; older versions had `can_reply`
    return bool(rights.can_reply) if rights else bool(getattr(connection, "can_reply", False))


def _profile_rights(connection: BusinessConnection) -> tuple[str, ...]:
    rights = getattr(connection, "rights", None)
    names = {"name": "can_edit_name", "bio": "can_edit_bio", "photo": "can_edit_profile_photo",
             "username": "can_edit_username"}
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
        try:
            await _connect(bot, assistant, await bot.get_business_connection(connection_id), announce=False)
        except Exception:
            log.exception("could not load business connection %s; the message is still processed", connection_id)
    sender = message.from_user
    if sender is None or sender.is_bot:
        return
    outs = await assistant.on_customer_message(
        connection_id, message.chat.id, sender.id, sender.full_name, message.text or message.caption or "",
        by_bot=message.sender_business_bot is not None, delay=assistant.settings.reply_delay_seconds,
        kind=message.content_type)
    assistant.flush()  # drafts, questions and history are written now, not on the throttled schedule
    await send(bot, outs, assistant)


@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery, assistant: Assistant):
    plan = query.invoice_payload.removeprefix(PAYLOAD)
    valid = (plan in SOLD and query.currency == "XTR" and query.total_amount == assistant.price(plan))
    if valid:
        user = await assistant.services.users.upsert_from_telegram(_tg_user(query.from_user))
        valid = not user.is_banned and await assistant.can_take(user, plan)
    await query.answer(ok=valid, error_message=None if valid else "Open the plans screen and try again.")


@router.message(F.successful_payment)
async def on_paid(message: Message, bot: Bot, assistant: Assistant):
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    payment = message.successful_payment
    plan = payment.invoice_payload.removeprefix(PAYLOAD)
    if plan not in SOLD:  # pre-checkout accepts only sold plans; a paid unknown plan needs a look
        logging.getLogger("storyai.bot").error("paid unknown plan %r by %s, granting Pro", plan, user.telegram_id)
        plan = "pro"
    outs = await assistant.grant_premium(user, payment.telegram_payment_charge_id, plan, payment.total_amount)
    assistant.flush()  # before the confirmation: the purchase must not be lost
    await send(bot, outs)


async def _gate(bot: Bot, assistant: Assistant, user, payload: str = "") -> bool:
    """True (and the join screen is sent) while a required channel or group is not joined."""
    if user.is_banned:
        return False  # the usual "banned" answer follows
    chats = await subscribe.missing(bot, assistant, user.telegram_id)
    if not chats:
        return False
    if payload:
        assistant._start_payload[user.telegram_id] = payload
    await send(bot, subscribe.gate_screen(assistant, user.telegram_id, user.language_code, chats))
    return True


async def _on_news_input(bot: Bot, message: Message, assistant: Assistant, user) -> bool:
    """The admin was asked for a news post and this message is it."""
    tg = user.telegram_id
    if tg not in assistant.settings.admin_telegram_ids or assistant._pending.get(tg, ("", ""))[0] != "news":
        return False
    text = message.text or ""
    if text and (text.startswith("/") or menu_action(text)):
        return False  # a command or a menu button: leave the question
    kind, file_id = "text" if text else "", ""
    # animation before document: Telegram fills both for a GIF
    for name in ("animation", "video", "photo", "document", "audio", "voice", "video_note"):
        media = getattr(message, name, None)
        if media:
            kind, file_id = name, (media[-1] if name == "photo" else media).file_id
            break
    entities = [e.model_dump(mode="json", exclude_none=True)
                for e in (message.entities if text else message.caption_entities) or []]
    await send(bot, news.draft_received(assistant, tg, user.language_code, kind, file_id,
                                        text or message.caption or "", entities), assistant)
    return True


def _forwarded_chat(message: Message):
    """The channel (or anonymous-admin group) a forwarded message came from."""
    origin = message.forward_origin
    return (getattr(origin, "chat", None) or getattr(origin, "sender_chat", None)) if origin else None


async def _on_admin_forward(bot: Bot, message: Message, assistant: Assistant, user) -> bool:
    """An admin forwards a post into the bot: add it to the required list, or offer to."""
    tg = user.telegram_id
    if tg not in assistant.settings.admin_telegram_ids or not message.forward_origin:
        return False
    chat = _forwarded_chat(message)
    waiting = assistant._pending.get(tg, ("", ""))[0]
    if waiting == "sub_add":
        if chat is None:
            await send(bot, [Out(tg, subscribe.s(user.language_code, "forward_user"))])
        else:
            await send(bot, await subscribe.add_chat(bot, assistant, tg, chat.id), assistant)
        return True
    owner = assistant.store.owner(tg)
    busy = waiting or owner.setup_step >= 0 or tg in assistant._waiting_info or tg in assistant._chatting \
        or tg in assistant._agent or tg in assistant._waiting_feedback or tg in assistant._waiting_photo \
        or tg in assistant._waiting_faq
    if chat is None or chat.type != "channel" or busy:
        return False
    outs = subscribe.offer(assistant, tg, user.language_code, chat.id, chat.title or "?")
    await send(bot, outs, assistant)
    return bool(outs)


@router.message(F.photo)
async def on_photo(message: Message, bot: Bot, assistant: Assistant):
    if message.from_user is None or message.from_user.is_bot:
        return
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    if await _gate(bot, assistant, user) or await _on_news_input(bot, message, assistant, user) \
            or await _on_admin_forward(bot, message, assistant, user):
        return
    outs = await assistant.on_photo(user, message.photo[-1].file_id)
    assistant.save()
    await send(bot, outs)


STATS_TITLES = {"uz": ("So'nggi 7 kun", "Jami javob"), "ru": ("Последние 7 дней", "Всего ответов"),
                "en": ("Last 7 days", "Total replies")}


@router.message(F.chat.type == "private", Command("stats"))
async def on_stats(message: Message, bot: Bot, assistant: Assistant):
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    if user.is_banned or await _gate(bot, assistant, user):
        return
    owner = assistant.store.owner(user.telegram_id)
    title, total = STATS_TITLES.get(user.language_code, STATS_TITLES["en"])
    days = sorted(answers_by_day(owner).items())[-7:]
    top = max([count for _, count in days] + [1])
    rows = [f"{day[5:]}  {'▇' * round(count * 10 / top)} {count}" for day, count in days]
    await message.answer("\n".join([f"📊 {title}", "", *(rows or ["—"]), "", f"{total}: {total_answers(owner)}"]))
    if user.telegram_id in assistant.settings.admin_telegram_ids:  # /stats is also an admin command
        await send(bot, await assistant.on_text(user, "/stats"), assistant)


@router.inline_query()
async def on_inline(query: InlineQuery, assistant: Assistant):
    """@botname keyword in any chat: the owner's ready-made answers, sent as their own message."""
    rows = [] if await subscribe.missing(query.bot, assistant, query.from_user.id) else \
        assistant.inline_results(query.from_user.id, query.query)
    results = [InlineQueryResultArticle(
        id=str(index), title=keyword[:60], description=answer[:100],
        input_message_content=InputTextMessageContent(message_text=answer[:4000]))
        for index, (keyword, answer) in enumerate(rows)]
    await query.answer(results, cache_time=0, is_personal=True)


@router.message()
async def on_message(message: Message, bot: Bot, assistant: Assistant):
    if message.from_user is None or message.from_user.is_bot:
        return
    try:  # "yozmoqda..." animatsiyasi; u chiqmasa ham javob ketaveradi
        await bot.send_chat_action(message.chat.id, "typing")
    except Exception:
        pass
    user = await assistant.services.users.upsert_from_telegram(_tg_user(message.from_user))
    text = message.text or ""
    parts = text.split(maxsplit=1)
    payload = parts[1] if len(parts) == 2 and parts[0] == "/start" else ""
    if await _gate(bot, assistant, user, payload) or await _on_news_input(bot, message, assistant, user) \
            or await _on_admin_forward(bot, message, assistant, user):
        return
    outs = await assistant.on_text(user, text)
    assistant.save()  # after the change, so it is not lost if the bot restarts
    await send(bot, outs, assistant)


# screens that open one from another: the next one takes the place of the previous message
PANEL_PREFIXES = {"pf", "gd", "p", "bt", "hours", "qa", "qd", "g", "a", "pz", "ci"}


async def _replace_panel(callback: CallbackQuery, data: str, outs: list[Out]) -> bool:
    if data.partition(":")[0] not in PANEL_PREFIXES or len(outs) != 1 or callback.message is None:
        return False
    out = outs[0]
    if not out.buttons or out.menu or out.profile or out.broadcast or out.document or out.mod or out.post or out.chat_id != callback.from_user.id:
        return False
    try:
        await callback.message.edit_text(out.text[:4000], reply_markup=_markup(out))
    except Exception:  # an old or unchanged message cannot be edited: send a new one instead
        return False
    return True


@router.callback_query()
async def on_callback(callback: CallbackQuery, bot: Bot, assistant: Assistant):
    await callback.answer()
    user = await assistant.services.users.upsert_from_telegram(_tg_user(callback.from_user))
    prefix, _, plan = (callback.data or "").partition(":")
    if callback.data == subscribe.CHECK:
        if not await _gate(bot, assistant, user):
            payload = assistant._start_payload.pop(user.telegram_id, "")
            await send(bot, await assistant.on_text(user, f"/start {payload}".strip()), assistant)
            assistant.save()
        return
    if await _gate(bot, assistant, user):
        return
    if prefix == "buy" and plan in SOLD and not user.is_banned:
        if not await assistant.can_take(user, plan):
            await send(bot, [Out(user.telegram_id, t(user.language_code, "higher_active"))])
            return
        await bot.send_invoice(
            chat_id=user.telegram_id, title=NAMES[plan],
            description=t(user.language_code, "invoice", days=PREMIUM_DAYS),
            payload=PAYLOAD + plan, currency="XTR", provider_token="",
            prices=[LabeledPrice(label=NAMES[plan], amount=assistant.price(plan))])
        return
    data = callback.data or ""
    outs = await assistant.on_button(user, data)
    assistant.save()
    if not await _replace_panel(callback, data, outs):
        await send(bot, outs, assistant)


@router.errors()
async def on_error(event: ErrorEvent):
    log.error("update failed", exc_info=event.exception)


@groups.my_chat_member(F.chat.type.in_(GROUP_TYPES | {ChatType.CHANNEL}))
async def on_membership(event: ChatMemberUpdated, bot: Bot, assistant: Assistant):
    status = event.new_chat_member.status
    if status in ("left", "kicked"):
        assistant.remove_group(event.chat.id)
        assistant.save()
        return
    if event.old_chat_member.status not in ("left", "kicked") or event.from_user.is_bot:
        return  # a change of rights, not a new addition
    user = await assistant.services.users.upsert_from_telegram(_tg_user(event.from_user))
    if user.telegram_id in assistant.settings.admin_telegram_ids:
        try:
            await send(bot, subscribe.offer(assistant, user.telegram_id, user.language_code, event.chat.id,
                                            event.chat.title or "?"))
        except Exception:
            log.info("could not offer a required chat to admin=%s", user.telegram_id)
    if event.chat.type == ChatType.CHANNEL:
        outs = [Out(user.telegram_id, t(user.language_code, "channel_hint"))]
    else:
        outs = await assistant.add_group(user, event.chat.id, event.chat.title or "?")
    assistant.save()
    try:
        await send(bot, outs)
    except Exception:  # the person may never have started the bot
        log.info("could not message user=%s about a new chat", user.telegram_id)


async def _enforce(bot: Bot, message: Message, assistant: Assistant, sender, text: str, edited: bool = False) -> bool:
    group = await assistant.moderated_group(message.chat.id)
    if group is None:
        return False
    kind = assistant.violation(group, sender.id, text, edited)
    if not kind or await _is_admin(bot, message.chat.id, sender.id):  # admins are never punished
        return False
    assistant.save()
    await send(bot, await assistant.punish(group, message.message_id, sender.id, sender.full_name, kind), assistant)
    return True


async def _on_service(bot: Bot, message: Message, assistant: Assistant) -> None:
    group = await assistant.moderated_group(message.chat.id)
    if group is None:
        return
    if group.clean:
        await send(bot, [Out(group.chat_id, "", mod=("delete", message.message_id), actor=group.owner_id,
                             fail=t("uz", "mod_failed", title=group.title))], assistant)
    names = [m.full_name for m in message.new_chat_members or [] if not m.is_bot]
    await send(bot, assistant.welcome(group, names))


@groups.edited_message()
async def on_group_edit(message: Message, bot: Bot, assistant: Assistant):
    sender = message.from_user
    if sender and not sender.is_bot and not message.sender_chat:
        await _enforce(bot, message, assistant, sender, message.text or message.caption or "", edited=True)


@groups.message()
async def on_group_message(message: Message, bot: Bot, assistant: Assistant):
    author = message.from_user.id if message.from_user else 0
    if assistant.note_group_message(message.chat.id, message.message_id, author):
        assistant.save()
    if message.new_chat_members or message.left_chat_member:
        await _on_service(bot, message, assistant)
        return
    sender = message.from_user
    # anonymous admins, channel posts and other bots are not answered
    if sender is None or sender.is_bot or message.sender_chat or message.is_automatic_forward:
        return
    text = message.text or message.caption or ""
    words = text.split()
    me_name = assistant.bot_username
    if words and words[0].casefold() in ("/connect", f"/connect@{me_name}".casefold()):
        member = await bot.get_chat_member(message.chat.id, sender.id)
        if member.status in ("creator", "administrator"):
            user = await assistant.services.users.upsert_from_telegram(_tg_user(sender))
            outs = await assistant.add_group(user, message.chat.id, message.chat.title or "?")
            assistant.save()
            await send(bot, outs)
        return
    if await _enforce(bot, message, assistant, sender, text):
        return
    if text.startswith("/"):
        return
    replied = message.reply_to_message
    addressed = f"@{me_name}".casefold() in text.casefold() or bool(
        replied and replied.from_user and replied.from_user.id == assistant.bot_id)
    outs = await assistant.on_group_message(message.chat.id, message.message_id, sender.id, sender.full_name,
                                            text, addressed)
    assistant.save()
    await send(bot, outs)
