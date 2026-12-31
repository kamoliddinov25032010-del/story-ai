"""Mini App retention views: weekly digest, ready templates, repeated questions with answers."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app.bot.store import AssistantStore
from app.miniapp.api import MAX_INFO, MiniApi

PRICES = {"start": 75, "plus": 150, "business": 400}


class RetentionApiTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.store = AssistantStore(str(Path(self._tmp.name) / "assistant.json"))
        self.api = MiniApi(self.store, PRICES)

    def tearDown(self):
        self._tmp.cleanup()

    def test_templates_fill_an_empty_base_once(self):
        _, body = self.api.handle("GET", "/api/templates", {}, 7)
        self.assertFalse(body["busy"])
        self.assertEqual([i["key"] for i in body["items"]], ["1", "2", "3", "4", "5", "6"])
        status, _ = self.api.handle("POST", "/api/templates/1", {}, 7)
        self.assertEqual(status, 200)
        self.assertIn("Ingliz tili kursi", self.store.owner(7).info)

    def test_template_never_overwrites_existing_text(self):
        self.store.owner(7).info = "Bizda yopiq"
        status, body = self.api.handle("POST", "/api/templates/2", {}, 7)
        self.assertEqual(status, 409)
        self.assertEqual(self.store.owner(7).info, "Bizda yopiq")

    def test_unknown_template_is_not_found(self):
        status, _ = self.api.handle("POST", "/api/templates/9", {}, 7)
        self.assertEqual(status, 404)

    def test_repeated_question_answer_goes_to_knowledge_base(self):
        owner = self.store.owner(7)
        owner.gap_counts["manzil qayerda"] = 4
        owner.gap_counts["bir martalik"] = 1
        _, body = self.api.handle("GET", "/api/gaps", {}, 7)
        self.assertEqual(body["items"], [{"question": "manzil qayerda", "count": 4}])
        status, _ = self.api.handle("POST", "/api/gaps/answer",
                                    {"question": "manzil qayerda", "answer": "Chilonzor, 5-uy"}, 7)
        self.assertEqual(status, 200)
        self.assertIn("Savol: manzil qayerda\nJavob: Chilonzor, 5-uy", owner.info)
        self.assertNotIn("manzil qayerda", owner.gap_counts)

    def test_answer_respects_knowledge_base_limit(self):
        self.store.owner(7).info = "x" * (MAX_INFO - 5)
        status, _ = self.api.handle("POST", "/api/gaps/answer", {"question": "q", "answer": "a" * 50}, 7)
        self.assertEqual(status, 400)

    def test_digest_is_in_stats_and_counts_last_week(self):
        from datetime import datetime, timedelta, timezone
        owner = self.store.owner(7)
        today = datetime.now(timezone.utc)
        owner.days[today.strftime("%Y-%m-%d")] = 30
        owner.unanswered_days[today.strftime("%Y-%m-%d")] = 10
        old = (today - timedelta(days=30)).strftime("%Y-%m-%d")
        owner.days[old] = 500  # outside the week, must not count
        _, body = self.api.handle("GET", "/api/stats", {}, 7)
        self.assertEqual(body["digest"]["answered"], 30)
        self.assertEqual(body["digest"]["missed"], 10)
        self.assertEqual(body["digest"]["rate"], 75)
        self.assertEqual(body["digest"]["hours"], 1.0)


if __name__ == "__main__":
    unittest.main()
