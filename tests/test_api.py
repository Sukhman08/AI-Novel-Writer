from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from novel_agent.api.main import app
from novel_agent.config import settings
from novel_agent.database.connection import get_db
from novel_agent.llm.service import llm_service


@pytest.fixture()
def client(db_session_factory, monkeypatch):
    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    # Prevent FastAPI lifespan from touching a real SQLite file on disk
    monkeypatch.setattr("novel_agent.api.main.init_db", lambda: None)
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_api_full_workflow_and_optional_scene_instruction(client):
    health = client.get("/")
    assert health.status_code == 200

    # Create novel
    create_res = client.post(
        "/novels/",
        json={"genre": "Sci-Fi", "rough_idea": "A robot learns to paint.", "target_length": 55000},
    )
    assert create_res.status_code == 200
    novel = create_res.json()
    novel_id = novel["id"]
    assert novel["target_length"] == 55000
    assert novel["premise"]
    assert novel["themes"]
    assert novel["current_word_count"] == 0

    # List novels
    list_res = client.get("/novels/")
    assert list_res.status_code == 200
    assert any(n["id"] == novel_id for n in list_res.json())

    # Generate structure
    struct_res = client.post(f"/novels/{novel_id}/structure")
    assert struct_res.status_code == 200

    # Get detail with chapters
    detail_res = client.get(f"/novels/{novel_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert len(detail["chapters"]) == 2
    assert detail["chapters"][0]["summary"]
    chapter_id = detail["chapters"][0]["id"]

    # Write chapter without request body (optional body works)
    write_no_body = client.post(f"/chapters/{chapter_id}/write")
    assert write_no_body.status_code == 200
    page1 = write_no_body.json()
    assert page1["page_number"] == 1
    assert page1["condensed_summary"]

    # Write chapter with explicit scene_instruction
    write_with_instruction = client.post(
        f"/chapters/{chapter_id}/write",
        json={"scene_instruction": "Include a dramatic power outage."},
    )
    assert write_with_instruction.status_code == 200
    page2 = write_with_instruction.json()
    assert page2["page_number"] == 2
    assert "Include a dramatic power outage." in page2["content"]

    # Pages endpoint
    pages_res = client.get(f"/chapters/{chapter_id}/pages")
    assert pages_res.status_code == 200
    assert len(pages_res.json()) == 2

    # Updated word counts reflected in novel detail
    updated_detail = client.get(f"/novels/{novel_id}").json()
    expected_words = page1["word_count"] + page2["word_count"]
    assert updated_detail["chapters"][0]["word_count"] == expected_words
    assert updated_detail["current_word_count"] == expected_words


def test_api_404_handling(client):
    missing_id = uuid4()
    assert client.get(f"/novels/{missing_id}").status_code == 404
    assert client.post(f"/novels/{missing_id}/structure").status_code == 404
    assert client.post(f"/chapters/{missing_id}/write").status_code == 404
    assert client.get(f"/chapters/{missing_id}/pages").status_code == 404


def test_api_returns_400_when_api_key_missing(client, monkeypatch):
    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    llm_service.reset()

    res = client.post("/novels/", json={"genre": "Fantasy", "rough_idea": "Dragons"})
    assert res.status_code == 400
    assert "GOOGLE_API_KEY" in res.json()["detail"]
