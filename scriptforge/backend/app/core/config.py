import secrets

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "ScriptForge"
    APP_ENV: str = "development"
    API_V1_STR: str = "/api/v1"
    DATABASE_URL: str = "sqlite:///./scriptforge.db"
    SECRET_KEY: str = Field(default_factory=lambda: secrets.token_urlsafe(48))
    AI_PROVIDER: str = "openai-compatible"
    AI_API_KEY: str | None = None
    AI_BASE_URL: str | None = None
    AI_MODEL: str = "gpt-4o-mini"
    AI_TIMEOUT_SECONDS: int = Field(default=45, ge=1, le=180)
    FRONTEND_URL: str = "http://localhost:3000"
    COOKIE_SECURE: bool = False
    SMTP_HOST: str | None = None
    SMTP_PORT: int = 587
    SMTP_USERNAME: str | None = None
    SMTP_PASSWORD: str | None = None
    SMTP_FROM_EMAIL: str | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )


settings = Settings()
