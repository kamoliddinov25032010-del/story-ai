"""Serve the Mini App page and its JSON API from one stdlib HTTP server.

No extra packages: http.server runs in a background thread next to the bot.
Every /api/ call must carry the Telegram initData in "Authorization: tma <initData>".
"""
from __future__ import annotations

import json
import logging
import threading
import time
from collections import defaultdict, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app.miniapp.api import MiniApi
from app.miniapp.auth import AuthError, verify_init_data

STATIC = (Path(__file__).parent / "static").resolve()
MAX_BODY = 64 * 1024
# The page loads only its own scripts and styles and the Telegram SDK. It may be shown only inside Telegram.
CSP = ("default-src 'self'; script-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'none'; "
       "form-action 'self'; frame-ancestors 'self' https://web.telegram.org https://telegram.org")
SECURITY_HEADERS = {"Content-Security-Policy": CSP, "Referrer-Policy": "no-referrer",
                    "X-Content-Type-Options": "nosniff",
                    "Strict-Transport-Security": "max-age=31536000",
                    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()"}
RATE_LIMIT, RATE_WINDOW_SECONDS = 600, 60  # API calls per user; "send all" of a full inbox stays below it
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "application/javascript; charset=utf-8"}
log = logging.getLogger("storyai.miniapp")


def make_handler(api: MiniApi, bot_token: str) -> type[BaseHTTPRequestHandler]:
    hits: dict[int, deque] = defaultdict(deque)  # only signed-in users get an entry
    hits_lock = threading.Lock()

    def too_many(uid: int) -> bool:
        now = time.monotonic()
        with hits_lock:
            seen = hits[uid]
            while seen and now - seen[0] > RATE_WINDOW_SECONDS:
                seen.popleft()
            if len(seen) >= RATE_LIMIT:
                return True
            seen.append(now)
            return False

    class Handler(BaseHTTPRequestHandler):
        server_version = "StoryAIMiniApp"
        sys_version = ""  # do not advertise the Python version
        timeout = 30  # a client that stops sending must not hold a thread forever

        def log_message(self, fmt: str, *args) -> None:  # keep the bot log quiet
            log.debug(fmt, *args)

        def do_GET(self) -> None:
            self._dispatch("GET")

        def do_POST(self) -> None:
            self._dispatch("POST")

        def _dispatch(self, method: str) -> None:
            path = urlsplit(self.path).path
            if method == "GET" and path == "/healthz":  # for the hosting platform; reveals nothing
                self._send(200, {"ok": True})
                return
            if not path.startswith("/api/"):
                if method == "GET":
                    self._static(path)
                else:
                    self._send(405, {"error": "Ruxsat yo'q"})
                return
            uid = self._auth()
            if uid is None:
                return
            if too_many(uid):
                self._send(429, {"error": "So'rovlar juda ko'p. Bir daqiqadan keyin urinib ko'ring."})
                return
            body = self._body()
            if body is None:
                return
            try:
                status, payload = api.handle(method, path, body, uid)
            except Exception:  # without this the browser only sees a dropped connection
                log.exception("request failed: %s %s", method, path)
                status, payload = 500, {"error": "Serverda xatolik. Birozdan keyin qayta urinib ko'ring."}
            self._send(status, payload)

        def _auth(self) -> int | None:
            header = self.headers.get("Authorization", "")
            if not header.startswith("tma "):
                self._send(401, {"error": "Ilovani Telegram ichidan oching"})
                return None
            try:
                return verify_init_data(header[4:], bot_token)
            except AuthError as err:
                self._send(401, {"error": str(err)})
                return None

        def _body(self) -> dict | None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length < 0 or length > MAX_BODY:
                self._send(413, {"error": "So'rov juda katta yoki noto'g'ri"})
                return None
            if length == 0:
                return {}
            try:
                data = json.loads(self.rfile.read(length))
            except (json.JSONDecodeError, UnicodeDecodeError):
                self._send(400, {"error": "JSON noto'g'ri"})
                return None
            if not isinstance(data, dict):
                self._send(400, {"error": "JSON ob'ekt bo'lishi kerak"})
                return None
            return data

        def _static(self, path: str) -> None:
            name = "index.html" if path in ("", "/") else path.lstrip("/")
            target = (STATIC / name).resolve()
            if STATIC not in target.parents or not target.is_file():
                self._send(404, {"error": "Topilmadi"})
                return
            data = target.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", TYPES.get(target.suffix, "application/octet-stream"))
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-cache")  # an update must not be hidden by a cached page
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def _send(self, status: int, payload: dict) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for name, value in SECURITY_HEADERS.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

    return Handler


def start(api: MiniApi, bot_token: str, host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    """Start the server in a daemon thread and return it (call shutdown() to stop it)."""
    server = ThreadingHTTPServer((host, port), make_handler(api, bot_token))
    threading.Thread(target=server.serve_forever, daemon=True, name="miniapp").start()
    log.info("Mini App listening on %s:%s", host, server.server_port)
    return server
