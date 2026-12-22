"""Image generation as background jobs.

POST /images returns immediately with a job id (the HTTP request never waits
for the provider). A background task runs the provider with timeout and retries,
stores the image in private storage, and only then marks the job `succeeded`.
Any failure marks it `failed` and refunds the quota.

Limitation: tasks run inside this process. If the server restarts mid-job the
job stays `running`; a Redis-backed queue with stale-job recovery is a later step.
"""
from __future__ import annotations

import asyncio
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Callable, Protocol

from app.ai.image_providers import ImageProvider, InvalidImage, build_image_prompt, detect_mime
from app.ai.providers import ProviderError
from app.ai.schemas import ImageRequest
from app.errors import NotFound, ServiceUnavailable
from app.usage import UsageService

log = logging.getLogger("storyai.images")

SAFE_ERRORS = {
    "timeout": "Image generation took too long. Please try again.",
    "provider_error": "The image service is unavailable right now. Please try again.",
    "invalid_image": "The generated image was not usable. Please try again.",
    "internal_error": "Something went wrong. Please try again.",
}
EXTENSIONS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class ImageRepository(Protocol):
    async def create_job(self, user_id: str, input: dict, provider: str) -> str: ...
    async def update_job(self, job_id: str, **fields: Any) -> None: ...
    async def get_job(self, user_id: str, job_id: str) -> dict | None: ...
    async def add_image(self, user_id: str, job_id: str, prompt: str, style: str, aspect_ratio: str, storage_path: str) -> str: ...


class ImageStorage(Protocol):
    async def put(self, path: str, data: bytes, mime: str) -> None: ...
    async def signed_url(self, path: str, ttl_seconds: int) -> str: ...
    async def get(self, path: str) -> bytes: ...


class InMemoryImageRepository:
    def __init__(self):
        self.jobs: dict[str, dict] = {}
        self.images: dict[str, dict] = {}

    async def create_job(self, user_id, input, provider) -> str:
        job_id = str(uuid.uuid4())
        self.jobs[job_id] = {"id": job_id, "user_id": user_id, "kind": "image", "status": "queued", "input": input,
                             "provider": provider, "output": None, "error_code": None, "attempts": 0, "cost_micro_usd": 0}
        return job_id

    async def update_job(self, job_id, **fields) -> None:
        self.jobs[job_id].update(fields)

    async def get_job(self, user_id, job_id) -> dict | None:
        job = self.jobs.get(job_id)
        return dict(job) if job and job["user_id"] == user_id else None

    async def add_image(self, user_id, job_id, prompt, style, aspect_ratio, storage_path) -> str:
        image_id = str(uuid.uuid4())
        self.images[image_id] = {"id": image_id, "user_id": user_id, "job_id": job_id, "prompt": prompt, "style": style,
                                 "aspect_ratio": aspect_ratio, "storage_path": storage_path}
        return image_id


class InMemoryImageStorage:
    def __init__(self):
        self.files: dict[str, tuple[bytes, str]] = {}

    async def put(self, path, data, mime) -> None:
        self.files[path] = (data, mime)
        while len(self.files) > 20:  # bounded: the bot sends each image to the chat right away
            del self.files[next(iter(self.files))]

    async def get(self, path) -> bytes:
        return self.files[path][0]

    async def signed_url(self, path, ttl_seconds) -> str:
        return f"memory://{path}?ttl={ttl_seconds}"


class ImageService:
    def __init__(
        self,
        provider: ImageProvider | None,
        repo: ImageRepository,
        storage: ImageStorage,
        usage: UsageService,
        timeout_seconds: float = 120.0,
        attempts: int = 2,
        backoff_seconds: float = 2.0,
        sleep: Callable[[float], Any] = asyncio.sleep,
    ):
        self._provider, self._repo, self._storage, self._usage = provider, repo, storage, usage
        self._timeout, self._attempts, self._backoff, self._sleep = timeout_seconds, attempts, backoff_seconds, sleep
        self._tasks: set[asyncio.Task] = set()
        self._by_job: dict[str, asyncio.Task] = {}

    @property
    def configured(self) -> bool:
        return self._provider is not None

    async def wait(self, user_id: str, job_id: str) -> tuple[bytes | None, str]:
        """Wait for a job: (image bytes, "") on success, (None, error code) on failure."""
        if (task := self._by_job.get(job_id)) is not None:
            await asyncio.shield(task)
        job = await self._repo.get_job(user_id, job_id)
        if job is None or job["status"] != "succeeded":
            code = (job or {}).get("error_code")
            return None, code if code in SAFE_ERRORS else "internal_error"
        return await self._storage.get(job["output"]["storage_path"]), ""

    async def submit(self, user_id: str, req: ImageRequest) -> str:
        if self._provider is None:
            raise ServiceUnavailable("Image generation is not configured.")
        await self._usage.consume(user_id, "image")  # raises QuotaExceeded before any cost is incurred
        try:
            job_id = await self._repo.create_job(
                user_id, {"prompt": req.prompt, "style": req.style, "aspect_ratio": req.aspect_ratio}, self._provider.name)
        except BaseException:
            await self._usage.refund(user_id, "image")
            raise
        task = asyncio.create_task(self._run(user_id, job_id, req))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        self._by_job[job_id] = task
        task.add_done_callback(lambda _: self._by_job.pop(job_id, None))
        return job_id

    async def drain(self) -> None:
        """Wait for running jobs (used by tests and graceful shutdown)."""
        if self._tasks:
            await asyncio.gather(*list(self._tasks), return_exceptions=True)

    async def status(self, user_id: str, job_id: str) -> dict:
        job = await self._repo.get_job(user_id, job_id)  # scoped by owner: others get 404
        if job is None:
            raise NotFound()
        out: dict = {"id": job["id"], "status": job["status"]}
        if job["status"] == "failed":
            out["error"] = {"code": job["error_code"], "message": SAFE_ERRORS.get(job["error_code"], SAFE_ERRORS["internal_error"])}
        if job["status"] == "succeeded" and job.get("output"):
            image = job["output"]
            out["image"] = {"id": image["image_id"], "aspect_ratio": image["aspect_ratio"],
                            "url": await self._storage.signed_url(image["storage_path"], 3600)}
        return out

    async def _run(self, user_id: str, job_id: str, req: ImageRequest) -> None:
        succeeded = False
        code = "internal_error"
        try:
            await self._repo.update_job(job_id, status="running", started_at=_now())
            prompt = build_image_prompt(req.prompt, req.style)
            result = mime = None
            attempts_made = 0
            for attempt in range(1, self._attempts + 1):
                attempts_made = attempt
                try:
                    result = await asyncio.wait_for(self._provider.generate(prompt, req.aspect_ratio), self._timeout)
                    mime = detect_mime(result.data)
                    break
                except asyncio.TimeoutError:
                    code, result = "timeout", None
                except ProviderError as exc:
                    log.warning("image provider failed job=%s: %s", job_id, exc)
                    code, result = "provider_error", None
                except InvalidImage as exc:
                    log.warning("invalid image job=%s: %s", job_id, exc)
                    code, result = "invalid_image", None
                if attempt < self._attempts:
                    await self._sleep(self._backoff * attempt)

            if result is None:
                await self._repo.update_job(job_id, status="failed", error_code=code, attempts=attempts_made, finished_at=_now())
                return

            path = f"{user_id}/{job_id}.{EXTENSIONS[mime]}"
            await self._storage.put(path, result.data, mime)
            image_id = await self._repo.add_image(user_id, job_id, req.prompt, req.style, req.aspect_ratio, path)
            # success is recorded only after the provider returned a valid image AND it is stored
            await self._repo.update_job(
                job_id, status="succeeded", attempts=attempts_made, cost_micro_usd=result.cost_micro_usd, finished_at=_now(),
                output={"image_id": image_id, "storage_path": path, "aspect_ratio": req.aspect_ratio})
            succeeded = True
        except Exception:
            log.exception("image job crashed job=%s", job_id)
            code = "internal_error"
            try:
                await self._repo.update_job(job_id, status="failed", error_code=code, finished_at=_now())
            except Exception:
                log.exception("could not mark job failed job=%s", job_id)
        finally:
            if not succeeded:
                try:
                    await self._usage.refund(user_id, "image")
                except Exception:
                    log.exception("refund failed user=%s job=%s", user_id, job_id)
