"""AIService: one entry point for AI features.

For each request it tries the configured text providers in order. A provider
that errors or times out is skipped; a provider that returns invalid JSON gets
one corrective retry. The result carries provider name and token usage so that
cost tracking can be added when persistence lands.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
from dataclasses import dataclass
from typing import Generic, TypeVar

from pydantic import BaseModel, ValidationError

from app.ai.prompts import ideas_prompt, reply_prompt, text_prompt
from app.ai.providers import ProviderError, TextProvider
from app.ai.schemas import IdeasOutput, IdeasRequest, ReplyOutput, TextOutput, TextRequest
from app.errors import ServiceUnavailable

log = logging.getLogger("storyai.ai")
T = TypeVar("T", bound=BaseModel)

CHAT_SYSTEM = (
    "You are a friendly, concise AI assistant inside a Telegram bot. Answer in the language the user writes in "
    "(Uzbek, Russian or English). Keep answers short and practical. Do not claim to be a human. "
    "If asked for medical, legal or financial decisions, give general information and suggest a professional."
)
CHAT_MAX_CHARS = 1000

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


@dataclass(frozen=True)
class Generation(Generic[T]):
    data: T
    provider: str
    input_tokens: int
    output_tokens: int


def parse_json_object(text: str) -> dict:
    cleaned = _FENCE.sub("", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found")
    value = json.loads(cleaned[start : end + 1])
    if not isinstance(value, dict):
        raise ValueError("JSON root is not an object")
    return value


class AIService:
    def __init__(self, text_providers: list[TextProvider], timeout_seconds: float = 60.0, invalid_retries: int = 1):
        self._text = text_providers
        self._timeout = timeout_seconds
        self._invalid_retries = invalid_retries

    @property
    def text_configured(self) -> bool:
        return bool(self._text)

    async def aclose(self) -> None:
        for provider in self._text:
            close = getattr(provider, "aclose", None)
            if close is not None:
                await close()

    async def generate_reply(self, info: str, history: list[tuple[str, str]], message: str,
                             tone: str = "normal") -> Generation[ReplyOutput]:
        system, user = reply_prompt(info, history, message, tone)
        return await self._structured(system, user, ReplyOutput)

    async def generate_ideas(self, req: IdeasRequest) -> Generation[IdeasOutput]:
        system, user = ideas_prompt(req)
        result = await self._structured(system, user, IdeasOutput)
        # never return more than the user asked for
        return Generation(IdeasOutput(ideas=result.data.ideas[: req.count]), result.provider, result.input_tokens, result.output_tokens)

    async def generate_text(self, req: TextRequest) -> Generation[TextOutput]:
        system, user = text_prompt(req)
        result = await self._structured(system, user, TextOutput)
        return Generation(
            TextOutput(variants=result.data.variants[: req.variants], hashtags=result.data.hashtags),
            result.provider, result.input_tokens, result.output_tokens,
        )

    async def generate_chat(self, history: list[tuple[str, str]], message: str) -> str:
        """Free-text answer for the bot's /chat mode. `history` is (role, text) pairs, role 'user' or 'bot'."""
        if not self._text:
            raise ServiceUnavailable("Text generation is not configured.")
        lines = [f"{'User' if role == 'user' else 'Assistant'}: {text}" for role, text in history]
        transcript = "\n".join([*lines, f"User: {message}", "Assistant:"])
        for provider in self._text:
            try:
                completion = await asyncio.wait_for(provider.complete(CHAT_SYSTEM, transcript), self._timeout)
            except (ProviderError, asyncio.TimeoutError) as exc:
                log.warning("chat provider %s failed: %s", provider.name, exc or "timeout")
                continue
            reply = completion.text.strip()
            if reply:
                return reply[:CHAT_MAX_CHARS]
        raise ServiceUnavailable("Could not answer right now. Please try again.")

    async def _structured(self, system: str, user: str, model: type[T]) -> Generation[T]:
        if not self._text:
            raise ServiceUnavailable("Text generation is not configured.")

        in_tok = out_tok = 0
        for provider in self._text:
            correction = ""
            for attempt in range(self._invalid_retries + 1):
                try:
                    completion = await asyncio.wait_for(provider.complete(system + correction, user), self._timeout)
                except (ProviderError, asyncio.TimeoutError) as exc:
                    log.warning("provider %s failed: %s", provider.name, exc or "timeout")
                    break  # try the next provider
                in_tok += completion.input_tokens
                out_tok += completion.output_tokens
                try:
                    data = model.model_validate(parse_json_object(completion.text))
                    return Generation(data, provider.name, in_tok, out_tok)
                except (ValueError, ValidationError) as exc:
                    log.warning("provider %s returned invalid output (attempt %d): %s", provider.name, attempt + 1, type(exc).__name__)
                    correction = "\n\nYour previous reply was not valid. Reply with ONLY the JSON object in exactly the shape described."
        raise ServiceUnavailable("Could not generate content right now. Please try again.")
