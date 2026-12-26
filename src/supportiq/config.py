"""Validated runtime configuration for the SupportIQ SaaS application."""
from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url


class Settings(BaseSettings):
    """Environment-backed application settings.

    Secrets are supplied by the deployment environment or secret manager. This
    module intentionally contains no default signing/encryption key.
    """

    model_config = SettingsConfigDict(
        env_prefix="SUPPORTIQ_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "test", "staging", "production"] = "development"
    database_url: str | None = None
    migration_database_url: str | None = None
    cookie_secure: bool = True
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    rate_limit_pepper: str | None = None
    session_idle_timeout_seconds: int = 30 * 60
    session_absolute_timeout_seconds: int = 12 * 60 * 60
    password_min_length: int = 12
    password_max_length: int = 128

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.session_idle_timeout_seconds <= 0:
            raise ValueError("session idle timeout must be positive")
        if self.session_absolute_timeout_seconds <= self.session_idle_timeout_seconds:
            raise ValueError("absolute session lifetime must exceed idle timeout")
        if not 12 <= self.password_min_length <= self.password_max_length <= 128:
            raise ValueError("password length limits must satisfy 12 <= min <= max <= 128")

        if self.environment == "production":
            if not self.rate_limit_pepper or len(self.rate_limit_pepper) < 32:
                raise ValueError("SUPPORTIQ_RATE_LIMIT_PEPPER must contain at least 32 characters in production")
            if not self.cookie_secure:
                raise ValueError("Secure session cookies are mandatory in production")
            if not self.database_url:
                raise ValueError("SUPPORTIQ_DATABASE_URL is required in production")
            driver = make_url(self.database_url).drivername
            if not driver.startswith("postgresql"):
                raise ValueError("SupportIQ production database must be PostgreSQL")
            if not self.cors_origin_list or "*" in self.cors_origin_list:
                raise ValueError("Production CORS must use explicit trusted origins")
            for origin in self.cors_origin_list:
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.username
                    or parsed.password
                    or parsed.path not in ("", "/")
                    or parsed.query
                    or parsed.fragment
                    or parsed.hostname in ("localhost", "127.0.0.1", "::1")
                ):
                    raise ValueError("Production CORS origins must be explicit HTTPS origins")

        return self
