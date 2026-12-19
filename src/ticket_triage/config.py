from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", validation_alias="APP_ENV")
    log_level: str = Field(default="INFO", validation_alias="LOG_LEVEL")

    database_url: str = Field(
        default="postgresql+asyncpg://ticket_triage:ticket_triage_dev@localhost:5432/ticket_triage",
        validation_alias="DATABASE_URL",
    )
    gemini_api_key: str = Field(
        default="",
        validation_alias="GEMINI_API_KEY",
    )
    gemini_api_base: str = Field(
        default="https://generativelanguage.googleapis.com/v1beta",
        validation_alias="GEMINI_API_BASE",
    )
    embedding_model: str = Field(
        default="gemini-embedding-001",
        validation_alias="EMBEDDING_MODEL",
    )
    embedding_dimensions: int = Field(default=1536, validation_alias="EMBEDDING_DIMENSIONS")
    policy_chunk_size: int = Field(default=400, validation_alias="POLICY_CHUNK_SIZE")
    policy_chunk_min_chars: int = Field(default=80, validation_alias="POLICY_CHUNK_MIN_CHARS")
    policy_neural_model: str = Field(
        default="mirth/chonky_distilbert_base_uncased_1",
        validation_alias="POLICY_NEURAL_MODEL",
    )
    policy_chunk_overlap_chars: int = Field(
        default=128,
        validation_alias="POLICY_CHUNK_OVERLAP_CHARS",
    )
    llm_model: str = Field(default="gemini-2.5-flash", validation_alias="LLM_MODEL")
    llm_timeout_seconds: float = Field(default=60.0, validation_alias="LLM_TIMEOUT_SECONDS")
    llm_max_retries: int = Field(default=3, validation_alias="LLM_MAX_RETRIES")

    policy_top_k: int = Field(default=5, validation_alias="POLICY_TOP_K")
    similarity_threshold: float = Field(default=0.75, validation_alias="SIMILARITY_THRESHOLD")


@lru_cache
def get_settings() -> Settings:
    return Settings()
