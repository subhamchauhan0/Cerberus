from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_TARGET_RECORD_KEY = "development-only-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    groq_api_key: str | None = None
    groq_model: str = "openai/gpt-oss-20b"
    target_record_key: str = DEFAULT_TARGET_RECORD_KEY



def get_settings() -> Settings:
    return Settings()