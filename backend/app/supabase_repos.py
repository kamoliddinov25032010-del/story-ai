"""Supabase (PostgREST) implementations of plan, usage and content storage.

Server side only: uses the service-role key. NOT yet run against a live
Supabase project. Every query is explicitly scoped by user_id.
"""
from __future__ import annotations

from datetime import datetime

from app.content import TextItem
from app.usage import Subscription


def _client(base_url: str, key: str):
    import httpx  # lazy so unit tests do not need httpx

    return httpx.AsyncClient(
        base_url=f"{base_url.rstrip('/')}/rest/v1",
        headers={"apikey": key, "Authorization": f"Bearer {key}"},
        timeout=10.0,
    )


class SupabasePlanRepository:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def get_active_subscription(self, user_id: str) -> Subscription | None:
        r = await self._c.get("/subscriptions", params={
            "user_id": f"eq.{user_id}", "status": "eq.active", "select": "plan,expires_at",
            "order": "expires_at.desc.nullslast", "limit": 1,
        })
        r.raise_for_status()
        rows = r.json()
        if not rows:
            return None
        exp = rows[0]["expires_at"]
        return Subscription(rows[0]["plan"], datetime.fromisoformat(exp.replace("Z", "+00:00")) if exp else None)


class SupabaseUsageStore:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def consume(self, user_id, feature, limit, since, now) -> bool:
        r = await self._c.post("/rpc/consume_usage", json={
            "p_user": user_id, "p_feature": feature, "p_limit": limit, "p_period_start": since.isoformat(),
        })
        r.raise_for_status()
        return bool(r.json())

    async def refund(self, user_id, feature, now) -> None:
        r = await self._c.post("/usage_transactions", json={
            "user_id": user_id, "feature": feature, "delta": 1, "reason": "refund",
        })
        r.raise_for_status()

    async def used(self, user_id, feature, since) -> int:
        r = await self._c.get("/usage_transactions", params={
            "user_id": f"eq.{user_id}", "feature": f"eq.{feature}", "reason": "in.(generation,refund)",
            "created_at": f"gte.{since.isoformat()}", "select": "delta",
        })
        r.raise_for_status()
        return max(0, -sum(row["delta"] for row in r.json()))


class SupabaseContentRepository:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def add_text(self, user_id, kind, language, style, title, body) -> str:
        r = await self._c.post("/generated_texts", headers={"Prefer": "return=representation"}, json={
            "user_id": user_id, "kind": kind, "language": language, "style": style, "title": title, "body": body,
        })
        r.raise_for_status()
        return r.json()[0]["id"]

    async def list_texts(self, user_id, limit, offset) -> list[TextItem]:
        r = await self._c.get("/generated_texts", params={
            "user_id": f"eq.{user_id}", "order": "created_at.desc", "limit": limit, "offset": offset,
            "select": "id,user_id,kind,language,style,title,body,created_at",
        })
        r.raise_for_status()
        return [TextItem(**row) for row in r.json()]

    async def delete_text(self, user_id, item_id) -> bool:
        r = await self._c.delete("/generated_texts", headers={"Prefer": "return=representation"},
                                 params={"id": f"eq.{item_id}", "user_id": f"eq.{user_id}"})
        if r.status_code == 400:  # malformed uuid
            return False
        r.raise_for_status()
        return len(r.json()) > 0


class SupabaseImageRepository:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def create_job(self, user_id, input, provider) -> str:
        r = await self._c.post("/generation_jobs", headers={"Prefer": "return=representation"},
                               json={"user_id": user_id, "kind": "image", "provider": provider, "input": input})
        r.raise_for_status()
        return r.json()[0]["id"]

    async def update_job(self, job_id, **fields) -> None:
        r = await self._c.patch("/generation_jobs", params={"id": f"eq.{job_id}"}, json=fields)
        r.raise_for_status()

    async def get_job(self, user_id, job_id) -> dict | None:
        r = await self._c.get("/generation_jobs", params={
            "id": f"eq.{job_id}", "user_id": f"eq.{user_id}", "kind": "eq.image",
            "select": "id,status,error_code,output", "limit": 1})
        if r.status_code == 400:  # malformed uuid in the path
            return None
        r.raise_for_status()
        rows = r.json()
        return rows[0] if rows else None

    async def add_image(self, user_id, job_id, prompt, style, aspect_ratio, storage_path) -> str:
        r = await self._c.post("/generated_images", headers={"Prefer": "return=representation"}, json={
            "user_id": user_id, "job_id": job_id, "prompt": prompt, "style": style,
            "aspect_ratio": aspect_ratio, "storage_path": storage_path})
        r.raise_for_status()
        return r.json()[0]["id"]


class SupabaseImageStorage:
    def __init__(self, base_url: str, key: str, bucket: str):
        import httpx

        self._base = f"{base_url.rstrip('/')}/storage/v1"
        self._bucket = bucket
        self._c = httpx.AsyncClient(headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=30.0)

    async def put(self, path, data, mime) -> None:
        r = await self._c.post(f"{self._base}/object/{self._bucket}/{path}", content=data,
                               headers={"Content-Type": mime, "x-upsert": "false"})
        r.raise_for_status()

    async def get(self, path) -> bytes:
        r = await self._c.get(f"{self._base}/object/{self._bucket}/{path}")
        r.raise_for_status()
        return r.content

    async def signed_url(self, path, ttl_seconds) -> str:
        r = await self._c.post(f"{self._base}/object/sign/{self._bucket}/{path}", json={"expiresIn": ttl_seconds})
        r.raise_for_status()
        return f"{self._base}{r.json()['signedURL']}"


class SupabaseVideoRepository:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def add_search(self, user_id, query, provider, count) -> None:
        r = await self._c.post("/video_search_history", json={
            "user_id": user_id, "query": query, "provider": provider, "result_count": count})
        r.raise_for_status()

    async def save_link(self, user_id, title, url, source) -> str:
        r = await self._c.post("/saved_content", headers={"Prefer": "return=representation"}, json={
            "user_id": user_id, "content_type": "video_link", "title": title, "url": url, "source": source})
        r.raise_for_status()
        return r.json()[0]["id"]

    async def list_links(self, user_id, limit, offset) -> list[dict]:
        r = await self._c.get("/saved_content", params={
            "user_id": f"eq.{user_id}", "content_type": "eq.video_link", "order": "created_at.desc",
            "limit": limit, "offset": offset, "select": "id,title,url,source,created_at"})
        r.raise_for_status()
        return r.json()

    async def count_links(self, user_id) -> int:
        r = await self._c.get("/saved_content", headers={"Prefer": "count=exact"}, params={
            "user_id": f"eq.{user_id}", "content_type": "eq.video_link", "select": "id", "limit": 1})
        r.raise_for_status()
        return int(r.headers.get("content-range", "0/0").split("/")[-1] or 0)

    async def delete_link(self, user_id, link_id) -> bool:
        r = await self._c.delete("/saved_content", headers={"Prefer": "return=representation"}, params={
            "id": f"eq.{link_id}", "user_id": f"eq.{user_id}", "content_type": "eq.video_link"})
        if r.status_code == 400:
            return False
        r.raise_for_status()
        return len(r.json()) > 0


class SupabaseAdminRepository:
    def __init__(self, base_url: str, key: str):
        self._c = _client(base_url, key)

    async def stats(self) -> dict:
        r = await self._c.post("/rpc/admin_stats", json={})
        r.raise_for_status()
        return r.json()

    async def failed_jobs(self, limit) -> list[dict]:
        r = await self._c.get("/generation_jobs", params={
            "status": "eq.failed", "order": "created_at.desc", "limit": limit,
            "select": "id,kind,provider,error_code,attempts,created_at"})
        r.raise_for_status()
        return r.json()

    async def log(self, admin_telegram_id, action, target_type, target_id, details) -> None:
        r = await self._c.post("/admin_logs", json={
            "admin_telegram_id": admin_telegram_id, "action": action, "target_type": target_type,
            "target_id": target_id, "details": details})
        r.raise_for_status()
