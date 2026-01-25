from typing import Dict, Optional
from src.novel_agent.config import settings
from src.novel_agent.llm.provider import LLMProvider, GeminiProvider, OpenAIProvider, MockProvider

class LLMService:
    def __init__(self):
        self.providers: Dict[str, LLMProvider] = {}
        self._initialize_providers()

    def _initialize_providers(self):
        # We initialize providers lazily or upfront based on settings.
        # Here we just prepare the factory method.
        pass

    def get_provider(self, task_type: str = "default") -> LLMProvider:
        """
        Returns the appropriate provider and model for the given task type.
        Task types: 'story_planning', 'character_development', 'prose_generation', etc.
        """

        # Determine model name based on task
        model_name = settings.MODEL_STORY_PLANNING # Default
        if task_type == "story_planning":
            model_name = settings.MODEL_STORY_PLANNING
        elif task_type == "character_development":
            model_name = settings.MODEL_CHARACTER_DEV
        elif task_type == "prose_generation":
            model_name = settings.MODEL_PROSE_GENERATION
        elif task_type == "dialogue":
            model_name = settings.MODEL_DIALOGUE
        elif task_type == "quality_assessment":
            model_name = settings.MODEL_QUALITY_ASSESSMENT
        elif task_type == "context_compression":
            model_name = settings.MODEL_CONTEXT_COMPRESSION

        # Determine provider type based on config or model name heuristics
        # For this implementation, we check the default provider setting
        provider_type = settings.DEFAULT_PROVIDER

        # Override if specific models demand specific providers (simple logic for now)
        if "gpt" in model_name:
            provider_type = "openai"
        elif "gemini" in model_name:
            provider_type = "google"

        cache_key = f"{provider_type}:{model_name}"

        if cache_key in self.providers:
            return self.providers[cache_key]

        # Instantiate
        provider = None
        if provider_type == "google":
            if not settings.GOOGLE_API_KEY:
                # Fallback to mock if no key
                provider = MockProvider()
            else:
                provider = GeminiProvider(api_key=settings.GOOGLE_API_KEY, model_name=model_name)
        elif provider_type == "openai":
            if not settings.OPENAI_API_KEY:
                provider = MockProvider()
            else:
                provider = OpenAIProvider(
                    api_key=settings.OPENAI_API_KEY,
                    base_url=settings.OPENAI_BASE_URL,
                    model_name=model_name
                )
        else:
            provider = MockProvider()

        self.providers[cache_key] = provider
        return provider

llm_service = LLMService()
