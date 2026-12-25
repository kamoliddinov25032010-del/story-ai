"""Regression tests for the review findings: Mini App runs on the store's thread, DATA_FILE lock."""
from __future__ import annotations

import asyncio
import tempfile
import threading
import unittest
from pathlib import Path

from app.bot.store import AssistantStore
from app.miniapp.api import MiniApi
from app.singleton import single_instance_lock


class RunnerTests(unittest.TestCase):
    def test_calls_go_through_runner_on_loop_thread(self):
        loop = asyncio.new_event_loop()
        threading.Thread(target=loop.run_forever, daemon=True).start()
        seen = []

        def on_loop(fn):
            import concurrent.futures
            done = concurrent.futures.Future()

            def call():
                try:
                    done.set_result(fn())
                except BaseException as exc:
                    done.set_exception(exc)
            loop.call_soon_threadsafe(call)
            return done.result(timeout=5)

        with tempfile.TemporaryDirectory() as tmp:
            store = AssistantStore(str(Path(tmp) / "assistant.json"))
            api = MiniApi(store, {"start": 75, "plus": 150, "business": 400}, runner=on_loop)
            original = api._dispatch

            def spy(*args):
                seen.append(threading.get_ident())
                return original(*args)
            api._dispatch = spy
            status, _ = api.handle("GET", "/api/me", {}, 7)
            loop.call_soon_threadsafe(loop.stop)
        self.assertEqual(status, 200)
        self.assertNotEqual(seen[0], threading.get_ident())


class LockTests(unittest.TestCase):
    def test_second_holder_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            data = str(Path(tmp) / "store.json")
            first = single_instance_lock(data)
            self.assertIsNotNone(first)
            try:
                self.assertIsNone(single_instance_lock(data))
            finally:
                first.close()


if __name__ == "__main__":
    unittest.main()
