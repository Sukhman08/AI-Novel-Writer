from typing import Dict, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_MODELS: Dict[str, Dict[str, str]] = {
    "google": {
        "story_planning": "gemini-3.8-flash",
        "character_development": "gemini-3.8-flash",
        "prose_generation": "gemini-3.8-flash",
        "dialogue": "gemini-3.8-flash",
        "quality_assessment": "gemini-3.8-flash",
        "context_compression": "gemini-3.5-flash-lite",
        "default": "gemini-3.8-flash",
    },
    "openai": {
        "story_planning": "gpt-6.2-sol",
        "character_development": "gpt-6.2-sol",
        "prose_generation": "gpt-6.2-sol",
        "dialogue": "gpt-6.2-sol",
        "quality_assessment": "gpt-6.2-sol",
        "context_compression": "gpt-6-luna",
        "default": "gpt-6.2-sol",
    },
    "mock": {
        "story_planning": "mock-model",
        "character_development": "mock-model",
        "prose_generation": "mock-model",
        "dialogue": "mock-model",
        "quality_assessment": "mock-model",
        "context_compression": "mock-model",
        "default": "mock-model",
    },
}


class Settings(BaseSettings):
    """
    Application settings and configuration.
    Reads from environment variables and .env file.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "AI Novel Writer Agent"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False

    # Database
    # Defaults to local SQLite for sandbox compatibility
    DATABASE_URL: str = "sqlite:///./novel_agent.db"

    # LLM Provider Configuration
    # Options: "mock" (zero-key demo mode), "google", "openai"
    DEFAULT_PROVIDER: str = "mock"

    # API Keys
    GOOGLE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_BASE_URL: Optional[str] = None

    # Optional per-task model overrides (leave unset to use provider defaults)
    MODEL_STORY_PLANNING: Optional[str] = None
    MODEL_CHARACTER_DEV: Optional[str] = None
    MODEL_PROSE_GENERATION: Optional[str] = None
    MODEL_DIALOGUE: Optional[str] = None
    MODEL_QUALITY_ASSESSMENT: Optional[str] = None
    MODEL_CONTEXT_COMPRESSION: Optional[str] = None

    # Context Management
    MAX_CONTEXT_TOKENS: int = 1000000
    SAFE_CONTEXT_LIMIT: int = 600000

    # Redis/Cache (Abstracted)
    REDIS_URL: Optional[str] = None

    def get_model_for_task(self, task_type: str, provider_type: Optional[str] = None) -> str:
        """Resolve an explicit env override or the sensible default model for a provider."""
        overrides = {
            "story_planning": self.MODEL_STORY_PLANNING,
            "character_development": self.MODEL_CHARACTER_DEV,
            "prose_generation": self.MODEL_PROSE_GENERATION,
            "dialogue": self.MODEL_DIALOGUE,
            "quality_assessment": self.MODEL_QUALITY_ASSESSMENT,
            "context_compression": self.MODEL_CONTEXT_COMPRESSION,
        }
        override = overrides.get(task_type)
        if override:
            return override

        provider = (provider_type or self.DEFAULT_PROVIDER).strip().lower()
        provider_defaults = DEFAULT_MODELS.get(provider, DEFAULT_MODELS["mock"])
        return provider_defaults.get(task_type, provider_defaults["default"])


settings = Settings()
