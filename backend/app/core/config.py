"""Application settings. Every credential and endpoint comes from environment variables."""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SmartRoad AI"
    environment: str = "development"  # development | test | production
    log_level: str = "INFO"
    api_prefix: str = "/api/v1"
    public_base_url: str = "http://localhost:8000"
    trust_proxy_headers: bool = False

    database_url: str = "postgresql+psycopg://smartroad:smartroad@localhost:5432/smartroad"
    db_echo: bool = False

    jwt_secret: str = "change-me-jwt-secret"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    refresh_token_days: int = 7

    # comma separated list
    cors_origins: str = "http://localhost:5173,http://localhost:4173"

    ai_service_url: str = "http://localhost:8001"
    ai_service_timeout_s: float = 120.0
    ai_service_api_key: str | None = None

    storage_backend: str = "local"  # local | supabase
    local_media_dir: str = "./media"
    supabase_url: str | None = None
    supabase_service_key: str | None = None
    supabase_bucket: str = "smartroad-media"
    media_url_secret: str = "change-me-media-secret"
    media_url_ttl_s: int = 3600

    max_image_mb: int = 10
    max_video_mb: int = 150
    max_image_pixels: int = 40_000_000
    max_files_per_report: int = 5

    allow_anonymous_reports: bool = True
    rate_limit_enabled: bool = True
    login_per_minute: int = 10
    register_per_hour: int = 20
    reports_per_hour: int = 30
    anon_reports_per_hour: int = 5
    live_frames_per_minute: int = 120

    ip_hash_salt: str = "change-me-ip-salt"

    # Optional OpenAI-compatible endpoint (e.g. a local Ollama server) for summary wording.
    # The deterministic rule-based summary is always produced; the LLM only adds a narrative.
    llm_base_url: str | None = None
    llm_model: str | None = None
    llm_api_key: str | None = None
    llm_timeout_s: float = 20.0

    seed_super_admin_email: str = "superadmin@smartroad.local"
    seed_super_admin_password: str | None = None

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        if self.environment == "production":
            weak = [
                name
                for name in ("jwt_secret", "media_url_secret", "ip_hash_salt")
                if getattr(self, name).startswith("change-me") or len(getattr(self, name)) < 32
            ]
            if weak:
                raise ValueError(f"Set strong values (>=32 chars) for: {', '.join(weak)}")
        if self.storage_backend == "supabase" and not (self.supabase_url and self.supabase_service_key):
            raise ValueError("STORAGE_BACKEND=supabase requires SUPABASE_URL and SUPABASE_SERVICE_KEY")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
