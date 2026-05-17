from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql://lovlykt:lovlykt@127.0.0.1:5432/lovlykt"
    lovlykt_archive_path: Path = Path("data/raw/gjeldende-lover.tar.bz2")
    openai_api_key: str | None = None
    openai_embedding_model: str = "text-embedding-3-small"
    openai_answer_model: str = "gpt-5.5"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
