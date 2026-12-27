"""SQLite storage. One table per kind of record; each row is a key and a JSON body.

Every save replaces the tables it owns inside one transaction, so a crash leaves
either the old data or the new data, never a half-written file. Tables are only
created and named by this code, never from user input.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from pathlib import Path

_NAME = re.compile(r"^[a-z_]{1,40}$")


class Database:
    def __init__(self, path: str):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.execute("PRAGMA journal_mode=WAL")  # readers never block the writer
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.execute("PRAGMA secure_delete=ON")  # erased customer data must not linger in free pages
        self._conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")

    @staticmethod
    def _check(name: str) -> str:
        if not _NAME.match(name):
            raise ValueError(f"bad table name: {name!r}")
        return name

    def _ensure(self, name: str) -> None:
        self._conn.execute(f"CREATE TABLE IF NOT EXISTS {self._check(name)} "
                           "(key TEXT PRIMARY KEY, body TEXT NOT NULL)")

    def load(self, name: str) -> dict[str, dict]:
        with self._lock:
            self._ensure(name)
            rows = self._conn.execute(f"SELECT key, body FROM {self._check(name)}").fetchall()
        return {key: json.loads(body) for key, body in rows}

    def count(self, name: str) -> int:
        with self._lock:
            self._ensure(name)
            return self._conn.execute(f"SELECT COUNT(*) FROM {self._check(name)}").fetchone()[0]

    def replace_tables(self, tables: dict[str, dict[str, dict]]) -> None:
        """Replace the rows of each named table in one transaction. Rolls back on any error."""
        with self._lock:
            self._conn.execute("BEGIN IMMEDIATE")
            try:
                for name, rows in tables.items():
                    self._ensure(name)
                    self._conn.execute(f"DELETE FROM {self._check(name)}")
                    self._conn.executemany(
                        f"INSERT INTO {name} (key, body) VALUES (?, ?)",
                        [(key, json.dumps(body, ensure_ascii=False)) for key, body in rows.items()])
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def get_meta(self, key: str) -> str | None:
        with self._lock:
            row = self._conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)", (key, value))

    def close(self) -> None:
        with self._lock:
            self._conn.close()
