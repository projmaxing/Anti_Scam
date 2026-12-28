from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "TrustLens"
    app_env: str = "development"
    database_url: str = "postgresql+psycopg://trustlens:trustlens@localhost:5432/trustlens"
    jwt_secret: str = "trustlens-local-development-secret-change-before-production"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720
    admin_email: str = "admin@trustlens.local"
    admin_password: str = "TrustLens#2026"
    admin_name: str = "Maya Chen"
    seed_sample_data: bool = True
    storage_dir: Path = BACKEND_DIR / "storage"
    frontend_dist: Path = PROJECT_DIR / "frontend" / "dist"
    sample_data_dir: Path = PROJECT_DIR / "sample_data"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_upload_mb: int = 20
    max_image_mb: int = 15
    max_reviews_per_dataset: int = 5000
    max_listings_per_dataset: int = 2000
    max_images_per_upload: int = 2000

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
