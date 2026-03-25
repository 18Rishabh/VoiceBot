"""
Application configuration management.

Loads environment variables and provides
centralized configuration access.
"""

from pydantic_settings import BaseSettings
from dotenv import load_dotenv
load_dotenv("./.env")


class Settings(BaseSettings):

    # OpenAI
    OPENAI_API_KEY: str

    # # Google APIs
    # GOOGLE_STT_API_KEY: str
    # GOOGLE_TTS_API_KEY: str

    # Sarvam APIs
    SARVAM_API_KEY: str

    # Server settings
    APP_ENV: str = "development"
    LOG_LEVEL: str = "INFO"
    DEFAULT_LANGUAGE: str = "hi-IN"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    # import os
    # print("OPENAI:", os.getenv("OPENAI_API_KEY"))
    # print("SARVAM:", os.getenv("SARVAM_API_KEY"))

settings = Settings()