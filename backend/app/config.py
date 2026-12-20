"""Centralized configuration for the ORBIT backend."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parent.parent
DATASETS_DIR = BACKEND_ROOT / "datasets"
TRAINED_MODELS_DIR = BACKEND_ROOT / "trained_models"
REPORTS_OUTPUT_DIR = BACKEND_ROOT / "reports_output"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_prefix="ORBIT_",
        env_file=str(BACKEND_ROOT / ".env"),
        extra="ignore",
    )

    app_name: str = "ORBIT — Distributed Intelligence & Energy Optimization Platform"
    app_version: str = "1.0.0"
    env: str = "development"
    debug: bool = False
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'orbit.db').as_posix()}"
    default_seed: int = 42
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173"
    enable_dask: bool = False
    max_workloads_per_batch: int = 500
    max_cluster_nodes: int = 64

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()

# Ensure runtime directories exist
DATASETS_DIR.mkdir(parents=True, exist_ok=True)
TRAINED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
