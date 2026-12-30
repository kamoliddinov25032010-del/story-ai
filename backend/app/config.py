"""Bot settings, read from environment variables only. No credential is ever hardcoded."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit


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


def miniapp_url() -> str:
    """Public HTTPS address of the Mini App (MINIAPP_URL). Telegram opens Web Apps only over HTTPS.
    Empty means the Mini App button is not shown."""
    url = os.environ.get("MINIAPP_URL", "").strip()
    return url if url.startswith("https://") else ""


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

    telegram_bot_token: str = field(default="", repr=False)  # never printed with the settings
    admin_telegram_ids: frozenset[int] = frozenset()

    data_file: str = "data/store.json"  # JSON fallback and migration source; Railway needs a volume mounted here
    database_file: str = ""  # optional SQLite file; empty means plain JSON files (default)
    usage_utc_offset_hours: int = 5  # daily quotas reset at local midnight
    premium_stars: int = 150  # default price of the Pro plan, in Telegram Stars
    support_username: str = ""  # shown in /paysupport
    reply_delay_seconds: float = 5.0  # wait for the customer to finish typing

    text_provider: str = ""
    text_provider_base_url: str = ""
    text_provider_model: str = ""
    text_provider_api_key: str = field(default="", repr=False)
    ai_timeout_seconds: float = 60.0
    # used only when the first provider fails; empty = no fallback
    fallback_base_url: str = ""
    fallback_model: str = ""
    fallback_api_key: str = field(default="", repr=False)

    @property
    def is_production(self) -> bool:
        return self.app_env == "production"

    def validate_bot(self) -> None:
        if not self.telegram_bot_token:
            raise ConfigError("TELEGRAM_BOT_TOKEN is required (put it in the .env file)")
        if self.is_production and not self.data_file:
            raise ConfigError("DATA_FILE is required when APP_ENV=production (put it on a persistent volume)")

        for name, value in (("TEXT_PROVIDER_BASE_URL", self.text_provider_base_url),
                            ("TEXT_PROVIDER_FALLBACK_BASE_URL", self.fallback_base_url)):
            url = urlsplit(value)
            if url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
                raise ConfigError(f"{name} must use https: customer messages and the API key go there")

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Settings":
        e = os.environ if env is None else env
        e = {k: v for k, v in e.items() if v != ""}  # "KEY=" means "use the default"
        return cls(
            app_env=e.get("APP_ENV", "development"),
            log_level=e.get("LOG_LEVEL", "INFO"),
            telegram_bot_token=e.get("TELEGRAM_BOT_TOKEN", ""),
            admin_telegram_ids=_int_set(e.get("ADMIN_TELEGRAM_IDS")),
            data_file=e.get("DATA_FILE", "data/store.json"),
            database_file=e.get("DATABASE_FILE", ""),  # SQL is opt-in only
            usage_utc_offset_hours=int(e.get("USAGE_UTC_OFFSET_HOURS", "5")),
            premium_stars=int(e.get("PREMIUM_STARS", "150")),
            support_username=e.get("SUPPORT_USERNAME", "").lstrip("@"),
            reply_delay_seconds=float(e.get("REPLY_DELAY_SECONDS", "5")),
            text_provider=e.get("TEXT_PROVIDER", ""),
            text_provider_base_url=e.get("TEXT_PROVIDER_BASE_URL", ""),
            text_provider_model=e.get("TEXT_PROVIDER_MODEL", ""),
            text_provider_api_key=e.get("TEXT_PROVIDER_API_KEY", ""),
            fallback_base_url=e.get("TEXT_PROVIDER_FALLBACK_BASE_URL", ""),
            fallback_model=e.get("TEXT_PROVIDER_FALLBACK_MODEL", ""),
            fallback_api_key=e.get("TEXT_PROVIDER_FALLBACK_API_KEY", ""),
            ai_timeout_seconds=float(e.get("AI_TIMEOUT_SECONDS", "60")),
        )
