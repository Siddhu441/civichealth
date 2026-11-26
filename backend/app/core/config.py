"""Application configuration, loaded from environment variables / backend/.env."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Annotated
from urllib.parse import quote_plus

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore", case_sensitive=False
    )

    # --- Application ---
    app_name: str = "CivicHealth"
    environment: str = Field(default="development", description="development | test | production")
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # --- Database ---
    database_url: str | None = None
    db_host: str = "localhost"
    db_port: int = 3306
    db_user: str = "root"
    db_password: str = ""
    db_name: str = "civichealth"
    db_echo: bool = False

    # --- Security ---
    secret_key: str = "change-me"
    access_token_expire_minutes: int = 60
    jwt_algorithm: str = "HS256"
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:5173"]
    public_read_access: bool = Field(
        default=True, description="Allow unauthenticated read access to published (government) data views."
    )

    # --- Bootstrap admin (created by init_db only if no admin exists) ---
    initial_admin_email: str | None = None
    initial_admin_password: str | None = None
    initial_admin_name: str = "Administrator"

    # --- data.gov.in API ---
    data_gov_in_api_key: str | None = None
    data_gov_in_base_url: str = "https://api.data.gov.in"
    data_gov_in_timeout_seconds: float = 30.0
    data_gov_in_page_size: int = 100
    data_gov_in_max_pages: int = 500
    data_gov_in_max_retries: int = 3
    data_gov_in_backoff_base_seconds: float = 1.0
    data_gov_in_backoff_max_seconds: float = 30.0
    data_gov_in_request_delay_seconds: float = 0.5

    # --- Scheduler ---
    scheduler_enabled: bool = True
    data_refresh_interval: int = Field(default=1440, description="Default dataset refresh interval in minutes")
    scheduler_tick_seconds: int = 300
    sync_lock_ttl_minutes: int = 60
    sync_failure_backoff_max_minutes: int = 720

    # --- Analytics / alert thresholds (documented in docs/architecture.md) ---
    alert_low_utilization_pct: float = 50.0
    alert_critical_low_utilization_pct: float = 25.0
    alert_over_utilization_pct: float = 100.0
    alert_yoy_change_pct: float = 50.0
    alert_skip_partial_periods: bool = True

    # --- Uploads ---
    max_upload_mb: int = 20

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str) and not v.strip().startswith("["):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @model_validator(mode="after")
    def _check_production(self):
        if self.environment == "production" and self.secret_key in ("change-me", "", None):
            raise ValueError("SECRET_KEY must be set to a strong random value in production")
        return self

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{quote_plus(self.db_user)}:{quote_plus(self.db_password)}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    @property
    def api_key_configured(self) -> bool:
        return bool(self.data_gov_in_api_key and self.data_gov_in_api_key.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()
