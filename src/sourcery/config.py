from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SOURCERY_", extra="ignore")

    database_url: str
    raw_dir: Path = Path("/data/raw")
    derived_dir: Path = Path("/data/derived")
    findings_dir: Path = Path("/data/findings")
    base_url: str = "http://localhost:8777"
    max_download_bytes: int = 100 * 1024 * 1024
    job_lease_seconds: int = 300
    worker_poll_seconds: float = 2.0
    worker_id: str | None = None
    ocr_language: str = "eng"
    ocr_timeout_seconds: int = 120
    ocr_render_dpi: int = 300
    ocr_min_confidence: float = 75.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
