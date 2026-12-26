"""Weekly analytics: missed questions per day and the share of questions answered."""
from __future__ import annotations

import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app.bot.store import AssistantStore
from app.miniapp.api import MiniApi

PRICES = {"start": 75, "plus": 150, "business": 400}


class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = AssistantStore(str(Path(self._tmp.name) / "assistant.json"))
        self.api = MiniApi(self.store, PRICES, local_now=lambda: datetime(2026, 12, 25, tzinfo=timezone.utc))

    def tearDown(self):
        self._tmp.cleanup()

    def stats(self, uid=7):
        status, body = self.api.handle("GET", "/api/stats", {}, uid)
        self.assertEqual(status, 200)
        return body

    def test_no_activity_gives_no_rate(self):
        body = self.stats()
        self.assertIsNone(body["rate_week"])
        self.assertEqual(body["missed_days"], [])

    def test_rate_counts_answered_against_missed(self):
        owner = self.store.owner(7)
        owner.days = {"2026-12-23": 3}
        owner.unanswered_days = {"2026-12-24": 1}
        body = self.stats()
        self.assertEqual(body["week"], 3)
        self.assertEqual(body["rate_week"], 75)
        self.assertEqual(body["missed_days"], [{"day": "2026-12-24", "count": 1}])

    def test_other_owner_sees_nothing(self):
        self.store.owner(7).unanswered_days = {"2026-12-24": 5}
        self.assertEqual(self.stats(8)["missed_days"], [])


if __name__ == "__main__":
    unittest.main()
