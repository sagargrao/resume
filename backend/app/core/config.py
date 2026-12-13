from functools import lru_cache
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

# Resolve project root (.env can live in ai-resume-analyzer/.env or backend/.env)
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "ResumeAI - AI Resume Analyzer Agent"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    # AI Provider Configuration
    AI_PROVIDER: str = "ollama"  # ollama | openai | openai_compatible | gemini
    AI_API_KEY: str = ""
    AI_MODEL: str = "llama3.2"
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    AI_BASE_URL: str = ""
    AI_TIMEOUT_SECONDS: int = 30
    ENABLE_LLM_ENHANCEMENT: bool = False

    # MySQL Database Configuration
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 3306
    DATABASE_USER: str = "root"
    DATABASE_PASSWORD: str = ""
    DATABASE_NAME: str = "resume_analyzer"
    DATABASE_SSL: bool = False
    DATABASE_SSL_CA: str = ""
    DATABASE_URL: str = ""
    # Optional override URL (e.g. for automated unit tests)
    DATABASE_URL_OVERRIDE: str = ""

    # Security & Uploads
    SECRET_KEY: str = "dev-secret-key-change-in-production-min-32-chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    MAX_UPLOAD_SIZE_MB: int = 10
    ENABLE_OCR: bool = True
    UPLOAD_DIR: str = "uploads"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def database_url(self) -> str:
        if self.DATABASE_URL_OVERRIDE:
            return self.DATABASE_URL_OVERRIDE
        if self.DATABASE_URL:
            url = self.DATABASE_URL.strip()
            if url.startswith("mysql://"):
                url = url.replace("mysql://", "mysql+pymysql://", 1)
            return url
        from urllib.parse import quote_plus
        user = quote_plus(self.DATABASE_USER)
        password = quote_plus(self.DATABASE_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.DATABASE_HOST}:{self.DATABASE_PORT}/{self.DATABASE_NAME}"
            f"?charset=utf8mb4"
        )

    @property
    def ssl_ca_path(self) -> Optional[Path]:
        if not self.DATABASE_SSL_CA:
            return None
        p = Path(self.DATABASE_SSL_CA.strip())
        if not p.is_absolute():
            p = BACKEND_DIR / p
        return p if p.exists() else None

    @property
    def upload_path(self) -> Path:
        p = Path(self.UPLOAD_DIR)
        if not p.is_absolute():
            p = BACKEND_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
