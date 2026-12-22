"""Generation flows: quota -> generate -> save, with refund on failure.

Kept separate from the HTTP layer so the rules are unit-testable without FastAPI.
"""
from __future__ import annotations

import json
import logging

from app.ai.schemas import IdeasRequest, TextRequest
from app.ai.service import AIService
from app.content import ContentRepository
from app.repositories import UserRecord
from app.usage import UsageService

log = logging.getLogger("storyai.flows")


async def ideas_flow(ai: AIService, usage: UsageService, content: ContentRepository, user: UserRecord, req: IdeasRequest) -> dict:
    await usage.consume(user.id, "ideas")
    try:
        result = await ai.generate_ideas(req)
    except BaseException:
        await usage.refund(user.id, "ideas")  # never charge for a failed generation
        raise
    ideas = [i.model_dump() for i in result.data.ideas]
    saved_id = await _save(content, user, "ideas", req.language, req.style, req.topic or req.category, json.dumps(ideas, ensure_ascii=False))
    log.info("ideas ok user=%s provider=%s tokens=%d/%d", user.id, result.provider, result.input_tokens, result.output_tokens)
    return {"id": saved_id, "ideas": ideas}


async def text_flow(ai: AIService, usage: UsageService, content: ContentRepository, user: UserRecord, req: TextRequest) -> dict:
    await usage.consume(user.id, "text")
    try:
        result = await ai.generate_text(req)
    except BaseException:
        await usage.refund(user.id, "text")
        raise
    body = json.dumps({"variants": result.data.variants, "hashtags": result.data.hashtags}, ensure_ascii=False)
    saved_id = await _save(content, user, req.kind, req.language, req.style, req.topic[:120], body)
    log.info("text ok user=%s provider=%s tokens=%d/%d", user.id, result.provider, result.input_tokens, result.output_tokens)
    return {"id": saved_id, "variants": result.data.variants, "hashtags": result.data.hashtags}


async def _save(content: ContentRepository, user: UserRecord, kind, language, style, title, body) -> str | None:
    """A storage failure must not throw away a result the user already paid quota for."""
    try:
        return await content.add_text(user.id, kind, language, style, title, body)
    except Exception:
        log.exception("saving generated content failed user=%s", user.id)
        return None
