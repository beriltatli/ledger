"""Application settings, read from the environment (prefix ``LEDGER_``)."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "development-only-secret-do-not-use-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="LEDGER_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "production"] = "development"
    database_url: str = "sqlite:///./ledger.db"
    jwt_secret: str = ""
    access_token_minutes: int = 720
    cors_origins: list[str] = ["http://localhost:5173"]
    max_import_bytes: int = 2 * 1024 * 1024
    max_import_rows: int = 5000

    @model_validator(mode="after")
    def _require_secret_in_production(self) -> Self:
        if self.environment == "production" and len(self.jwt_secret) < 32:
            raise ValueError("LEDGER_JWT_SECRET must be at least 32 characters in production")
        if not self.jwt_secret:
            self.jwt_secret = DEV_JWT_SECRET
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
