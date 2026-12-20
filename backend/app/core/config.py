import uuid
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Library of Statistics API"
    app_version: str = "0.1.0"

    database_url: str = "sqlite:///./dev.db"
    storage_backend: Literal["local", "supabase"] = "local"
    storage_dir: str = "./storage"  # used when storage_backend=local
    supabase_url: str = ""  # https://<project-id>.supabase.co
    supabase_secret_key: str = ""  # server-only! never put this in the frontend or in git
    supabase_bucket: str = "datasets"  # must be a PRIVATE bucket

    supabase_jwt_secret: str = ""
    auth_audience: str = "authenticated"

    # Daily question
    respondent_secret: str = ""  # long random string; keys answers to people without storing who they are
    admin_user_ids: list[uuid.UUID] = []  # Supabase user ids allowed to manage daily questions
    min_responses_for_release: int = 30  # a closed question needs this many answers to become a dataset

    max_upload_bytes: int = 25 * 1024 * 1024
    max_rows: int = 1_000_000
    max_columns: int = 500
    max_correlation_columns: int = 50
    default_preview_rows: int = 50
    max_preview_rows: int = 500

    cors_origins: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
