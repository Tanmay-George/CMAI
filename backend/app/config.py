"""Environment-driven application configuration for CampusMind AI.

No secrets are hard-coded; all deployment settings come from environment variables
or an optional local .env file.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "CampusMind AI"
    app_version: str = "1.0.0"
    environment: str = "production"
    node_env: str = "production"  # Kept in sync for Infriqa App Intelligence compatibility
    port: int = 8080
    log_level: str = "INFO"

    # Database: PostgreSQL on Infriqa/cloud; safe SQLite fallback for local/zero-config demos
    database_url: str = "sqlite:///./data/campusmind.db"

    # CORS origins (comma-separated)
    cors_origins: str = "*"

    # Optional external LLM API configuration (OpenAI-compatible REST endpoint)
    llm_api_key: str = ""
    openai_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 12.0
    llm_disabled: bool = False  # Chaos-drill flag to force deterministic fallback

    # Anomaly detector defaults
    default_z_threshold: float = 2.5
    default_min_deviation_pct: float = 28.0

    # Auto-seed synthetic demo data if DB is empty
    seed_on_startup: bool = True
    seed_days: int = 30  # Fast startup seeding (30d * 24h * 5 = ~3,600 rows; ML trained on 90d!)

    # Paths
    ml_artifact_dir: str = str(Path(__file__).resolve().parents[2] / "ml" / "artifacts")
    frontend_dist_dir: str = str(Path(__file__).resolve().parents[2] / "frontend" / "dist")

    @property
    def normalized_database_url(self) -> str:
        url = (self.database_url or "").strip()
        if not url:
            return "sqlite:///./data/campusmind.db"
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://") and "+psycopg" not in url and "+asyncpg" not in url:
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def effective_llm_api_key(self) -> str:
        return (self.llm_api_key or self.openai_api_key or "").strip()

    @property
    def llm_enabled(self) -> bool:
        return bool(self.effective_llm_api_key) and not self.llm_disabled

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins.strip()
        if raw == "*" or not raw:
            return ["*"]
        return [o.strip() for o in raw.split(",") if o.strip()]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
