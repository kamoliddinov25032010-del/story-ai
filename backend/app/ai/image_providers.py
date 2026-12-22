"""Image provider interface and an OpenAI-compatible adapter.

Provider-specific details (supported pixel sizes, response format) live inside
the adapter, so changing vendor never touches the rest of the app.
"""
from __future__ import annotations

import base64
from dataclasses import dataclass
from typing import Any, Protocol

from app.ai.providers import ProviderError

MAX_IMAGE_BYTES = 10 * 1024 * 1024

STYLE_HINTS = {
    "minimalist": "minimalist composition, lots of negative space, clean shapes, soft muted palette",
    "cinematic": "cinematic lighting, dramatic depth of field, film still look",
    "luxury": "luxury premium aesthetic, elegant, refined materials, soft golden light",
    "modern": "modern clean design, contemporary, crisp and balanced",
    "futuristic": "futuristic, neon accents, sleek high-tech atmosphere",
    "editorial": "editorial magazine photography style, considered composition",
    "realistic": "photorealistic, natural lighting, high detail",
    "3d": "3D render, soft studio lighting, smooth materials",
    "artistic": "artistic illustration, expressive brush texture, rich color",
}

# Default pixel sizes per aspect ratio (OpenAI-style). Override per vendor if needed.
DEFAULT_SIZES = {"9:16": "1024x1792", "1:1": "1024x1024", "4:5": "1024x1280"}
# GPT image models take custom sizes (multiples of 16), so 9:16 can be exact.
GPT_IMAGE_SIZES = {"9:16": "1152x2048", "1:1": "1024x1024", "4:5": "1024x1280"}


def build_image_prompt(prompt: str, style: str) -> str:
    return f"{prompt}. Style: {STYLE_HINTS[style]}. No text, watermarks or logos unless requested in the description."


class InvalidImage(Exception):
    pass


def detect_mime(data: bytes) -> str:
    """Identify by magic bytes; never trust a provider-declared type."""
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise InvalidImage("empty or oversized image")
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    raise InvalidImage("unsupported image format")


@dataclass(frozen=True)
class ImageResult:
    data: bytes
    cost_micro_usd: int = 0


class ImageProvider(Protocol):
    name: str

    async def generate(self, prompt: str, aspect_ratio: str) -> ImageResult: ...


class OpenAICompatImageProvider:
    """POST {base_url}/images/generations with b64_json output.
    Tested only against a stubbed HTTP client, never a live API."""

    def __init__(self, name: str, base_url: str, api_key: str, model: str, cost_micro_usd: int = 0,
                 timeout: float = 120.0, sizes: dict[str, str] | None = None, client: Any = None):
        self.name = name
        self._model, self._cost = model, cost_micro_usd
        self._url = f"{base_url.rstrip('/')}/images/generations"
        self._headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        self._is_gpt_image = model.startswith("gpt-image")
        default_sizes = GPT_IMAGE_SIZES if self._is_gpt_image else DEFAULT_SIZES
        self._timeout, self._sizes, self._client = timeout, sizes or default_sizes, client

    def _get_client(self):
        if self._client is None:
            import httpx

            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def generate(self, prompt: str, aspect_ratio: str) -> ImageResult:
        body = {"model": self._model, "prompt": prompt, "n": 1, "size": self._sizes[aspect_ratio]}
        if not self._is_gpt_image:  # GPT image models reject it and always return base64
            body["response_format"] = "b64_json"
        try:
            resp = await self._get_client().post(self._url, headers=self._headers, json=body)
        except Exception as exc:
            raise ProviderError(f"{self.name}: request failed: {type(exc).__name__}") from exc
        if resp.status_code != 200:
            raise ProviderError(f"{self.name}: HTTP {resp.status_code} {str(getattr(resp, 'text', ''))[:200]}")
        try:
            return ImageResult(base64.b64decode(resp.json()["data"][0]["b64_json"], validate=True), self._cost)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(f"{self.name}: unexpected response shape") from exc
