"""Keeps users, plans and AI usage across restarts: in the SQLite database
(app/db.py) or, without one, in a JSON file.

For a single process only.
"""
from __future__ import annotations

import json
import logging
import os
import time
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.repositories import UserRecord
from app.usage import Subscription

log = logging.getLogger("storyai.store")


WRITE_INTERVAL_SECONDS = 5.0  # a busy bot must not rewrite the whole file on every message


class LocalStore:
    """Users, plans and AI usage. Saved to the SQLite database when one is given, else to the JSON file."""

    def __init__(self, path: str, users, plans, ledger, clock=time.monotonic, db=None):
        self._path = Path(path) if path else None
        self._db = db
        self._users, self._plans, self._ledger = users, plans, ledger
        self._clock = clock
        self._last_write = float("-inf")
        self._dirty = False

    def load(self) -> None:
        if self._db is not None and self._db.count("users") > 0:
            self._load_tables()
            return
        if not self._path or not self._path.exists():
            return
        # a damaged file raises here: better to stop than to overwrite it with empty data
        self._load_json(json.loads(self._path.read_text(encoding="utf-8")))
        if self._db is not None:  # first start with the database: move the data into it
            self._dirty = True
            self.flush()

    def _load_json(self, data: dict) -> None:
        for row in data.get("users", []):
            self._users._by_tg[row["telegram_id"]] = UserRecord(**row)
        for user_id, sub in data.get("plans", {}).items():
            expires = datetime.fromisoformat(sub["expires_at"]) if sub["expires_at"] else None
            self._plans.set(user_id, sub["plan"], expires)
        for user_id, feature, ts, delta in data.get("usage", []):
            self._ledger._ledger[(user_id, feature)].append((datetime.fromisoformat(ts), delta))

    def _load_tables(self) -> None:
        for row in self._db.load("users").values():
            self._users._by_tg[row["telegram_id"]] = UserRecord(**row)
        for user_id, sub in self._db.load("plans").items():
            expires = datetime.fromisoformat(sub["expires_at"]) if sub["expires_at"] else None
            self._plans.set(user_id, sub["plan"], expires)
        for _, row in sorted(self._db.load("usage").items(), key=lambda kv: int(kv[0])):
            self._ledger._ledger[(row["user_id"], row["feature"])].append(
                (datetime.fromisoformat(row["ts"]), row["delta"]))

    def save(self) -> None:
        """Throttled: marks the data dirty and writes if the last write is old enough."""
        self._dirty = True
        if self._clock() - self._last_write >= WRITE_INTERVAL_SECONDS:
            self.flush()

    def flush(self) -> None:
        """Write now if anything changed. Called on shutdown and periodically."""
        if not self._dirty:
            return
        self._dirty = False
        self._last_write = self._clock()
        cutoff = datetime.now(timezone.utc) - timedelta(days=32)
        rows = [(uid, feature, ts, delta)
                for (uid, feature), entries in self._ledger._ledger.items()
                for ts, delta in entries if ts >= cutoff]
        if self._db is not None:
            self._db.replace_tables({
                "users": {str(u.telegram_id): asdict(u) for u in self._users._by_tg.values()},
                "plans": {uid: {"plan": s.plan, "expires_at": s.expires_at.isoformat() if s.expires_at else None}
                          for uid, s in self._plans._subs.items()},
                "usage": {str(i): {"user_id": uid, "feature": feature, "ts": ts.isoformat(), "delta": delta}
                          for i, (uid, feature, ts, delta) in enumerate(rows)},
            })
            return
        data = {
            "users": [asdict(u) for u in self._users._by_tg.values()],
            "plans": {uid: {"plan": s.plan, "expires_at": s.expires_at.isoformat() if s.expires_at else None}
                      for uid, s in self._plans._subs.items()},
            "usage": [[uid, feature, ts.isoformat(), delta] for uid, feature, ts, delta in rows],
        }
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self._path)
        except OSError:
            self._dirty = True
            log.exception("could not save %s", self._path)
