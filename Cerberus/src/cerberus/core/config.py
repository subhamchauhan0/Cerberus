import os
from dotenv import load_dotenv
from pydantic_settings import BaseSettings, SettingsConfigDict


load_dotenv()

class Settings(BaseSettings):
    openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
    evaluation_model = os.getenv("EVALUATION_MODEL")
    hf_token = os.getenv("HF_TOKEN")
settings = Settings()

