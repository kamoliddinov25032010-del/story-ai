import asyncio
import base64

import pytest
from pydantic import ValidationError

from app.ai.image_providers import ImageResult, InvalidImage, OpenAICompatImageProvider, detect_mime
from app.ai.providers import ProviderError
from app.ai.schemas import ImageRequest
from app.errors import NotFound, QuotaExceeded, ServiceUnavailable
from app.images import ImageService, InMemoryImageRepository, InMemoryImageStorage
from app.usage import InMemoryPlanRepository, InMemoryUsageStore, UsageService

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
REQ = ImageRequest(prompt="a red coffee cup on marble", style="luxury", aspect_ratio="9:16")


def run(coro):
    return asyncio.run(coro)


class Scripted:
    name = "img"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    async def generate(self, prompt, aspect_ratio):
        self.calls += 1
        r = self.replies.pop(0)
        if isinstance(r, BaseException):
            raise r
        if r == "slow":
            await asyncio.sleep(1)
        return r


def build(provider, **kw):
    usage = UsageService(InMemoryPlanRepository(), InMemoryUsageStore())
    repo, storage = InMemoryImageRepository(), InMemoryImageStorage()

    async def nosleep(_):
        pass

    svc = ImageService(provider, repo, storage, usage, backoff_seconds=0, sleep=nosleep, **kw)
    return svc, repo, storage, usage


async def used(usage, uid="u1"):
    return (await usage.snapshot(uid))["features"]["image"]["used"]


# ------------------------------------------------------------------ requests
def test_request_validation():
    with pytest.raises(ValidationError):
        ImageRequest(prompt="ab")
    with pytest.raises(ValidationError):
        ImageRequest(prompt="ok prompt", aspect_ratio="16:9")
    with pytest.raises(ValidationError):
        ImageRequest(prompt="x" * 501)


@pytest.mark.parametrize("data,mime", [(PNG, "image/png"), (b"\xff\xd8\xff\xe0" + b"0" * 9, "image/jpeg"),
                                       (b"RIFF0000WEBP" + b"0" * 4, "image/webp")])
def test_detect_mime(data, mime):
    assert detect_mime(data) == mime


@pytest.mark.parametrize("bad", [b"", b"<html>not an image</html>", b"GIF89a....", b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024)])
def test_detect_mime_rejects(bad):
    with pytest.raises(InvalidImage):
        detect_mime(bad)


# -------------------------------------------------------------------- service
def test_success_flow_is_async_and_stores_privately():
    async def go():
        svc, repo, storage, usage = build(Scripted([ImageResult(PNG, 40000)]))
        job_id = await svc.submit("u1", REQ)
        assert (await svc.status("u1", job_id))["status"] in ("queued", "running")  # not claimed done yet
        await svc.drain()
        st = await svc.status("u1", job_id)
        assert st["status"] == "succeeded" and st["image"]["url"].startswith("memory://u1/")
        assert repo.jobs[job_id]["cost_micro_usd"] == 40000 and repo.jobs[job_id]["attempts"] == 1
        assert list(storage.files)[0].startswith("u1/") and len(repo.images) == 1
        assert await used(usage) == 1

    run(go())


def test_retry_then_success():
    async def go():
        p = Scripted([ProviderError("503"), ImageResult(PNG)])
        svc, repo, _, _ = build(p)
        job_id = await svc.submit("u1", REQ)
        await svc.drain()
        assert p.calls == 2 and repo.jobs[job_id]["status"] == "succeeded" and repo.jobs[job_id]["attempts"] == 2

    run(go())


def test_provider_failure_marks_failed_and_refunds():
    async def go():
        svc, repo, storage, usage = build(Scripted([ProviderError("secret-detail"), ProviderError("x")]))
        job_id = await svc.submit("u1", REQ)
        await svc.drain()
        st = await svc.status("u1", job_id)
        assert st["status"] == "failed" and st["error"]["code"] == "provider_error"
        assert "secret" not in str(st) and "image" not in st
        assert storage.files == {} and repo.images == {}
        assert await used(usage) == 0

    run(go())


def test_timeout_fails_and_refunds():
    async def go():
        svc, repo, _, usage = build(Scripted(["slow", "slow"]), timeout_seconds=0.05)
        job_id = await svc.submit("u1", REQ)
        await svc.drain()
        assert repo.jobs[job_id]["error_code"] == "timeout" and await used(usage) == 0

    run(go())


def test_invalid_image_bytes_are_never_stored():
    async def go():
        svc, repo, storage, usage = build(Scripted([ImageResult(b"<html>"), ImageResult(b"<html>")]))
        job_id = await svc.submit("u1", REQ)
        await svc.drain()
        assert repo.jobs[job_id]["error_code"] == "invalid_image" and storage.files == {} and await used(usage) == 0

    run(go())


def test_storage_crash_is_failed_and_refunded():
    class Broken(InMemoryImageStorage):
        async def put(self, *a):
            raise RuntimeError("disk full")

    async def go():
        svc, repo, _, usage = build(Scripted([ImageResult(PNG)]))
        svc._storage = Broken()
        job_id = await svc.submit("u1", REQ)
        await svc.drain()
        assert repo.jobs[job_id]["status"] == "failed" and await used(usage) == 0

    run(go())


def test_quota_blocks_before_provider_is_called():
    async def go():
        p = Scripted([ImageResult(PNG)] * 10)
        svc, *_ = build(p)
        for _ in range(3):  # free limit
            await svc.submit("u1", REQ)
        await svc.drain()
        calls = p.calls
        with pytest.raises(QuotaExceeded):
            await svc.submit("u1", REQ)
        assert p.calls == calls

    run(go())


def test_not_configured():
    svc, *_ = build(None)
    with pytest.raises(ServiceUnavailable):
        run(svc.submit("u1", REQ))


def test_other_users_cannot_see_the_job():
    async def go():
        svc, *_ = build(Scripted([ImageResult(PNG)]))
        job_id = await svc.submit("alice", REQ)
        await svc.drain()
        with pytest.raises(NotFound):
            await svc.status("bob", job_id)

    run(go())


# ----------------------------------------------------------- provider adapter
class Resp:
    def __init__(self, status, body):
        self.status_code, self._b = status, body

    def json(self):
        return self._b


class Client:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.sent = resp, exc, None

    async def post(self, url, headers, json):
        self.sent = (url, json)
        if self.exc:
            raise self.exc
        return self.resp


def test_adapter_success_and_request_shape():
    c = Client(Resp(200, {"data": [{"b64_json": base64.b64encode(PNG).decode()}]}))
    out = run(OpenAICompatImageProvider("i", "https://x/v1/", "KEY", "m", 123, client=c).generate("p", "4:5"))
    assert out.data == PNG and out.cost_micro_usd == 123
    assert c.sent[0] == "https://x/v1/images/generations" and c.sent[1]["size"] == "1024x1280"


@pytest.mark.parametrize("c", [Client(Resp(500, {})), Client(Resp(200, {"data": []})),
                               Client(Resp(200, {"data": [{"b64_json": "!!notb64"}]})), Client(exc=TimeoutError())])
def test_adapter_wraps_failures(c):
    with pytest.raises(ProviderError) as e:
        run(OpenAICompatImageProvider("i", "https://x/v1", "KEY", "m", client=c).generate("p", "1:1"))
    assert "KEY" not in str(e.value)
