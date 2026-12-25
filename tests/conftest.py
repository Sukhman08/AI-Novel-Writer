import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from novel_agent.config import settings
from novel_agent.database.models import Base
from novel_agent.llm.service import llm_service


@pytest.fixture()
def db_session_factory():
    """Create an isolated in-memory SQLite database for each test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def db(db_session_factory):
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(autouse=True)
def mock_llm_env(monkeypatch):
    """Default every test to zero-key mock mode with a clean provider cache."""
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "mock")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)
    monkeypatch.setattr(settings, "MODEL_STORY_PLANNING", None)
    monkeypatch.setattr(settings, "MODEL_CHARACTER_DEV", None)
    monkeypatch.setattr(settings, "MODEL_PROSE_GENERATION", None)
    monkeypatch.setattr(settings, "MODEL_DIALOGUE", None)
    monkeypatch.setattr(settings, "MODEL_QUALITY_ASSESSMENT", None)
    monkeypatch.setattr(settings, "MODEL_CONTEXT_COMPRESSION", None)
    llm_service.reset()
    yield
    llm_service.reset()
