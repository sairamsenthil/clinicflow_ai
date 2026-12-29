
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    APP_NAME: str = "ClinicFlow AI"
    APP_VERSION: str = "1.0.0"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

   # Database
    DATABASE_URL: str = ""
    TEST_DATABASE_URL: str = ""
    PROD_DATABASE_URL: str = ""

    # Alembic migration target: dev, test, or prod
    ALEMBIC_DB_TARGET: str = ""

    # Authentication / JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    # JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 180
    JWT_ISSUER: str = "clinicflow-ai"

    # Local AI inference
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_CHAT_MODEL: str = "qwen3:8b"
    OLLAMA_EMBEDDING_MODEL: str = "mxbai-embed-large"

    # Vector database
    CHROMA_PERSIST_DIRECTORY: str = str(
        BASE_DIR / "storage" / "chroma"
    )

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
