"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    database_path: Path
    data_dir: Path
    gemini_api_key: str | None
    gemini_model: str
    embedding_model: str
    external_ai_enabled: bool
    daily_ai_request_budget: int
    max_upload_mb: int
    log_level: str

    @classmethod
    def from_env(cls) -> "Settings":
        data_dir = Path(os.getenv("RECRUITAI_DATA_DIR", "data"))
        database_path = Path(
            os.getenv("RECRUITAI_DATABASE_PATH", str(data_dir / "databases" / "recruitai.sqlite3"))
        )
        max_upload_mb = int(os.getenv("RECRUITAI_MAX_UPLOAD_MB", "10"))
        if max_upload_mb < 1 or max_upload_mb > 100:
            raise ValueError("RECRUITAI_MAX_UPLOAD_MB must be between 1 and 100")
        return cls(
            database_path=database_path,
            data_dir=data_dir,
            gemini_api_key=os.getenv("GEMINI_API_KEY") or None,
            gemini_model=os.getenv("RECRUITAI_GEMINI_MODEL", "gemini-3-flash-preview"),
            embedding_model=os.getenv("RECRUITAI_EMBEDDING_MODEL", "gemini-embedding-001"),
            external_ai_enabled=os.getenv("RECRUITAI_EXTERNAL_AI_ENABLED", "false").lower() == "true",
            daily_ai_request_budget=max(0, int(os.getenv("RECRUITAI_DAILY_AI_REQUEST_BUDGET", "100"))),
            max_upload_mb=max_upload_mb,
            log_level=os.getenv("RECRUITAI_LOG_LEVEL", "INFO").upper(),
        )
