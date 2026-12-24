"""User records. The bot keeps them in memory; LocalStore saves them to DATA_FILE."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Protocol

from app.security.telegram_auth import TelegramUser

SUPPORTED_LANGUAGES = {"uz", "ru", "en"}


def normalize_language(code: str | None) -> str:
    code = (code or "").lower()[:2]
    return code if code in SUPPORTED_LANGUAGES else "uz"


@dataclass
class UserRecord:
    id: str
    telegram_id: int
    first_name: str | None
    username: str | None
    language_code: str
    is_banned: bool = False


class UserRepository(Protocol):
    async def upsert_from_telegram(self, user: TelegramUser) -> UserRecord: ...
    async def get_by_telegram_id(self, telegram_id: int) -> UserRecord | None: ...
    async def set_language(self, telegram_id: int, language: str) -> None: ...
    async def set_banned(self, telegram_id: int, banned: bool) -> bool: ...


@dataclass
class InMemoryUserRepository:
    _by_tg: dict[int, UserRecord] = field(default_factory=dict)

    async def upsert_from_telegram(self, user: TelegramUser) -> UserRecord:
        existing = self._by_tg.get(user.id)
        if existing:
            existing.first_name, existing.username = user.first_name, user.username
            return existing
        rec = UserRecord(
            id=str(uuid.uuid4()),
            telegram_id=user.id,
            first_name=user.first_name,
            username=user.username,
            language_code=normalize_language(user.language_code),
        )
        self._by_tg[user.id] = rec
        return rec

    async def get_by_telegram_id(self, telegram_id: int) -> UserRecord | None:
        return self._by_tg.get(telegram_id)

    async def set_language(self, telegram_id: int, language: str) -> None:
        if language in SUPPORTED_LANGUAGES and telegram_id in self._by_tg:
            self._by_tg[telegram_id].language_code = language

    async def set_banned(self, telegram_id: int, banned: bool) -> bool:
        if telegram_id not in self._by_tg:
            return False
        self._by_tg[telegram_id].is_banned = banned
        return True
