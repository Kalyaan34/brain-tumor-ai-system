"""Application settings, read once from environment variables (or a local .env file)."""
from __future__ import annotations

import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR / ".env")


def _list(value: str) -> list[str]:
    return [v.strip().rstrip("/") for v in value.split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    app_name: str = "MediAI Brain Tumor Detection API"
    model_path: Path = Path(os.getenv("MODEL_PATH", BACKEND_DIR / "models" / "brain_tumor_resnet50.onnx"))
    mongodb_url: str | None = os.getenv("MONGODB_URL") or None
    database_name: str = os.getenv("DATABASE_NAME", "brain_tumor_ai")
    jwt_secret: str = os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "720"))
    cors_origins: list[str] = field(
        default_factory=lambda: _list(os.getenv("CORS_ORIGINS", "http://localhost:5173,http://localhost:3000"))
    )
    cors_origin_regex: str | None = os.getenv("CORS_ORIGIN_REGEX") or None
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    ollama_url: str | None = os.getenv("OLLAMA_URL") or None
    ollama_model: str = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
    jwt_secret_from_env: bool = bool(os.getenv("JWT_SECRET"))


settings = Settings()
