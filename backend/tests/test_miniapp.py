"""Mini App tests. Standard library only, so they run with `python -m unittest` too."""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import time
import unittest
from datetime import datetime, timezone
from urllib.parse import urlencode

from app.bot.store import AssistantStore, Draft, Group
from app.miniapp.api import MiniApi
from app.miniapp.auth import AuthError, verify_init_data
from app.miniapp.server import start

TOKEN = "123456:TEST-TOKEN"
NOW = 1_800_000_000.0
PRICES = {"start": 75, "plus": 150, "business": 400}


def sign(token: str, user_id: int, auth_date: int, **extra: str) -> str:
    """Build initData the way Telegram does: sorted check string, HMAC with the WebAppData secret."""
    fields = {"auth_date": str(auth_date), "user": json.dumps({"id": user_id, "first_name": "Ali"}),
              **extra}
    check = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret = hmac.new(b"WebAppData", token.encode("utf-8"), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode("utf-8"), hashlib.sha256).hexdigest()
    return urlencode(fields)


class AuthTests(unittest.TestCase):
    def test_valid_signature_returns_user_id(self):
        data = sign(TOKEN, 42, int(NOW))
        self.assertEqual(verify_init_data(data, TOKEN, now=NOW), 42)

    def test_changed_user_is_rejected(self):
        data = sign(TOKEN, 42, int(NOW)).replace("42", "43")
        with self.assertRaises(AuthError):
            verify_init_data(data, TOKEN, now=NOW)

    def test_other_bot_token_is_rejected(self):
        data = sign("999:OTHER", 42, int(NOW))
        with self.assertRaises(AuthError):
            verify_init_data(data, TOKEN, now=NOW)

    def test_old_session_is_rejected(self):
        data = sign(TOKEN, 42, int(NOW) - 3 * 86400)
        with self.assertRaises(AuthError):
            verify_init_data(data, TOKEN, now=NOW)

    def test_missing_hash_is_rejected(self):
        with self.assertRaises(AuthError):
            verify_init_data("auth_date=1&user=%7B%22id%22%3A1%7D", TOKEN, now=NOW)

    def test_empty_token_is_rejected(self):
        with self.assertRaises(AuthError):
            verify_init_data(sign(TOKEN, 1, int(NOW)), "", now=NOW)


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.store = AssistantStore("")  # memory only: no file writes in tests
        self.api = MiniApi(self.store, PRICES, now=lambda: NOW)
        self.store.drafts["d1"] = Draft(1, "c1", 10, "Narx 100 so'm", "Ali", "Narxi qancha?")
        self.store.drafts["d2"] = Draft(2, "c2", 20, "Boshqa egasi", "Vali", "Salom?")
        self.store.owner(1).questions = [{"id": "q1", "chat_id": 10, "connection_id": "c1",
                                          "who": "Ali", "text": "Manzil qayerda?"}]
        self.store.groups[-100] = Group(-100, 1, title="Biz guruhi")
        self.store.groups[-200] = Group(-200, 2, title="Begona guruh")

    def call(self, method, path, body=None, uid=1):
        return self.api.handle(method, path, body or {}, uid)

    def test_me_and_inbox_show_only_own_items(self):
        status, me = self.call("GET", "/api/me")
        self.assertEqual(status, 200)
        self.assertEqual(me["pending"], 2)  # one draft + one question
        status, inbox = self.call("GET", "/api/inbox")
        self.assertEqual([d["id"] for d in inbox["drafts"]], ["d1"])
        self.assertEqual([q["id"] for q in inbox["questions"]], ["q1"])

    def test_draft_text_is_saved(self):
        status, _ = self.call("POST", "/api/drafts/d1/text", {"text": "  Narx 120 so'm  "})
        self.assertEqual(status, 200)
        self.assertEqual(self.store.drafts["d1"].text, "Narx 120 so'm")

    def test_draft_of_another_owner_is_not_found(self):
        status, _ = self.call("POST", "/api/drafts/d1/text", {"text": "x"}, uid=2)
        self.assertEqual(status, 404)
        self.assertEqual(self.store.drafts["d1"].text, "Narx 100 so'm")

    def test_draft_text_validation(self):
        self.assertEqual(self.call("POST", "/api/drafts/d1/text", {"text": "   "})[0], 400)
        self.assertEqual(self.call("POST", "/api/drafts/d1/text", {"text": "a" * 4001})[0], 400)
        self.assertEqual(self.call("POST", "/api/drafts/d1/text", {"text": 5})[0], 400)

    def test_discard_removes_only_own_draft(self):
        self.assertEqual(self.call("POST", "/api/drafts/d2/discard", uid=1)[0], 404)
        self.assertIn("d2", self.store.drafts)
        self.assertEqual(self.call("POST", "/api/drafts/d1/discard")[0], 200)
        self.assertNotIn("d1", self.store.drafts)

    def test_question_dismiss(self):
        self.assertEqual(self.call("POST", "/api/questions/nope/dismiss")[0], 404)
        self.assertEqual(self.call("POST", "/api/questions/q1/dismiss")[0], 200)
        self.assertEqual(self.store.owner(1).questions, [])

    def test_knowledge_base_roundtrip_and_limit(self):
        self.assertEqual(self.call("POST", "/api/kb", {"info": "Dushanba-Juma 9:00-18:00"})[0], 200)
        self.assertEqual(self.call("GET", "/api/kb")[1]["info"], "Dushanba-Juma 9:00-18:00")
        self.assertEqual(self.call("POST", "/api/kb", {"info": "x" * 8001})[0], 400)

    def test_mode_must_be_known(self):
        self.assertEqual(self.call("POST", "/api/mode", {"mode": "auto"})[0], 200)
        self.assertEqual(self.store.owner(1).mode, "auto")
        self.assertEqual(self.call("POST", "/api/mode", {"mode": "turbo"})[0], 400)

    def test_schedule_set_and_clear(self):
        status, body = self.call("POST", "/api/schedule",
                                 {"work_start": "09:30", "work_end": "18:00", "reply_when": "outside"})
        self.assertEqual(status, 200)
        self.assertEqual(self.store.owner(1).work_start, 9 * 60 + 30)
        self.assertEqual(body["work_end"], "18:00")
        self.call("POST", "/api/schedule", {"work_start": "", "work_end": "", "reply_when": ""})
        self.assertEqual(self.store.owner(1).work_start, -1)
        self.assertEqual(self.store.owner(1).reply_when, "")

    def test_schedule_rejects_bad_input(self):
        self.assertEqual(self.call("POST", "/api/schedule",
                                   {"work_start": "25:00", "work_end": "18:00"})[0], 400)
        self.assertEqual(self.call("POST", "/api/schedule",
                                   {"work_start": "09:00", "work_end": "09:00"})[0], 400)
        self.assertEqual(self.call("POST", "/api/schedule",
                                   {"work_start": "09:00", "work_end": "18:00", "reply_when": "never"})[0], 400)

    def test_groups_list_only_owned(self):
        _, body = self.call("GET", "/api/groups")
        self.assertEqual([g["chat_id"] for g in body["groups"]], ["-100"])

    def test_group_settings_update_and_type_checks(self):
        status, _ = self.call("POST", "/api/groups/-100/settings",
                              {"swear": True, "links": False, "mode": "all"})
        self.assertEqual(status, 200)
        group = self.store.groups[-100]
        self.assertTrue(group.swear)
        self.assertEqual(group.mode, "all")
        self.assertEqual(self.call("POST", "/api/groups/-100/settings", {"swear": "yes"})[0], 400)
        self.assertEqual(self.call("POST", "/api/groups/-100/settings", {"mode": "loud"})[0], 400)

    def test_other_owners_group_is_not_found(self):
        self.assertEqual(self.call("POST", "/api/groups/-200/settings", {"flood": True})[0], 404)
        self.assertFalse(self.store.groups[-200].flood)
        self.assertEqual(self.call("POST", "/api/groups/-200/night", {"start": "23:00", "end": "07:00"})[0], 404)

    def test_group_night_hours(self):
        self.assertEqual(self.call("POST", "/api/groups/-100/night", {"start": "23:00", "end": "07:00"})[0], 200)
        self.assertEqual((self.store.groups[-100].night_start, self.store.groups[-100].night_end),
                         (23 * 60, 7 * 60))
        self.call("POST", "/api/groups/-100/night", {"start": "", "end": ""})
        self.assertEqual(self.store.groups[-100].night_start, -1)

    def test_daily_post_set_and_clear(self):
        self.assertEqual(self.call("POST", "/api/groups/-100/post", {"time": "09:15", "text": ""})[0], 400)
        self.assertEqual(self.call("POST", "/api/groups/-100/post", {"time": "09:15", "text": "Salom"})[0], 200)
        group = self.store.groups[-100]
        self.assertEqual((group.daily_time, group.daily_text), (9 * 60 + 15, "Salom"))
        self.call("POST", "/api/groups/-100/post", {"time": "", "text": ""})
        self.assertEqual(self.store.groups[-100].daily_time, -1)

    def test_tariffs_use_defaults_then_owner_prices(self):
        plans = {p["id"]: p["price"] for p in self.call("GET", "/api/tariffs")[1]["plans"]}
        self.assertEqual(plans, {"start": 75, "plus": 150, "business": 400})
        self.store.growth["prices"] = {"plus": 200}
        plans = {p["id"]: p["price"] for p in self.call("GET", "/api/tariffs")[1]["plans"]}
        self.assertEqual(plans["plus"], 200)

    def test_customers_group_items_by_chat(self):
        self.store.owner(1).muted_chats = {"10": NOW + 3600}
        _, body = self.call("GET", "/api/customers")
        self.assertEqual(len(body["customers"]), 1)
        row = body["customers"][0]
        self.assertEqual((row["chat_id"], row["name"], row["messages"]), ("10", "Ali", 2))
        self.assertTrue(row["muted"])

    def test_stats_cover_the_last_seven_days_including_today(self):
        api = MiniApi(self.store, PRICES, local_now=lambda: datetime(2026, 12, 20, tzinfo=timezone.utc))
        owner = self.store.owner(1)
        owner.stats_day, owner.answered = "2026-12-20", 5
        owner.days = {f"2026-12-{day:02d}": day for day in range(13, 20)}
        _, stats = api.handle("GET", "/api/stats", {}, 1)
        self.assertEqual([d["day"] for d in stats["days"]], [f"2026-12-{day}" for day in range(14, 21)])
        self.assertEqual(stats["week"], sum(range(14, 20)) + 5)
        self.assertEqual(stats["today"], 5)

    def test_unknown_route_is_not_found(self):
        self.assertEqual(self.call("GET", "/api/nothing")[0], 404)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = AssistantStore("")
        cls.store.drafts["d1"] = Draft(1, "c1", 10, "Narx 100 so'm", "Ali", "Narxi qancha?")
        cls.api = MiniApi(cls.store, PRICES)
        cls.server = start(cls.api, TOKEN, host="127.0.0.1", port=0)
        cls.port = cls.server.server_port

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def request(self, method, path, body=None, auth=None, raw=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {}
        if auth is not None:
            headers["Authorization"] = "tma " + auth
        payload = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        if payload is not None:
            headers["Content-Type"] = "application/json"
        conn.request(method, path, body=payload, headers=headers)
        response = conn.getresponse()
        data = response.read()
        ctype = response.getheader("Content-Type", "")
        conn.close()
        return response.status, ctype, data

    def test_page_is_served(self):
        status, ctype, data = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", ctype)
        self.assertIn(b"Story AI", data)

    def test_script_and_style_are_served(self):
        self.assertEqual(self.request("GET", "/app.js")[0], 200)
        self.assertEqual(self.request("GET", "/style.css")[0], 200)
        self.assertEqual(self.request("GET", "/newyear.css")[0], 200)
        self.assertEqual(self.request("GET", "/newyear.js")[0], 200)

    def test_path_traversal_is_blocked(self):
        status, _, _ = self.request("GET", "/../api.py")
        self.assertEqual(status, 404)

    def test_api_needs_telegram_auth(self):
        status, _, data = self.request("GET", "/api/me")
        self.assertEqual(status, 401)
        self.assertIn("error", json.loads(data))

    def test_api_rejects_forged_signature(self):
        forged = sign("999:OTHER", 1, int(time.time()))
        self.assertEqual(self.request("GET", "/api/me", auth=forged)[0], 401)

    def test_api_round_trip_with_valid_auth(self):
        auth = sign(TOKEN, 1, int(time.time()))
        status, _, data = self.request("GET", "/api/me", auth=auth)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(data)["telegram_id"], 1)

    def test_post_saves_through_http(self):
        auth = sign(TOKEN, 1, int(time.time()))
        status, _, _ = self.request("POST", "/api/kb", body={"info": "Ochiq: 9:00-18:00"}, auth=auth)
        self.assertEqual(status, 200)
        self.assertEqual(self.store.owner(1).info, "Ochiq: 9:00-18:00")

    def test_other_owner_cannot_discard_over_http(self):
        auth = sign(TOKEN, 2, int(time.time()))
        status, _, _ = self.request("POST", "/api/drafts/d1/discard", body={}, auth=auth)
        self.assertEqual(status, 404)
        self.assertIn("d1", self.store.drafts)

    def test_bad_json_is_rejected(self):
        auth = sign(TOKEN, 1, int(time.time()))
        status, _, _ = self.request("POST", "/api/kb", raw=b"{not json", auth=auth)
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
