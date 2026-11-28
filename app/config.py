"""Application configuration loaded from environment variables."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Environment-backed application settings."""

    gemini_api_key: str | None = None
    llm_model: str = "gemini-2.0-flash"
    llm_timeout_seconds: float = 12.0
    rate_limit_per_minute: int = 10
    aqi_cache_ttl_seconds: int = 900
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Build settings from environment variables."""
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("LLM_MODEL", "gemini-2.0-flash")
    return Settings(
        gemini_api_key=api_key if api_key else None,
        llm_model=model if model else "gemini-2.0-flash",
        llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "12")),
        rate_limit_per_minute=int(os.getenv("RATE_LIMIT_PER_MINUTE", "10")),
        aqi_cache_ttl_seconds=int(os.getenv("AQI_CACHE_TTL_SECONDS", "900")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
