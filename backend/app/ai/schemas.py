"""Validated request and response models for Story Ideas and Text AI.

User text is length-limited and stripped of control characters. AI output is
validated against the output models before anything reaches the user.
"""
from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, StringConstraints, field_validator, model_validator

Language = Literal["uz", "ru", "en"]
Platform = Literal["instagram", "telegram", "tiktok", "general"]
IdeaCategory = Literal[
    "personal_life", "daily_lifestyle", "motivation", "friendship", "birthday", "love",
    "travel", "food", "fashion", "technology", "cars", "business", "products",
    "sales", "education", "entertainment", "custom",
]
WritingStyle = Literal[
    "professional", "minimalist", "funny", "emotional", "motivational",
    "luxury", "friendly", "business", "trendy", "creative",
]
TextKind = Literal[
    "instagram_story", "telegram_story", "caption", "post_description", "headline",
    "quote", "ad_copy", "product_description", "call_to_action", "hashtags",
]


def _clean(value):
    if not isinstance(value, str):
        return value
    return "".join(ch for ch in value if ch == "\n" or ord(ch) >= 32).strip()


def _short(max_length: int, min_length: int = 0):
    return Annotated[str, BeforeValidator(_clean), StringConstraints(max_length=max_length, min_length=min_length)]


# ------------------------------------------------------------------ requests
class IdeasRequest(BaseModel):
    category: IdeaCategory
    topic: _short(200) = ""
    mood: _short(50) = ""
    audience: _short(100) = ""
    platform: Platform = "instagram"
    language: Language = "uz"
    style: WritingStyle = "creative"
    count: int = Field(default=6, ge=5, le=10)

    @model_validator(mode="after")
    def _custom_needs_topic(self):
        if self.category == "custom" and not self.topic:
            raise ValueError("topic is required for a custom category")
        return self


class TextRequest(BaseModel):
    kind: TextKind
    topic: _short(300, min_length=1)
    details: _short(600) = ""
    audience: _short(100) = ""
    platform: Platform = "instagram"
    language: Language = "uz"
    style: WritingStyle = "friendly"
    variants: int = Field(default=2, ge=1, le=3)


ImageStyle = Literal["minimalist", "cinematic", "luxury", "modern", "futuristic", "editorial", "realistic", "3d", "artistic"]
AspectRatio = Literal["9:16", "1:1", "4:5"]


class ImageRequest(BaseModel):
    prompt: _short(500, min_length=3)
    style: ImageStyle = "modern"
    aspect_ratio: AspectRatio = "9:16"


class VideoSearchRequest(BaseModel):
    query: _short(120, min_length=2)
    max_results: int = Field(default=6, ge=1, le=10)


class SaveLinkRequest(BaseModel):
    title: _short(200, min_length=1)
    url: _short(500, min_length=10)
    source: _short(50, min_length=1)

    @field_validator("url")
    @classmethod
    def _https_only(cls, v: str) -> str:
        from urllib.parse import urlparse

        p = urlparse(v)
        if p.scheme != "https" or not p.hostname or p.username or p.password:
            raise ValueError("url must be a plain https link")
        return v


# ----------------------------------------------------------------- AI output
class StoryIdea(BaseModel):
    title: _short(120, 1)
    structure: list[_short(200, 1)] = Field(min_length=2, max_length=6)
    text: _short(600, 1)
    visual_suggestion: _short(300, 1)
    background: _short(200, 1)
    call_to_action: _short(150) | None = None


class IdeasOutput(BaseModel):
    ideas: list[StoryIdea] = Field(min_length=5, max_length=10)


class TextOutput(BaseModel):
    variants: list[_short(2000, 1)] = Field(min_length=1, max_length=3)
    hashtags: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("hashtags")
    @classmethod
    def _normalize_hashtags(cls, tags: list[str]) -> list[str]:
        out: list[str] = []
        for tag in tags:
            tag = "".join(ch for ch in str(tag) if ch.isalnum() or ch == "_")
            if tag and f"#{tag}" not in out:
                out.append(f"#{tag}")
        return out


class ReplyOutput(BaseModel):
    can_answer: bool
    reply: _short(1500) = ""
