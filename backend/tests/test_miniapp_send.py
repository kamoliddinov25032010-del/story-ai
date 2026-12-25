"""Mini App can approve (send) a draft: the API checks ownership, then hands the message to the bot."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.bot.store import AssistantStore, Draft
from app.miniapp.api import MiniApi

PRICES = {"start": 75, "plus": 150, "business": 400}


class SendDraftTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = AssistantStore(str(Path(self._tmp.name) / "assistant.json"))
        self.store.drafts["d1"] = Draft(owner_id=7, connection_id="c", chat_id=99, text="Salom")
        self.delivered = []
        self.calls = []

    def tearDown(self):
        self._tmp.cleanup()

    def api(self, sender_status):
        def sender(uid, draft_id):
            self.calls.append((uid, draft_id))
            if sender_status != "ok":
                return sender_status, None
            return "ok", ("OUT", uid, draft_id)
        return MiniApi(self.store, PRICES, sender=sender, deliver=self.delivered.append)

    def test_sends_and_delivers_once(self):
        status, body = self.api("ok").handle("POST", "/api/drafts/d1/send", {}, 7)
        self.assertEqual((status, body), (200, {"ok": True}))
        self.assertEqual(self.delivered, [("OUT", 7, "d1")])

    def test_edited_text_is_saved_before_sending(self):
        api = self.api("ok")
        api.handle("POST", "/api/drafts/d1/send", {"text": "Yangi matn"}, 7)
        self.assertEqual(self.store.drafts["d1"].text, "Yangi matn")

    def test_other_owner_gets_404_and_nothing_is_sent(self):
        status, _ = self.api("ok").handle("POST", "/api/drafts/d1/send", {}, 8)
        self.assertEqual(status, 404)
        self.assertEqual(self.delivered, [])

    def test_no_business_connection_is_a_conflict(self):
        status, _ = self.api("not_connected").handle("POST", "/api/drafts/d1/send", {}, 7)
        self.assertEqual(status, 409)
        self.assertEqual(self.delivered, [])

    def test_disabled_without_sender(self):
        api = MiniApi(self.store, PRICES)
        status, _ = api.handle("POST", "/api/drafts/d1/send", {}, 7)
        self.assertEqual(status, 503)


if __name__ == "__main__":
    unittest.main()
