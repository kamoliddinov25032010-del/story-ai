"""Application settings, read from environment variables only.

No credential is ever hardcoded. Missing required values raise a clear error
at startup in production, instead of failing later in a confusing way.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


class ConfigError(RuntimeError):
    pass


def load_dotenv(*paths: str) -> None:
    """Minimal .env reader (works on Windows too). Real environment variables win."""
    for path in paths or (".env", "../.env"):
        file = Path(path)
        if not file.is_file():
            continue
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            value = value.strip()
            if value[:1] in ("'", '"') and value.endswith(value[:1]) and len(value) > 1:
                value = value[1:-1]
            else:
                value = value.split(" #", 1)[0].strip()
                if value.startswith("#"):
                    value = ""
            os.environ.setdefault(key.strip(), value)
        return


def _csv(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _int_set(value: str | None) -> frozenset[int]:
    out: set[int] = set()
    for item in _csv(value):
        try:
            out.add(int(item))
        except ValueError as exc:
            raise ConfigError(f"ADMIN_TELEGRAM_IDS contains a non-numeric value: {item!r}") from exc
    return frozenset(out)


@dataclass(frozen=True)
class Settings:
    app_env: str = "development"
    log_level: str = "INFO"
    allowed_origins: list[str] = field(default_factory=list)

    telegram_bot_token: str = ""
    mini_app_url: str = ""
    init_data_max_age_seconds: int = 3600

    session_secret: str = ""
    session_ttl_seconds: int = 86400
    admin_telegram_ids: frozenset[int] = frozenset()

    rate_limit_per_minute: int = 60
    auth_rate_limit_per_minute: int = 10

    supabase_url: str = ""
    supabase_service_role_key: str = ""
    redis_url: str = ""

    text_provider: str = ""
    text_provider_base_url: str = ""
    text_provider_model: str = ""
    text_provider_api_key: str = ""
    ai_timeout_seconds: float = 60.0

    image_provider: str = ""
    image_provider_base_url: str = ""
    image_provider_model: str = ""
    image_provider_api_key: str = ""
    image_cost_micro_usd: int = 0  # flat provider cost per image, 1e-6 USD; 0 = unknown
    image_timeout_seconds: float = 120.0
    storage_bucket: str = "story-ai-private"

    youtube_api_key: str = ""

    data_file: str = "data/store.json"  # used only without Supabase
    usage_utc_offset_hours: int = 5
    premium_stars: int = 150  # price of 30 days, in Telegram Stars
    support_username: str = ""  # shown in /paysupport
    reply_delay_seconds: float = 5.0  # wait for the customer to finish typing

    # Proposed TEST prices (UZS per month), configurable. Not market-validated.
    pro_price_uzs: int = 29900
    business_price_uzs: int = 79900

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def validate_bot(self) -> None:
        """The bot alone needs no session secret, CORS origins or database."""
        if not self.telegram_bot_token:
            raise ConfigError("TELEGRAM_BOT_TOKEN is required (put it in the .env file)")
        if bool(self.supabase_url) != bool(self.supabase_service_role_key):
            raise ConfigError("set both SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, or neither")
        if self.supabase_url:
            raise ConfigError("the assistant bot does not support Supabase yet: remove SUPABASE_* variables")
        if self.is_production and not self.data_file:
            raise ConfigError("DATA_FILE is required when APP_ENV=production (put it on a persistent volume)")

    def validate(self) -> None:
        problems: list[str] = []
        if not self.telegram_bot_token:
            problems.append("TELEGRAM_BOT_TOKEN is required")
        if len(self.session_secret) < 32:
            problems.append("SESSION_SECRET must be at least 32 characters")
        if self.is_production:
            if not self.supabase_url or not self.supabase_service_role_key:
                problems.append("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required in production")
            if not self.allowed_origins:
                problems.append("ALLOWED_ORIGINS is required in production")
        if problems:
            raise ConfigError("; ".join(problems))

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        e = os.environ if env is None else env
        e = {k: v for k, v in e.items() if v != ""}  # "KEY=" means "use the default"
        return cls(
            app_env=e.get("APP_ENV", "development"),
            log_level=e.get("LOG_LEVEL", "INFO"),
            allowed_origins=_csv(e.get("ALLOWED_ORIGINS")),
            telegram_bot_token=e.get("TELEGRAM_BOT_TOKEN", ""),
            mini_app_url=e.get("MINI_APP_URL", ""),
            init_data_max_age_seconds=int(e.get("INIT_DATA_MAX_AGE_SECONDS", "3600")),
            session_secret=e.get("SESSION_SECRET", ""),
            session_ttl_seconds=int(e.get("SESSION_TTL_SECONDS", "86400")),
            admin_telegram_ids=_int_set(e.get("ADMIN_TELEGRAM_IDS")),
            rate_limit_per_minute=int(e.get("RATE_LIMIT_PER_MINUTE", "60")),
            auth_rate_limit_per_minute=int(e.get("AUTH_RATE_LIMIT_PER_MINUTE", "10")),
            supabase_url=e.get("SUPABASE_URL", ""),
            supabase_service_role_key=e.get("SUPABASE_SERVICE_ROLE_KEY", ""),
            redis_url=e.get("REDIS_URL", ""),
            text_provider=e.get("TEXT_PROVIDER", ""),
            text_provider_base_url=e.get("TEXT_PROVIDER_BASE_URL", ""),
            text_provider_model=e.get("TEXT_PROVIDER_MODEL", ""),
            text_provider_api_key=e.get("TEXT_PROVIDER_API_KEY", ""),
            ai_timeout_seconds=float(e.get("AI_TIMEOUT_SECONDS", "60")),
            image_provider=e.get("IMAGE_PROVIDER", ""),
            image_provider_base_url=e.get("IMAGE_PROVIDER_BASE_URL", ""),
            image_provider_model=e.get("IMAGE_PROVIDER_MODEL", ""),
            image_provider_api_key=e.get("IMAGE_PROVIDER_API_KEY", ""),
            image_cost_micro_usd=int(e.get("IMAGE_COST_MICRO_USD", "0")),
            image_timeout_seconds=float(e.get("IMAGE_TIMEOUT_SECONDS", "120")),
            storage_bucket=e.get("STORAGE_BUCKET", "story-ai-private"),
            youtube_api_key=e.get("YOUTUBE_API_KEY", ""),
            data_file=e.get("DATA_FILE", "data/store.json"),
            premium_stars=int(e.get("PREMIUM_STARS", "150")),
            support_username=e.get("SUPPORT_USERNAME", "").lstrip("@"),
            reply_delay_seconds=float(e.get("REPLY_DELAY_SECONDS", "5")),
            usage_utc_offset_hours=int(e.get("USAGE_UTC_OFFSET_HOURS", "5")),
            pro_price_uzs=int(e.get("PRO_PRICE_UZS", "29900")),
            business_price_uzs=int(e.get("BUSINESS_PRICE_UZS", "79900")),
        )


@lru_cache
def get_settings() -> Settings:
    s = Settings.from_env()
    s.validate()
    return s
