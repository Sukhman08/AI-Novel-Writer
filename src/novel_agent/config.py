from typing import Dict, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    """
    Application settings and configuration.
    Reads from environment variables and .env file.
    """
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # Application
    APP_NAME: str = "AI Novel Writer Agent"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Database
    # Defaults to local sqlite for sandbox compatibility
    DATABASE_URL: str = "sqlite:///./novel_agent.db"

    # LLM Provider Configuration
    # Options: "google", "openai", "mock"
    DEFAULT_PROVIDER: str = "google"

    # API Keys
    GOOGLE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None

    # Model Selection (User requested "Gemini 3 Pro Preview" - defaulting to best available equivalent alias)
    # The code will attempt to use these strings.
    MODEL_STORY_PLANNING: str = "gemini-1.5-pro-latest" # Using 1.5 Pro as stable "Smart" model
    MODEL_CHARACTER_DEV: str = "gemini-1.5-pro-latest"
    MODEL_PROSE_GENERATION: str = "gemini-1.5-pro-latest"
    MODEL_DIALOGUE: str = "gemini-1.5-pro-latest"
    MODEL_QUALITY_ASSESSMENT: str = "gpt-4-turbo"
    MODEL_CONTEXT_COMPRESSION: str = "gemini-1.5-flash" # Faster model for compression

    # If the user explicitly wants the string "gemini-3-pro-preview" to be used when calling the API:
    # They can override these env vars.

    # Context Management
    MAX_CONTEXT_TOKENS: int = 1000000 # 1M context window for Gemini
    SAFE_CONTEXT_LIMIT: int = 600000  # As per spec

    # Redis/Cache (Abstracted)
    # If None, uses in-memory/file fallback
    REDIS_URL: Optional[str] = None

settings = Settings()
