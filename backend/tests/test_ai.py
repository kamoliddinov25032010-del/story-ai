import asyncio
import json

import pytest

from app.ai.providers import Completion, OpenAICompatTextProvider, ProviderError
from app.ai.service import AIService, parse_json_object
from app.errors import ServiceUnavailable


class Scripted:
    """Test double: returns scripted replies in order; an Exception entry is raised."""

    def __init__(self, name, replies):
        self.name, self.replies, self.calls = name, list(replies), []

    async def complete(self, system, user):
        self.calls.append((system, user))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return Completion(reply, 10, 20)


def run(coro):
    return asyncio.run(coro)


# ----------------------------------------------------------------- JSON parse
def test_parse_handles_code_fences_and_chatter():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('Here you go: {"a": 1} hope it helps') == {"a": 1}


@pytest.mark.parametrize("bad", ["", "no json", "[1,2]", "{broken"])
def test_parse_rejects_garbage(bad):
    with pytest.raises(ValueError):
        parse_json_object(bad)


# -------------------------------------------------------------------- service
def test_reply_is_validated_and_corrected_once():
    good = json.dumps({"can_answer": True, "reply": "Salom!"})
    result = run(AIService([Scripted("a", ["not json", good])]).generate_reply("info", [], "salom"))
    assert result.data.reply == "Salom!"


def test_falls_back_to_second_provider_on_error():
    bad = Scripted("bad", [ProviderError("HTTP 500")])
    good = Scripted("good", [json.dumps({"can_answer": False, "reply": ""})])
    result = run(AIService([bad, good]).generate_reply("info", [], "narx?"))
    assert result.provider == "good" and result.data.can_answer is False


def test_timeout_moves_to_next_provider():
    class Slow:
        name = "slow"

        async def complete(self, system, user):
            await asyncio.sleep(1)

    good = Scripted("good", [json.dumps({"can_answer": True, "reply": "ok"})])
    result = run(AIService([Slow(), good], timeout_seconds=0.05).generate_reply("info", [], "x"))
    assert result.provider == "good"


def test_all_providers_failing_gives_safe_error():
    svc = AIService([Scripted("a", [ProviderError("secret detail")]), Scripted("b", [ProviderError("x")])])
    with pytest.raises(ServiceUnavailable) as exc:
        run(svc.generate_reply("info", [], "x"))
    assert "secret" not in exc.value.message


def test_no_providers_configured():
    with pytest.raises(ServiceUnavailable):
        run(AIService([]).generate_reply("info", [], "x"))


# ------------------------------------------------- OpenAI-compatible adapter
class FakeResp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


class FakeClient:
    def __init__(self, resp=None, exc=None):
        self.resp, self.exc, self.sent = resp, exc, None

    async def post(self, url, headers, json):
        self.sent = (url, headers, json)
        if self.exc:
            raise self.exc
        return self.resp


def provider(client):
    return OpenAICompatTextProvider("t", "https://api.example.com/v1/", "KEY", "m1", client=client)


def test_adapter_parses_success_and_sends_expected_request():
    body = {"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 5, "completion_tokens": 7}}
    client = FakeClient(FakeResp(200, body))
    out = run(provider(client).complete("sys", "usr"))
    assert (out.text, out.input_tokens, out.output_tokens) == ("{}", 5, 7)
    url, headers, sent = client.sent
    assert url == "https://api.example.com/v1/chat/completions" and headers["Authorization"] == "Bearer KEY"
    assert sent["model"] == "m1" and sent["messages"][0]["role"] == "system"


@pytest.mark.parametrize("client", [
    FakeClient(FakeResp(429, {})),
    FakeClient(FakeResp(200, {"unexpected": 1})),
    FakeClient(FakeResp(200, ValueError("bad json"))),
    FakeClient(exc=TimeoutError()),
])
def test_adapter_wraps_all_failures_without_leaking_key(client):
    with pytest.raises(ProviderError) as exc:
        run(provider(client).complete("s", "u"))
    assert "KEY" not in str(exc.value)
