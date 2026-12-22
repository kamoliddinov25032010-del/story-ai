"""Storage of generated text content.

Every method takes the owner's user_id and filters by it: there is no way to
read or delete another user's row through this interface.
"""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Protocol


@dataclass
class TextItem:
    id: str
    user_id: str
    kind: str  # 'ideas' or a TextKind
    language: str | None
    style: str | None
    title: str | None
    body: str
    created_at: str

    def public(self) -> dict:
        d = asdict(self)
        d.pop("user_id")
        return d


class ContentRepository(Protocol):
    async def add_text(self, user_id: str, kind: str, language: str | None, style: str | None, title: str | None, body: str) -> str: ...
    async def list_texts(self, user_id: str, limit: int, offset: int) -> list[TextItem]: ...
    async def delete_text(self, user_id: str, item_id: str) -> bool: ...


@dataclass
class InMemoryContentRepository:
    _items: list[TextItem] = field(default_factory=list)

    async def add_text(self, user_id, kind, language, style, title, body) -> str:
        item = TextItem(str(uuid.uuid4()), user_id, kind, language, style, title, body, datetime.now(timezone.utc).isoformat())
        self._items.append(item)
        return item.id

    async def list_texts(self, user_id, limit, offset) -> list[TextItem]:
        mine = [i for i in self._items if i.user_id == user_id]
        return list(reversed(mine))[offset : offset + limit]

    async def delete_text(self, user_id, item_id) -> bool:
        for i, item in enumerate(self._items):
            if item.id == item_id and item.user_id == user_id:
                del self._items[i]
                return True
        return False
