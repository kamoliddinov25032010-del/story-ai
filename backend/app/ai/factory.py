from __future__ import annotations

from app.ai.providers import OpenAICompatTextProvider, TextProvider
from app.ai.service import AIService
from app.config import Settings


def build_ai_service(settings: Settings) -> AIService:
    """The provider is created only when fully configured; otherwise AI replies are simply off."""
    providers: list[TextProvider] = []
    if settings.text_provider_api_key and settings.text_provider_base_url and settings.text_provider_model:
        providers.append(
            OpenAICompatTextProvider(
                name=settings.text_provider or "text",
                base_url=settings.text_provider_base_url,
                api_key=settings.text_provider_api_key,
                model=settings.text_provider_model,
                timeout=settings.ai_timeout_seconds,
            )
        )
    if settings.fallback_api_key and settings.fallback_base_url and settings.fallback_model:
        providers.append(
            OpenAICompatTextProvider(name="fallback", base_url=settings.fallback_base_url,
                                     api_key=settings.fallback_api_key, model=settings.fallback_model,
                                     timeout=settings.ai_timeout_seconds))
    return AIService(providers, timeout_seconds=settings.ai_timeout_seconds)
