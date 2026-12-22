import asyncio

import pytest

from app.admin import AdminService, InMemoryAdminRepository
from app.errors import Forbidden, NotFound
from app.repositories import InMemoryUserRepository
from app.security.telegram_auth import TelegramUser


def run(c):
    return asyncio.run(c)


def make():
    users, repo = InMemoryUserRepository(), InMemoryAdminRepository()
    repo._users = users
    return AdminService(repo, users, frozenset({1})), users, repo


def test_ban_blocks_user_and_is_audited():
    svc, users, repo = make()

    async def go():
        await users.upsert_from_telegram(TelegramUser(id=50, first_name="X"))
        assert (await svc.set_ban(1, 50, True))["is_banned"] is True
        assert (await users.get_by_telegram_id(50)).is_banned
        await svc.set_ban(1, 50, False)
        assert not (await users.get_by_telegram_id(50)).is_banned

    run(go())
    assert [l["action"] for l in repo.logs] == ["ban", "unban"] and repo.logs[0]["admin_telegram_id"] == 1


def test_admins_cannot_be_banned():
    svc, users, _ = make()
    run(users.upsert_from_telegram(TelegramUser(id=1, first_name="Admin")))
    with pytest.raises(Forbidden):
        run(svc.set_ban(1, 1, True))


def test_ban_unknown_user_is_404():
    with pytest.raises(NotFound):
        run(make()[0].set_ban(1, 999, True))


def test_stats_and_failed_jobs_are_audited():
    svc, users, repo = make()
    run(users.upsert_from_telegram(TelegramUser(id=5, first_name="A")))
    assert run(svc.stats(1))["total_users"] == 1
    assert run(svc.failed_jobs(1, 10)) == {"items": []}
    assert [l["action"] for l in repo.logs] == ["view_stats", "view_failed_jobs"]
