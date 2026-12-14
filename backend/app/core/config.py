"""Application settings via pydantic-settings with safe local defaults."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Lunance Financial AI v2"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # MongoDB
    MONGODB_URL: str = "mongodb://localhost:27017"
    DATABASE_NAME: str = "lunance_db"

    # Security / JWT
    JWT_SECRET_KEY: str = "lunance-v2-local-dev-secret-key-change-in-prod-32bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days

    # IndoBERT v2 Local Model
    INDOBERT_MODEL_DIR: str = str(BACKEND_ROOT / "models" / "indobert-financial-v2")
    INDOBERT_BASE_MODEL: str = "indobenchmark/indobert-base-p1"
    HF_HOME: str = "D:/tmp/hf-cache"

    # Timezone & CORS
    TIMEZONE: str = "Asia/Jakarta"
    CORS_ORIGINS: List[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
