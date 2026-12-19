from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_name: str = "ArogyaMitra API"
    app_env: str = "development"
    app_version: str = "0.1.0"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_timeout_seconds: int = 30
    max_message_length: int = 4000
    max_history_messages: int = 20

    # RAG Configuration (Stage 4F)
    rag_match_count: int = 5
    rag_match_threshold: float = 0.55
    rag_max_context_chars: int = 12000

    # Document Upload & OCR Configuration (Stage 4G)
    max_upload_size_mb: int = 10
    private_upload_bucket: str = "medical-reports"
    tesseract_cmd: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def clean_gemini_api_key(self) -> str:
        return self.gemini_api_key.strip()

    @property
    def is_supabase_configured(self) -> bool:
        return bool(
            self.supabase_url.strip()
            and (self.supabase_anon_key.strip() or self.supabase_service_role_key.strip())
        )

    @property
    def is_gemini_configured(self) -> bool:
        return bool(self.clean_gemini_api_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
