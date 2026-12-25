"""SQLite storage: round trip, JSON migration on first start, atomic replace."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from app.bot.store import AssistantStore, Draft, Group, Owner
from app.db import Database
from app.local_store import LocalStore
from app.repositories import InMemoryUserRepository, UserRecord
from app.usage import InMemoryPlanRepository, InMemoryUsageStore
from datetime import datetime, timezone


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_replace_and_load_round_trip(self):
        db = Database(str(self.dir / "t.db"))
        db.replace_tables({"things": {"a": {"x": 1}, "b": {"x": 2}}})
        self.assertEqual(db.load("things"), {"a": {"x": 1}, "b": {"x": 2}})
        db.replace_tables({"things": {"c": {"x": 3}}})  # replace, not append
        self.assertEqual(db.load("things"), {"c": {"x": 3}})
        db.close()

    def test_bad_table_name_is_refused(self):
        db = Database(str(self.dir / "t.db"))
        with self.assertRaises(ValueError):
            db.load("things; DROP TABLE owners")
        db.close()

    def test_failed_write_rolls_back(self):
        db = Database(str(self.dir / "t.db"))
        db.replace_tables({"things": {"a": {"x": 1}}})
        with self.assertRaises(TypeError):
            db.replace_tables({"things": {"b": {"x": 2}}, "bad": {"k": object()}})
        self.assertEqual(db.load("things"), {"a": {"x": 1}})  # the first table was not changed either
        db.close()

    def test_assistant_store_survives_restart(self):
        db = Database(str(self.dir / "t.db"))
        store = AssistantStore(db=db)
        store.owners[7] = Owner(telegram_id=7, info="narxlar", answered=3)
        store.groups[-100] = Group(chat_id=-100, owner_id=7, title="G")
        store.drafts["d1"] = Draft(owner_id=7, connection_id="c", chat_id=9, text="hi")
        store.payments.add("charge-1")
        store.payment_log.append({"telegram_id": 7, "stars": 150})
        store.growth = {"prices": {"start": 80}}
        store.histories = {"7:99": [["customer", "salom"]]}
        store.save()  # marks the data as changed and writes it
        store.flush()
        db.close()

        again = AssistantStore(db=Database(str(self.dir / "t.db")))
        self.assertEqual(again.owners[7].info, "narxlar")
        self.assertEqual(again.owners[7].answered, 3)
        self.assertEqual(again.groups[-100].title, "G")
        self.assertEqual(again.drafts["d1"].text, "hi")
        self.assertEqual(again.payments, {"charge-1"})
        self.assertEqual(again.payment_log, [{"telegram_id": 7, "stars": 150}])
        self.assertEqual(again.growth, {"prices": {"start": 80}})
        self.assertEqual(again.histories, {"7:99": [["customer", "salom"]]})

    def test_json_data_is_migrated_on_first_start(self):
        json_path = self.dir / "assistant.json"
        json_path.write_text(json.dumps({
            "owners": [asdict_owner(5, "eski ma'lumot")], "payments": ["p1"], "groups": [],
            "drafts": {}, "feedback": [], "growth": {}, "payment_log": []}), encoding="utf-8")
        db = Database(str(self.dir / "t.db"))
        store = AssistantStore(str(json_path), db=db)
        self.assertEqual(store.owners[5].info, "eski ma'lumot")
        self.assertEqual(db.count("owners"), 1)  # the data is now in the database
        db.close()

    def test_database_wins_over_json_after_migration(self):
        json_path = self.dir / "assistant.json"
        json_path.write_text(json.dumps({
            "owners": [asdict_owner(5, "json")], "payments": [], "groups": [],
            "drafts": {}, "feedback": [], "growth": {}, "payment_log": []}), encoding="utf-8")
        db = Database(str(self.dir / "t.db"))
        AssistantStore(str(json_path), db=db)  # migrates
        json_path.write_text("{}", encoding="utf-8")  # a stale or edited JSON must not be read again
        again = AssistantStore(str(json_path), db=db)
        self.assertEqual(again.owners[5].info, "json")
        db.close()


class LocalStoreDbTests(unittest.TestCase):
    def test_users_plans_and_usage_survive_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "t.db")
            users, plans, ledger = InMemoryUserRepository(), InMemoryPlanRepository(), InMemoryUsageStore()
            db = Database(path)
            users._by_tg[5] = UserRecord(id="u5", telegram_id=5, first_name="Ali", username=None, language_code="uz")
            plans.set("u5", "pro", None)
            ledger._ledger[("u5", "reply")].append((datetime.now(timezone.utc), -1))
            store = LocalStore("", users, plans, ledger, db=db)
            store.save()
            store.flush()
            db.close()

            users2, plans2, ledger2 = InMemoryUserRepository(), InMemoryPlanRepository(), InMemoryUsageStore()
            again = LocalStore("", users2, plans2, ledger2, db=Database(path))
            again.load()
            self.assertEqual(users2._by_tg[5].first_name, "Ali")
            self.assertEqual(plans2._subs["u5"].plan, "pro")
            self.assertEqual(len(ledger2._ledger[("u5", "reply")]), 1)


def asdict_owner(tg: int, info: str) -> dict:
    from dataclasses import asdict
    return asdict(Owner(telegram_id=tg, info=info))


if __name__ == "__main__":
    unittest.main()
