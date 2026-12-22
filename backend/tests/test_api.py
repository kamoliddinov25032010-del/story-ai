"""API-level tests (auth, authorization, admin permissions, rate limit on login).

These need FastAPI's test client (fastapi + httpx). They are skipped
automatically where those packages are not installed.
"""
import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402
from app.repositories import InMemoryUserRepository  # noqa: E402
from tests.conftest import make_init_data  # noqa: E402

ADMIN = {"id": 111, "first_name": "Admin"}
USER = {"id": 42, "first_name": "Ali", "language_code": "ru"}


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings, InMemoryUserRepository()), raise_server_exceptions=False)


@pytest.fixture
def ai_client(settings):
    import json

    from app.ai.providers import Completion
    from app.ai.service import AIService

    class Fake:
        name = "fake"

        async def complete(self, system, user):
            idea = {"title": "t", "structure": ["a", "b"], "text": "x", "visual_suggestion": "v", "background": "b"}
            return Completion(json.dumps({"ideas": [idea] * 6, "variants": ["hello"], "hashtags": ["tag"]}))

    return TestClient(create_app(settings, InMemoryUserRepository(), AIService([Fake()])), raise_server_exceptions=False)


def login(client, user):
    r = client.post("/auth/telegram", json={"init_data": make_init_data(user)})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_login_creates_user_and_detects_language(client):
    r = client.post("/auth/telegram", json={"init_data": make_init_data(USER)})
    assert r.json()["user"]["language"] == "ru"


def test_login_with_forged_data_fails(client):
    r = client.post("/auth/telegram", json={"init_data": make_init_data(USER, tamper=True)})
    assert r.status_code == 401


def test_me_requires_token(client):
    assert client.get("/me").status_code == 401
    assert client.get("/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_me_returns_own_profile_only(client):
    h = login(client, USER)
    body = client.get("/me", headers=h).json()
    assert body["first_name"] == "Ali" and body["is_admin"] is False


def test_non_admin_cannot_reach_admin_routes(client):
    assert client.get("/admin/ping", headers=login(client, USER)).status_code == 403


def test_admin_can_reach_admin_routes(client):
    assert client.get("/admin/ping", headers=login(client, ADMIN)).status_code == 200


def test_admin_flag_cannot_be_forged_by_client(client):
    h = login(client, USER)
    r = client.get("/admin/ping", headers={**h, "X-Admin": "true"})
    assert r.status_code == 403


def test_login_is_rate_limited(client):
    codes = [client.post("/auth/telegram", json={"init_data": "bad"}).status_code for _ in range(7)]
    assert codes[:5] == [401] * 5 and codes[5] == 429


def test_errors_do_not_leak_internals(client):
    r = client.post("/auth/telegram", json={"init_data": "bad"})
    assert "Traceback" not in r.text and r.json()["error"]["code"] == "unauthorized"


# ------------------------------------------------------------ AI endpoints
def test_ideas_requires_login(ai_client):
    assert ai_client.post("/ideas", json={"category": "food"}).status_code == 401


def test_ideas_and_text_work_when_logged_in(ai_client):
    h = login(ai_client, USER)
    r = ai_client.post("/ideas", headers=h, json={"category": "food", "count": 6})
    assert r.status_code == 200 and len(r.json()["ideas"]) == 6
    r = ai_client.post("/text", headers=h, json={"kind": "caption", "topic": "coffee", "variants": 1})
    assert r.json() == {"variants": ["hello"], "hashtags": ["#tag"]}


def test_invalid_ai_request_is_422(ai_client):
    h = login(ai_client, USER)
    assert ai_client.post("/ideas", headers=h, json={"category": "custom"}).status_code == 422


def test_ai_not_configured_returns_503(client):
    h = login(client, USER)
    r = client.post("/ideas", headers=h, json={"category": "food"})
    assert r.status_code == 503 and r.json()["error"]["code"] == "service_unavailable"


# ------------------------------------------------- history, usage, isolation
def test_history_is_private_per_user(ai_client):
    alice, bob = login(ai_client, USER), login(ai_client, {"id": 77, "first_name": "Bob"})
    ai_client.post("/text", headers=alice, json={"kind": "caption", "topic": "coffee"})
    items = ai_client.get("/history", headers=alice).json()["items"]
    assert len(items) == 1
    assert ai_client.get("/history", headers=bob).json()["items"] == []
    # Bob cannot delete Alice's item, and cannot tell it exists
    assert ai_client.delete(f"/history/{items[0]['id']}", headers=bob).status_code == 404
    assert ai_client.delete(f"/history/{items[0]['id']}", headers=alice).status_code == 200


def test_usage_endpoint_and_quota_429(ai_client):
    h = login(ai_client, USER)
    for _ in range(5):
        assert ai_client.post("/ideas", headers=h, json={"category": "food"}).status_code == 200
    r = ai_client.post("/ideas", headers=h, json={"category": "food"})
    assert r.status_code == 429 and r.json()["error"]["code"] == "quota_exceeded"
    usage = ai_client.get("/usage", headers=h).json()
    assert usage["plan"] == "free" and usage["features"]["ideas"] == {"used": 5, "limit": 5, "period": "day"}


# ------------------------------------------------------------ image endpoints
def test_images_not_configured_returns_503(client):
    h = login(client, USER)
    assert client.post("/images", headers=h, json={"prompt": "a red cup"}).status_code == 503


def test_image_job_is_private(settings):
    import asyncio

    from app.ai.image_providers import ImageResult
    from app.images import ImageService, InMemoryImageRepository, InMemoryImageStorage
    from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService

    class P:
        name = "p"

        async def generate(self, prompt, ratio):
            return ImageResult(b"\x89PNG\r\n\x1a\n" + b"0" * 16)

    usage = UsageService(InMemoryPlanRepository(), InMemoryUsageStore())
    svc = ImageService(P(), InMemoryImageRepository(), InMemoryImageStorage(), usage)
    c = TestClient(create_app(settings, InMemoryUserRepository(), usage=usage, images=svc), raise_server_exceptions=False)
    alice, bob = login(c, USER), login(c, {"id": 77, "first_name": "Bob"})
    r = c.post("/images", headers=alice, json={"prompt": "a red cup"})
    assert r.status_code == 202
    job = r.json()["job_id"]
    assert c.get(f"/jobs/{job}", headers=bob).status_code == 404
    assert c.get(f"/jobs/{job}", headers=alice).status_code == 200


# ------------------------------------------------------------------- admin
def test_admin_endpoints_forbidden_for_normal_user(client):
    h = login(client, USER)
    assert client.get("/admin/stats", headers=h).status_code == 403
    assert client.get("/admin/failed-jobs", headers=h).status_code == 403
    assert client.post("/admin/users/42/ban", headers=h, json={"banned": True}).status_code == 403


def test_admin_stats_and_ban_flow(client):
    admin, user = login(client, ADMIN), login(client, USER)
    assert client.get("/admin/stats", headers=admin).json()["total_users"] == 2
    assert client.post("/admin/users/42/ban", headers=admin, json={"banned": True}).status_code == 200
    assert client.get("/me", headers=user).status_code == 403  # banned users are locked out immediately
    assert client.post("/admin/users/111/ban", headers=admin, json={"banned": True}).status_code == 403


def test_language_endpoint_and_video_search_not_configured(client):
    h = login(client, USER)
    assert client.patch("/me/language", headers=h, json={"language": "en"}).json() == {"language": "en"}
    assert client.patch("/me/language", headers=h, json={"language": "fr"}).status_code == 422
    assert client.post("/videos/search", headers=h, json={"query": "w124"}).status_code == 503
