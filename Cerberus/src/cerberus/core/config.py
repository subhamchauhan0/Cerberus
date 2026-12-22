from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openrouter_api_key: str | None = None
    evaluation_model: str = "nvidia/nemotron-3.5-lightning:free"
    hf_token: str | None = None
    target_base_url: str = "http://127.0.0.1:8001"
    target_thread_id: str = "cerberus-first-slice"
    scan_db_path: str = "scan_results.sqlite3"
    dataset_cache_db: str = "cache.db"

settings = Settings()

