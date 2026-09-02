from enum import Enum
from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.database_urls import (
    normalize_database_url,
    validate_production_database_url,
)


class AIMode(str, Enum):
    MOCK = "mock"
    OPENAI = "openai"


class Settings(BaseSettings):
    """Application configuration loaded from environment variables."""

    app_name: str = "AI Help Desk Agent API"
    environment: Literal["development", "testing", "production"] = "development"
    debug: bool = False
    api_v1_prefix: str = "/api/v1"
    database_url: str
    database_pool_size: int = Field(default=5, ge=1, le=20)
    database_max_overflow: int = Field(default=5, ge=0, le=20)
    database_pool_recycle_seconds: int = Field(default=300, ge=30, le=3600)
    frontend_url: str = "http://localhost:5173"
    cors_origins: list[str] = ["http://localhost:5173"]
    trusted_hosts: list[str] = ["localhost", "127.0.0.1", "testserver"]
    jwt_secret_key: SecretStr = Field(min_length=32)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=5, le=1440)
    auth_cookie_name: str = "helpdesk_access_token"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    max_request_body_bytes: int = Field(default=1_048_576, ge=16_384, le=10_485_760)
    allow_public_registration: bool = True
    ai_mode: AIMode = AIMode.MOCK
    openai_api_key: SecretStr | None = None
    openai_model: str | None = None
    ai_request_timeout_seconds: float = Field(default=20, ge=1, le=60)
    ai_max_attempts_per_ticket: int = Field(default=3, ge=1, le=10)
    ai_request_cooldown_seconds: int = Field(default=30, ge=0, le=3600)
    ai_max_requests_per_user_per_day: int = Field(default=10, ge=1, le=100)

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_postgresql_url(cls, value: object) -> object:
        if not isinstance(value, str):
            return value
        return normalize_database_url(value)

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        self.frontend_url = self.frontend_url.rstrip("/")
        if "*" in self.cors_origins:
            raise ValueError(
                "CORS_ORIGINS cannot contain '*' when credentials are enabled"
            )
        if self.auth_cookie_samesite == "none" and not self.auth_cookie_secure:
            raise ValueError(
                "AUTH_COOKIE_SECURE must be true when AUTH_COOKIE_SAMESITE=none"
            )
        if self.environment == "production":
            self.database_url = validate_production_database_url(
                self.database_url, "DATABASE_URL"
            )
            secret = self.jwt_secret_key.get_secret_value()
            if len(secret) < 48 or any(
                marker in secret.lower()
                for marker in (
                    "replace",
                    "change-this",
                    "example",
                    "development",
                    "test-only",
                )
            ):
                raise ValueError(
                    "JWT_SECRET_KEY must be a non-placeholder value of at least 48 characters in production"
                )
            if not self.auth_cookie_secure:
                raise ValueError("AUTH_COOKIE_SECURE must be true in production")
            if self.debug:
                raise ValueError("DEBUG must be false in production")
            if "ai_mode" not in self.model_fields_set:
                raise ValueError("AI_MODE must be explicitly configured in production")
            if not self.frontend_url.startswith("https://"):
                raise ValueError("FRONTEND_URL must use HTTPS in production")
            if not self.cors_origins or any(
                not origin.startswith("https://") for origin in self.cors_origins
            ):
                raise ValueError(
                    "CORS_ORIGINS must contain only explicit HTTPS origins in production"
                )
            if not self.trusted_hosts or "*" in self.trusted_hosts:
                raise ValueError("TRUSTED_HOSTS must be explicit in production")
        if self.ai_mode == AIMode.OPENAI:
            key = self.openai_api_key
            if key is None or not key.get_secret_value().strip():
                raise ValueError("OPENAI_API_KEY is required when AI_MODE=openai")
            if self.openai_model is None or not self.openai_model.strip():
                raise ValueError("OPENAI_MODEL is required when AI_MODE=openai")
            self.openai_model = self.openai_model.strip()
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
