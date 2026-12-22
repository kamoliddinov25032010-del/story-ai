"""Run the bot with long polling:  python -m app.bot.run

Run exactly ONE bot instance per token (Telegram allows one polling consumer).
No Mini App and no database are required: without Supabase the bot keeps its
data in DATA_FILE.
"""
from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand, MenuButtonCommands

from app.bot.dialog import Dialog
from app.bot.handlers import router
from app.config import Settings, load_dotenv
from app.container import build_services

COMMANDS = [("start", "Start"), ("ideas", "Story ideas"), ("text", "Text"), ("image", "Image"), ("video", "Video search"),
            ("history", "History"), ("settings", "Settings"), ("language", "Language"), ("premium", "Plans"),
            ("cancel", "Cancel"), ("help", "Help")]


async def main() -> None:
    load_dotenv()
    settings = Settings.from_env()
    settings.validate_bot()
    logging.basicConfig(level=settings.log_level)
    log = logging.getLogger("storyai.bot")
    # httpx logs full request URLs at INFO, and the YouTube key is part of the URL
    logging.getLogger("httpx").setLevel(logging.WARNING)

    services = build_services(settings, persist=True)
    for ready, name, variables in (
        (services.ai.text_configured, "ideas/text", "TEXT_PROVIDER_*"),
        (services.images.configured, "images", "IMAGE_PROVIDER_*"),
        (services.videos.configured, "video search", "YOUTUBE_API_KEY"),
    ):
        if not ready:
            log.warning("%s disabled: set %s in .env", name, variables)

    bot = Bot(settings.telegram_bot_token)
    dp = Dispatcher()
    dp["dialog"] = Dialog(services, settings)
    dp.include_router(router)
    await bot.delete_webhook()  # polling does not work while a webhook is set
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS])
    await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    try:
        await dp.start_polling(bot)
    finally:
        await services.images.drain()
        services.save()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
