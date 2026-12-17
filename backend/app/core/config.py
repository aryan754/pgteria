"""
PGteria Application Configuration
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or root .env file."""

    ENVIRONMENT: str = "development"
    APP_NAME: str = "PGteria — Multi-Tenant PG Management SaaS API"
    APP_VERSION: str = "1.0.0"

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str = "pgteria"
    POSTGRES_PASSWORD: str = "pgteria_dev_secret"
    POSTGRES_DB: str = "pgteria_db"
    DATABASE_URL: str = "postgresql+psycopg://pgteria:pgteria_dev_secret@localhost:5432/pgteria_db"

    SQLITE_DB_PATH: str = str(BASE_DIR / "data" / "pgteria.db")
    REDIS_URL: str = "redis://localhost:6379/0"

    JWT_SECRET_KEY: str = "pgteria-local-dev-secret-key-change-in-production-64bytes"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    DEFAULT_CURRENCY: str = "INR"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env") if (ROOT_DIR / ".env").exists() else str(ROOT_DIR / ".env.example"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
