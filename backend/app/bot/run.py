"""Run the bot with long polling:  python -m app.bot.run

Run exactly ONE bot instance per token (Telegram allows one polling consumer).
All data is kept in DATA_FILE (plus assistant.json next to it). A second process
using the same DATA_FILE is refused at startup, so the two files cannot be
overwritten by two writers.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import os
import signal
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, LabeledPrice, MenuButtonCommands

from app.bot import news, subscribe
from app.bot.assistant import Assistant, Out
from app.bot.plans import NAMES
from app.bot.store import AssistantStore
from app.bot.texts import t
from app.bot.handlers import groups, router, send
from app.bot.ui import INFO_LIMITS
from app.config import Settings, load_dotenv
from app.db import Database
from app.container import build_services
from app.miniapp.account import PAYLOAD, PREMIUM_DAYS, AccountApi
from app.miniapp.api import MiniApi
from app.miniapp.server import start as start_miniapp
from app.singleton import single_instance_lock

COMMANDS = [("start", "Menu"), ("stats", "📊 Statistika")]  # everything else is on the keyboard buttons


async def scheduler(bot: Bot, assistant: Assistant) -> None:
    while True:
        await asyncio.sleep(60)
        try:
            outs = await assistant.tick()
            assistant.save()  # the tick changes state too (reminders, rotations, reports)
            assistant.flush()  # the safety net for everything still unsaved
            for out in outs:  # one blocked chat must not stop the others
                try:
                    await send(bot, [out], assistant)
                except Exception:
                    logging.getLogger("storyai.bot").exception("scheduled send failed")
        except Exception:
            logging.getLogger("storyai.bot").exception("scheduler failed")


async def main() -> None:
    os.umask(0o077)  # data files hold customer messages: readable by the bot's own user only
    load_dotenv()
    settings = Settings.from_env()
    settings.validate_bot()
    logging.basicConfig(level=settings.log_level)
    log = logging.getLogger("storyai.bot")
    # httpx logs full request URLs at INFO; keep provider and API URLs out of the logs
    logging.getLogger("httpx").setLevel(logging.WARNING)

    lock = single_instance_lock(settings.data_file)
    if lock is None:
        log.error("another bot process already uses DATA_FILE=%s; stopping", settings.data_file)
        sys.exit(1)

    db = Database(settings.database_file) if settings.database_file else None  # JSON unless DATABASE_FILE is set
    services = build_services(settings, persist=True, db=db)
    if not services.ai.text_configured:
        log.warning("replies disabled: set TEXT_PROVIDER_* variables")
    store = AssistantStore(str(Path(settings.data_file).with_name("assistant.json")) if settings.data_file else "",
                           db=db)

    bot = Bot(settings.telegram_bot_token)
    dp = Dispatcher()
    assistant = dp["assistant"] = Assistant(services, settings, store)
    dp.include_routers(router, groups)
    me = await bot.me()  # fetched once: group messages need the bot's name and id, not an API call each
    assistant.bot_username, assistant.bot_id = me.username or "", me.id
    await bot.delete_webhook()  # polling does not work while a webhook is set
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS])
    await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    miniapp_port = os.environ.get("MINIAPP_PORT", "")
    if miniapp_port.isdecimal():  # the Mini App runs next to the bot and shares its store
        prices = {"start": 75, "plus": settings.premium_stars, "business": 400}
        loop = asyncio.get_running_loop()

        def on_loop(fn):
            # Mini App requests arrive on an HTTP thread; the store is only touched on the bot's loop
            done: concurrent.futures.Future = concurrent.futures.Future()

            def call():
                try:
                    done.set_result(fn())
                except BaseException as exc:
                    done.set_exception(exc)

            loop.call_soon_threadsafe(call)
            return done.result(timeout=60)

        async def deliver_one(out) -> None:
            try:  # send() itself warns the owner: the Mini App already said "sent"
                await send(bot, [out], assistant)
            except Exception:
                log.exception("sending an approved draft failed")

        def deliver(out) -> None:
            loop.create_task(deliver_one(out))  # runs on the loop: the sender is called there

        async def run_command(uid: int, text: str) -> None:
            try:
                user = await services.users.get_by_telegram_id(uid)
                if user is None or user.is_banned:
                    return
                await send(bot, [Out(uid, f"🪄 {text}")], assistant)
                outs = await assistant.agent_message(user, text)
                assistant.save()
                await send(bot, outs, assistant)
            except Exception:
                log.exception("a Mini App command failed")

        def command(uid: int, text: str) -> None:
            loop.create_task(run_command(uid, text))

        def premium(uid: int) -> bool:  # called from the HTTP thread
            async def look_up() -> bool:
                user = await services.users.get_by_telegram_id(uid)
                return user is not None and not user.is_banned and await assistant.is_premium(user)

            return asyncio.run_coroutine_threadsafe(look_up(), loop).result(timeout=60)

        def banned(uid: int) -> bool:
            async def look_up() -> bool:
                user = await services.users.get_by_telegram_id(uid)
                return user is not None and user.is_banned

            return asyncio.run_coroutine_threadsafe(look_up(), loop).result(timeout=60)

        def unsubscribed(uid: int) -> bool:
            return bool(asyncio.run_coroutine_threadsafe(
                subscribe.missing(bot, assistant, uid), loop).result(timeout=60))

        def info_limit(uid: int) -> int:
            async def look_up() -> int:
                user = await services.users.get_by_telegram_id(uid)
                return INFO_LIMITS[await services.usage.plan_for(user.id) if user else "free"]

            return asyncio.run_coroutine_threadsafe(look_up(), loop).result(timeout=60)

        async def invoice(uid: int, lang: str, plan: str, stars: int) -> str:
            return await bot.create_invoice_link(
                title=NAMES[plan], description=t(lang, "invoice", days=PREMIUM_DAYS), payload=PAYLOAD + plan,
                currency="XTR", provider_token="", prices=[LabeledPrice(label=NAMES[plan], amount=stars)])

        account = AccountApi(assistant, invoice,
                             lambda coro: asyncio.run_coroutine_threadsafe(coro, loop).result(timeout=90))
        start_miniapp(MiniApi(store, prices, runner=on_loop,
                              sender=assistant.send_draft, deliver=deliver, replier=assistant.answer_question,
                              premium=premium, banned=banned, unsubscribed=unsubscribed, local_now=assistant.local_now,
                              info_limit=info_limit, command=command, account=account, news=lambda: news.posts(assistant)),
                      settings.telegram_bot_token,
                      host=os.environ.get("MINIAPP_HOST", "0.0.0.0"), port=int(miniapp_port))
    task = asyncio.create_task(scheduler(bot, assistant))
    # Railway stops a container with SIGTERM: cancel this coroutine so the finally block below saves the data
    loop, main_task = asyncio.get_running_loop(), asyncio.current_task()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, main_task.cancel)
        except (NotImplementedError, RuntimeError):  # not available on this platform
            pass
    try:
        await dp.start_polling(bot)
    finally:
        task.cancel()
        assistant.flush()  # synchronous first: data is on disk even if the awaits below fail
        await services.ai.aclose()
        await bot.session.close()
        if db is not None:
            db.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except asyncio.CancelledError:  # a stop signal: the data was already saved in main()'s finally block
        pass
