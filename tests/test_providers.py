import pytest

from novel_agent.config import settings
from novel_agent.llm.provider import MockProvider
from novel_agent.llm.service import MissingAPIKeyError, llm_service


def test_mock_provider_handles_all_tasks_including_quality_assessment():
    for task in (
        "story_planning",
        "character_development",
        "prose_generation",
        "dialogue",
        "quality_assessment",
        "context_compression",
    ):
        provider = llm_service.get_provider(task)
        assert isinstance(provider, MockProvider)


def test_provider_defaults_do_not_hardcode_openai_for_google_or_mock(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "google")
    assert "gemini" in settings.get_model_for_task("quality_assessment").lower()
    assert "gemini" in settings.get_model_for_task("context_compression").lower()

    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "mock")
    assert settings.get_model_for_task("quality_assessment") == "mock-model"

    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "openai")
    assert "gpt" in settings.get_model_for_task("quality_assessment").lower()

    monkeypatch.setattr(settings, "MODEL_QUALITY_ASSESSMENT", "custom-eval-model")
    assert settings.get_model_for_task("quality_assessment") == "custom-eval-model"


def test_missing_google_api_key_raises_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    llm_service.reset()

    with pytest.raises(MissingAPIKeyError) as exc_info:
        llm_service.get_provider("story_planning")

    message = str(exc_info.value)
    assert "GOOGLE_API_KEY" in message
    assert "DEFAULT_PROVIDER=mock" in message


def test_missing_openai_api_key_raises_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "openai")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)
    llm_service.reset()

    with pytest.raises(MissingAPIKeyError) as exc_info:
        llm_service.get_provider("prose_generation")

    message = str(exc_info.value)
    assert "OPENAI_API_KEY" in message
    assert "DEFAULT_PROVIDER=mock" in message


def test_unsupported_provider_raises_value_error(monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "unknown_vendor")
    llm_service.reset()

    with pytest.raises(ValueError, match="Unsupported DEFAULT_PROVIDER"):
        llm_service.get_provider("default")
