import asyncio
import json
from datetime import datetime, timedelta, timezone

import pytest

from app.ai.providers import Completion, ProviderError
from app.ai.schemas import IdeasRequest, TextRequest
from app.ai.service import AIService
from app.content import InMemoryContentRepository
from app.errors import QuotaExceeded, ServiceUnavailable
from app.flows import ideas_flow, text_flow
from app.repositories import UserRecord
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService

NOW = datetime(2026, 12, 20, 12, 0, tzinfo=timezone.utc)


class Clock:
    def __init__(self):
        self.now = NOW

    def __call__(self):
        return self.now


def make(clock=None):
    clock = clock or Clock()
    plans = InMemoryPlanRepository()
    return UsageService(plans, InMemoryUsageStore(), clock=clock), plans, clock


def run(coro):
    return asyncio.run(coro)


def user(uid="u1"):
    return UserRecord(id=uid, telegram_id=1, first_name="A", username=None, language_code="uz")


# ------------------------------------------------------------------ quotas
def test_free_limit_then_blocked():
    svc, _, _ = make()

    async def go():
        for _ in range(5):
            await svc.consume("u1", "ideas")
        with pytest.raises(QuotaExceeded):
            await svc.consume("u1", "ideas")

    run(go())


def test_quota_resets_next_day():
    svc, _, clock = make()

    async def go():
        for _ in range(5):
            await svc.consume("u1", "ideas")
        clock.now += timedelta(days=1)
        await svc.consume("u1", "ideas")

    run(go())


def test_users_have_separate_quotas():
    svc, _, _ = make()

    async def go():
        for _ in range(5):
            await svc.consume("u1", "ideas")
        await svc.consume("u2", "ideas")

    run(go())


def test_refund_restores_quota():
    svc, _, _ = make()

    async def go():
        for _ in range(5):
            await svc.consume("u1", "ideas")
        await svc.refund("u1", "ideas")
        await svc.consume("u1", "ideas")
        assert (await svc.snapshot("u1"))["features"]["ideas"]["used"] == 5

    run(go())


def test_free_plan_cannot_use_reel_maker():
    svc, _, _ = make()
    with pytest.raises(QuotaExceeded):
        run(svc.consume("u1", "reel"))


def test_active_pro_gets_higher_limits_and_reel():
    svc, plans, clock = make()
    plans.set("u1", "pro", clock.now + timedelta(days=10))

    async def go():
        for _ in range(6):  # beyond the free limit of 5
            await svc.consume("u1", "ideas")
        await svc.consume("u1", "reel")
        assert (await svc.snapshot("u1"))["plan"] == "pro"

    run(go())


def test_expired_subscription_falls_back_to_free():
    svc, plans, clock = make()
    plans.set("u1", "pro", clock.now + timedelta(days=1))
    assert run(svc.plan_for("u1")) == "pro"
    clock.now += timedelta(days=1, seconds=1)
    assert run(svc.plan_for("u1")) == "free"


def test_paid_plan_without_expiry_is_not_trusted():
    svc, plans, _ = make()
    plans.set("u1", "business", None)
    assert run(svc.plan_for("u1")) == "free"


def test_unknown_plan_is_treated_as_free():
    svc, plans, clock = make()
    plans.set("u1", "enterprise", clock.now + timedelta(days=5))
    assert run(svc.plan_for("u1")) == "free"


def test_concurrent_requests_cannot_exceed_limit():
    svc, _, _ = make()

    async def one():
        try:
            await svc.consume("u1", "text")
            return 1
        except QuotaExceeded:
            return 0

    async def go():
        return sum(await asyncio.gather(*[one() for _ in range(40)]))

    assert run(go()) == 10  # free text limit


# ------------------------------------------------------------------- flows
IDEA = {"title": "t", "structure": ["a", "b"], "text": "x", "visual_suggestion": "v", "background": "b"}


class Fake:
    name = "fake"

    def __init__(self, reply):
        self.reply = reply

    async def complete(self, system, user):
        if isinstance(self.reply, Exception):
            raise self.reply
        return Completion(self.reply)


def ai_ok():
    return AIService([Fake(json.dumps({"ideas": [IDEA] * 6, "variants": ["hello"], "hashtags": ["tag"]}))])


def test_successful_flow_saves_and_consumes_quota():
    svc, _, _ = make()
    content = InMemoryContentRepository()

    async def go():
        out = await text_flow(ai_ok(), svc, content, user(), TextRequest(kind="caption", topic="coffee"))
        assert out["variants"] == ["hello"] and out["id"]
        assert len(await content.list_texts("u1", 10, 0)) == 1
        assert (await svc.snapshot("u1"))["features"]["text"]["used"] == 1

    run(go())


def test_failed_generation_is_refunded_and_not_saved():
    svc, _, _ = make()
    content = InMemoryContentRepository()
    bad = AIService([Fake(ProviderError("boom"))])

    async def go():
        with pytest.raises(ServiceUnavailable):
            await ideas_flow(bad, svc, content, user(), IdeasRequest(category="food"))
        assert (await svc.snapshot("u1"))["features"]["ideas"]["used"] == 0
        assert await content.list_texts("u1", 10, 0) == []

    run(go())


def test_quota_exceeded_never_calls_the_provider():
    svc, _, _ = make()
    called = []

    class Spy(Fake):
        async def complete(self, system, user):
            called.append(1)
            return await super().complete(system, user)

    ai = AIService([Spy(json.dumps({"variants": ["x"]}))])

    async def go():
        for _ in range(10):
            await text_flow(ai, svc, InMemoryContentRepository(), user(), TextRequest(kind="caption", topic="t"))
        before = len(called)
        with pytest.raises(QuotaExceeded):
            await text_flow(ai, svc, InMemoryContentRepository(), user(), TextRequest(kind="caption", topic="t"))
        assert len(called) == before

    run(go())


def test_storage_failure_still_returns_the_result():
    svc, _, _ = make()

    class Broken(InMemoryContentRepository):
        async def add_text(self, *a, **k):
            raise RuntimeError("db down")

    out = run(text_flow(ai_ok(), svc, Broken(), user(), TextRequest(kind="caption", topic="t")))
    assert out["variants"] == ["hello"] and out["id"] is None


# ------------------------------------------------------------- user isolation
def test_user_cannot_list_or_delete_another_users_content():
    content = InMemoryContentRepository()

    async def go():
        item = await content.add_text("alice", "caption", "en", None, "t", "secret")
        assert await content.list_texts("bob", 10, 0) == []
        assert await content.delete_text("bob", item) is False
        assert len(await content.list_texts("alice", 10, 0)) == 1
        assert await content.delete_text("alice", item) is True

    run(go())
