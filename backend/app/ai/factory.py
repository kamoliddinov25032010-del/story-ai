from __future__ import annotations

from app.ai.providers import OpenAICompatTextProvider, TextProvider
from app.ai.service import AIService
from app.config import Settings


def build_image_provider(settings: Settings):
    if not (settings.image_provider_api_key and settings.image_provider_base_url and settings.image_provider_model):
        return None
    from app.ai.image_providers import OpenAICompatImageProvider

    return OpenAICompatImageProvider(
        settings.image_provider or "image", settings.image_provider_base_url, settings.image_provider_api_key,
        settings.image_provider_model, settings.image_cost_micro_usd, settings.image_timeout_seconds,
    )


def build_search_provider(settings: Settings):
    if not settings.youtube_api_key:
        return None
    from app.ai.search_providers import CachedSearchProvider, YouTubeSearchProvider

    return CachedSearchProvider(YouTubeSearchProvider(settings.youtube_api_key))


def build_ai_service(settings: Settings) -> AIService:
    """Providers are only created when fully configured; otherwise the AI
    endpoints answer 503 with a clear message instead of failing obscurely."""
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
    return AIService(providers, timeout_seconds=settings.ai_timeout_seconds)
