"""User persistence behind a small interface.

InMemoryUserRepository is for tests/local dev only. SupabaseUserRepository talks
to PostgREST with the service-role key (server side only). It has NOT been run
against a live Supabase project yet; see docs/known-limitations.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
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


class SupabaseUserRepository:
    def __init__(self, base_url: str, service_role_key: str):
        import httpx  # imported lazily so unit tests do not need it

        self._client = httpx.AsyncClient(
            base_url=f"{base_url.rstrip('/')}/rest/v1",
            headers={"apikey": service_role_key, "Authorization": f"Bearer {service_role_key}"},
            timeout=10.0,
        )

    @staticmethod
    def _row_to_record(row: dict) -> UserRecord:
        return UserRecord(
            id=row["id"],
            telegram_id=row["telegram_id"],
            first_name=row.get("first_name"),
            username=row.get("username"),
            language_code=row.get("language_code", "uz"),
            is_banned=row.get("is_banned", False),
        )

    async def upsert_from_telegram(self, user: TelegramUser) -> UserRecord:
        # language_code is only set on first insert; later changes are made by the user in Settings.
        payload = {
            "telegram_id": user.id,
            "first_name": user.first_name,
            "last_name": user.last_name,
            "username": user.username,
            "language_code": normalize_language(user.language_code),
            "last_seen_at": datetime.now(timezone.utc).isoformat(),
        }
        existing = await self.get_by_telegram_id(user.id)
        if existing:
            payload.pop("language_code")
            resp = await self._client.patch(
                "/users", params={"telegram_id": f"eq.{user.id}"}, json=payload,
                headers={"Prefer": "return=representation"},
            )
        else:
            resp = await self._client.post("/users", json=payload, headers={"Prefer": "return=representation"})
        resp.raise_for_status()
        return self._row_to_record(resp.json()[0])

    async def get_by_telegram_id(self, telegram_id: int) -> UserRecord | None:
        resp = await self._client.get("/users", params={"telegram_id": f"eq.{telegram_id}", "limit": 1})
        resp.raise_for_status()
        rows = resp.json()
        return self._row_to_record(rows[0]) if rows else None

    async def set_language(self, telegram_id: int, language: str) -> None:
        if language not in SUPPORTED_LANGUAGES:
            return
        r = await self._client.patch("/users", params={"telegram_id": f"eq.{telegram_id}"}, json={"language_code": language})
        r.raise_for_status()

    async def set_banned(self, telegram_id: int, banned: bool) -> bool:
        r = await self._client.patch("/users", params={"telegram_id": f"eq.{telegram_id}"}, json={"is_banned": banned},
                                     headers={"Prefer": "return=representation"})
        r.raise_for_status()
        return len(r.json()) > 0
