"""Private per-customer notes: saved per owner, capped, and shown on the customer list."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.bot.store import AssistantStore, Draft
from app.miniapp.api import MAX_NOTES, MiniApi

PRICES = {"start": 75, "plus": 150, "business": 400}


class NoteTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = AssistantStore(str(Path(self._tmp.name) / "assistant.json"))
        self.store.drafts["d1"] = Draft(owner_id=7, connection_id="c", chat_id=99, text="Salom", who="Ali")
        self.api = MiniApi(self.store, PRICES)

    def tearDown(self):
        self._tmp.cleanup()

    def test_note_is_saved_and_shown_in_customers(self):
        status, _ = self.api.handle("POST", "/api/customers/99/note", {"note": "To'lovni kutyapti"}, 7)
        self.assertEqual(status, 200)
        _, body = self.api.handle("GET", "/api/customers", {}, 7)
        self.assertEqual(body["customers"][0]["note"], "To'lovni kutyapti")

    def test_empty_note_deletes(self):
        self.api.handle("POST", "/api/customers/99/note", {"note": "x"}, 7)
        self.api.handle("POST", "/api/customers/99/note", {"note": "  "}, 7)
        self.assertNotIn("99", self.store.owner(7).customer_notes)

    def test_notes_are_private_to_owner(self):
        self.api.handle("POST", "/api/customers/99/note", {"note": "secret"}, 7)
        _, body = self.api.handle("GET", "/api/customers", {}, 8)
        self.assertEqual(body["customers"], [])
        self.assertEqual(self.store.owner(8).customer_notes, {})

    def test_note_too_long_is_rejected(self):
        status, _ = self.api.handle("POST", "/api/customers/99/note", {"note": "a" * 501}, 7)
        self.assertEqual(status, 400)

    def test_total_notes_are_capped(self):
        owner = self.store.owner(7)
        for chat in range(MAX_NOTES + 5):
            self.api.handle("POST", f"/api/customers/{chat}/note", {"note": "n"}, 7)
        self.assertEqual(len(owner.customer_notes), MAX_NOTES)
        self.assertNotIn("0", owner.customer_notes)  # the oldest went first


if __name__ == "__main__":
    unittest.main()
