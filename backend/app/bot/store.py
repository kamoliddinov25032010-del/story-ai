"""Owner settings, business connections and Star payments, kept in one JSON file."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass
class Owner:
    telegram_id: int
    info: str = ""  # the knowledge base the replies are built from
    mode: str = "draft"  # off | draft | auto
    connection_id: str = ""
    can_reply: bool = False


class AssistantStore:
    def __init__(self, path: str = ""):
        self._path = Path(path) if path else None
        self.owners: dict[int, Owner] = {}
        self.payments: set[str] = set()
        if self._path and self._path.exists():
            data = json.loads(self._path.read_text(encoding="utf-8"))
            self.owners = {row["telegram_id"]: Owner(**row) for row in data["owners"]}
            self.payments = set(data["payments"])

    def owner(self, telegram_id: int) -> Owner:
        return self.owners.setdefault(telegram_id, Owner(telegram_id))

    def by_connection(self, connection_id: str) -> Owner | None:
        return next((o for o in self.owners.values() if o.connection_id == connection_id), None)

    def save(self) -> None:
        if not self._path:
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"owners": [asdict(o) for o in self.owners.values()],
                                   "payments": sorted(self.payments)}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self._path)
