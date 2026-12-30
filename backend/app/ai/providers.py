"""Provider interfaces and the OpenAI-compatible text adapter.

Swapping vendors means writing another class with the same `complete` method
(or pointing the OpenAI-compatible adapter at a different base URL and model).
Image, video and search providers follow the same pattern in later stages.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any, Protocol


RETRY_STATUSES = (429, 500, 502, 503, 504)


class ProviderError(Exception):
    """A provider failed (network, auth, quota, bad response). Message is for logs only."""


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class TextProvider(Protocol):
    name: str

    async def complete(self, system: str, user: str) -> Completion: ...

    async def aclose(self) -> None: ...


class OpenAICompatTextProvider:
    """Works with any API that implements POST {base_url}/chat/completions
    (OpenAI and many compatible vendors). Not yet exercised against a live endpoint."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str, timeout: float = 60.0, client: Any = None,
                 temperature: float = 0.3, retry_delay: float = 1.0):
        self.name = name
        self._model = model
        # Low on purpose: replies must repeat the owner's facts, not improvise. Free-form chat uses the same value.
        self._temperature = temperature
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self._timeout = timeout
        self._client = client
        self._retry_delay = retry_delay

    def _get_client(self):
        if self._client is None:
            import httpx  # lazy: only needed when this provider is actually used

            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def complete(self, system: str, user: str) -> Completion:
        body = {
            "model": self._model,
            "temperature": self._temperature,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if "JSON" in system:  # only structured requests: free chat must come back as plain text
            body["response_format"] = {"type": "json_object"}
        try:
            resp = await self._get_client().post(self._url, headers=self._headers, json=body)
            if resp.status_code == 400:  # some models reject the optional parameters
                body = {k: v for k, v in body.items() if k not in ("temperature", "response_format")}
                resp = await self._get_client().post(self._url, headers=self._headers, json=body)
            if resp.status_code in RETRY_STATUSES:  # busy or briefly down: one more try
                await asyncio.sleep(self._retry_delay)
                resp = await self._get_client().post(self._url, headers=self._headers, json=body)
        except Exception as exc:  # network errors, timeouts
            raise ProviderError(f"{self.name}: request failed: {type(exc).__name__}") from exc

        if resp.status_code != 200:
            # the response body is not logged: it may echo back request or account details
            raise ProviderError(f"{self.name}: HTTP {resp.status_code}")
        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            if not isinstance(text, str):  # e.g. null for a refusal: the next provider may answer
                raise ValueError("no text")
            usage = data.get("usage") or {}
            return Completion(text, int(usage.get("prompt_tokens", 0)), int(usage.get("completion_tokens", 0)))
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(f"{self.name}: unexpected response shape") from exc
