from typing import Dict

from novel_agent.config import settings
from novel_agent.llm.provider import LLMProvider, GeminiProvider, OpenAIProvider, MockProvider

SUPPORTED_PROVIDERS = {"mock", "google", "openai"}


class MissingAPIKeyError(ValueError):
    """Raised when a non-mock LLM provider is configured without its API key."""


class LLMService:
    def __init__(self):
        self.providers: Dict[str, LLMProvider] = {}

    def reset(self) -> None:
        """Clear cached provider instances (useful when settings change or in tests)."""
        self.providers.clear()

    def get_provider(self, task_type: str = "default") -> LLMProvider:
        """
        Return the configured provider and model for the given task type.
        Respects settings.DEFAULT_PROVIDER and raises MissingAPIKeyError rather than
        silently falling back to MockProvider when a real provider key is missing.
        """
        provider_type = settings.DEFAULT_PROVIDER.strip().lower()
        if provider_type not in SUPPORTED_PROVIDERS:
            supported = ", ".join(sorted(SUPPORTED_PROVIDERS))
            raise ValueError(
                f"Unsupported DEFAULT_PROVIDER '{settings.DEFAULT_PROVIDER}'. "
                f"Choose one of: {supported}."
            )

        model_name = settings.get_model_for_task(task_type, provider_type)
        cache_key = f"{provider_type}:{model_name}"

        if cache_key in self.providers:
            return self.providers[cache_key]

        if provider_type == "google":
            if not settings.GOOGLE_API_KEY:
                raise MissingAPIKeyError(
                    "GOOGLE_API_KEY is required when DEFAULT_PROVIDER=google. "
                    "Set GOOGLE_API_KEY in your environment or .env file, "
                    "or set DEFAULT_PROVIDER=mock for zero-key demo mode."
                )
            provider: LLMProvider = GeminiProvider(
                api_key=settings.GOOGLE_API_KEY,
                model_name=model_name,
            )
        elif provider_type == "openai":
            if not settings.OPENAI_API_KEY:
                raise MissingAPIKeyError(
                    "OPENAI_API_KEY is required when DEFAULT_PROVIDER=openai. "
                    "Set OPENAI_API_KEY in your environment or .env file, "
                    "or set DEFAULT_PROVIDER=mock for zero-key demo mode."
                )
            provider = OpenAIProvider(
                api_key=settings.OPENAI_API_KEY,
                base_url=settings.OPENAI_BASE_URL,
                model_name=model_name,
            )
        else:
            provider = MockProvider()

        self.providers[cache_key] = provider
        return provider


llm_service = LLMService()
