"""
Application configuration loaded from environment variables / .env file.
Uses pydantic-settings for validation and type coercion.
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central configuration object for the Vibra360 backend."""

    # ── Database ──────────────────────────────────────────────────────────
    DATABASE_URL: str = "postgresql+asyncpg://vibra360:vibra360@localhost:5432/vibra360"
    SYNC_DATABASE_URL: str = "postgresql+psycopg2://vibra360:vibra360@localhost:5432/vibra360"
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── JWT / Auth ────────────────────────────────────────────────────────
    JWT_SECRET: str = "change-me-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── MinIO / S3-compatible object storage ──────────────────────────────
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_EXTERNAL_ENDPOINT: str = ""  # browser-reachable host, e.g. "localhost:9000"
    MINIO_EXTERNAL_USE_HTTPS: bool = False  # set True in production when behind HTTPS nginx
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "vibra360"

    # ── Google Gemini AI ──────────────────────────────────────────────────
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"

    # ── Email / SMTP ──────────────────────────────────────────────────────
    SMTP_HOST: str = "localhost"
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "noreply@vibra360.ai"

    # ── Security (Phase 7) ──────────────────────────────────────────────
    ENVIRONMENT: str = "development"  # "development" | "production"
    ALLOWED_ORIGINS: str = "http://localhost:3000"  # comma-separated
    RATE_LIMIT_ENABLED: bool = False  # enable in production
    ACCOUNT_LOCKOUT_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 15

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
