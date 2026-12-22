"""Run the bot with long polling:  python -m app.bot.run

Run exactly ONE bot instance per token (Telegram allows one polling consumer).
No Mini App and no database are required: without Supabase the bot keeps its
data in DATA_FILE.
"""
from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, MenuButtonCommands

from app.bot.assistant import Assistant
from app.bot.store import AssistantStore
from app.bot.handlers import router, send
from app.config import Settings, load_dotenv
from app.container import build_services

COMMANDS = [("start", "Start"), ("setup", "Setup wizard"), ("guide", "Guide"), ("faq", "Ready answers"),
            ("feedback", "Send feedback"), ("info", "My information"), ("mode", "Reply mode"), ("status", "Status"),
            ("premium", "Premium"), ("report", "Daily report"), ("language", "Language"), ("paysupport", "Payment support"), ("help", "Help")]


async def scheduler(bot: Bot, assistant: Assistant) -> None:
    while True:
        await asyncio.sleep(60)
        try:
            outs = await assistant.tick()
            assistant.save()
            assistant.services.flush()
            for out in outs:  # one blocked chat must not stop the others
                try:
                    await send(bot, [out])
                except Exception:
                    logging.getLogger("storyai.bot").exception("scheduled send failed")
        except Exception:
            logging.getLogger("storyai.bot").exception("scheduler failed")


async def main() -> None:
    load_dotenv()
    settings = Settings.from_env()
    settings.validate_bot()
    logging.basicConfig(level=settings.log_level)
    log = logging.getLogger("storyai.bot")
    # httpx logs full request URLs at INFO, and the YouTube key is part of the URL
    logging.getLogger("httpx").setLevel(logging.WARNING)

    services = build_services(settings, persist=True)
    if not services.ai.text_configured:
        log.warning("replies disabled: set TEXT_PROVIDER_* variables")
    store = AssistantStore(str(Path(settings.data_file).with_name("assistant.json")) if settings.data_file else "")

    bot = Bot(settings.telegram_bot_token)
    dp = Dispatcher()
    assistant = dp["assistant"] = Assistant(services, settings, store)
    dp.include_router(router)
    await bot.delete_webhook()  # polling does not work while a webhook is set
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS])
    await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    task = asyncio.create_task(scheduler(bot, assistant))
    try:
        await dp.start_polling(bot)
    finally:
        task.cancel()
        services.flush()
        store.save()
        await services.ai.aclose()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
