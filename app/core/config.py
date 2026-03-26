"""
Application configuration management.

Loads environment variables and provides
centralized configuration access.
"""

from pydantic_settings import BaseSettings
from dotenv import load_dotenv
from typing import Optional
load_dotenv("./.env")


class Settings(BaseSettings):

    # OpenAI
    OPENAI_API_KEY: str

    # Gemini (Fallback)
    GOOGLE_API_KEY: str

    # # Google APIs
    # GOOGLE_STT_API_KEY: str
    # GOOGLE_TTS_API_KEY: str

    # Sarvam APIs
    SARVAM_API_KEY: str
    SARVAM_STT_MODEL: str = "saaras:v3"
    SARVAM_TTS_MODEL: str = "bulbul:v3"
    SARVAM_TTS_PACE: float = 1.2
    SARVAM_TTS_TEMP: float = 0.5

    # XTTS Settings
    TTS_PROVIDER: str = "sarvam"
    XTTS_API_URL: str = "http://localhost:8020"

    # Server settings
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    STT_LANGUAGE: str = "en-IN"
    TTS_LANGUAGE: str = "en-IN"
    DEFAULT_LANGUAGE: str = "en-IN"

    # Scraping Strategy
    SCRAPER_PROVIDER: str = "hosted"  # "hosted" (Jina) or "local" (Playwright)
    JINA_API_KEY: Optional[str] = None

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    # import os
    # print("OPENAI:", os.getenv("OPENAI_API_KEY"))
    # print("SARVAM:", os.getenv("SARVAM_API_KEY"))

settings = Settings()