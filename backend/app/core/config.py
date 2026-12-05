from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent

class Settings(BaseSettings):
    DATABASE_URL: str = ""
    GOOGLE_MAPS_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL_NAME: str = "gemini-3.8-flash"
    JWT_SECRET: str = ""
    JWT_ALGORITMO: str = "HS256"
    JWT_MINUTOS: int = 60
    CORS_ORIGINS: str = "*"
    ENVIRONMENT: str = "development"
    PORT: int = 8000

    @property
    def sqlalchemy_database_url(self) -> str:
        """Ajusta o prefixo de postgres:// para postgresql:// exigido pelo SQLAlchemy."""
        url = self.DATABASE_URL
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
