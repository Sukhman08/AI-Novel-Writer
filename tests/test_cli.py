from contextlib import contextmanager
from uuid import uuid4

import pytest
from typer.testing import CliRunner

from novel_agent.cli import main as cli_main
from novel_agent.config import settings
from novel_agent.core.pipeline import PipelineOrchestrator
from novel_agent.llm.service import llm_service

runner = CliRunner()


@pytest.fixture()
def patch_cli_db(db_session_factory, monkeypatch):
    @contextmanager
    def _test_db_context():
        session = db_session_factory()
        try:
            yield session
        finally:
            session.close()

    monkeypatch.setattr(cli_main, "get_db_context", _test_db_context)
    monkeypatch.setattr(cli_main, "init_db", lambda: None)


def test_cli_help_and_list_command_name(patch_cli_db):
    help_res = runner.invoke(cli_main.app, ["--help"])
    assert help_res.exit_code == 0
    for cmd in ("init", "create", "list", "manage"):
        assert cmd in help_res.output

    list_res = runner.invoke(cli_main.app, ["list"])
    assert list_res.exit_code == 0
    assert "No novels found" in list_res.output


def test_cli_create_and_list_novel(patch_cli_db):
    create_res = runner.invoke(
        cli_main.app,
        ["create", "--genre", "Sci-Fi", "--idea", "A lonely lighthouse in orbit", "--target-length", "70000"],
    )
    assert create_res.exit_code == 0
    assert "Mock Novel" in create_res.output

    list_res = runner.invoke(cli_main.app, ["list"])
    assert list_res.exit_code == 0
    normalized_output = " ".join(list_res.output.split())
    assert "Mock" in normalized_output
    assert "Novel" in normalized_output
    assert "Sci-Fi" in normalized_output


def test_cli_manage_read_unwritten_then_write_and_read(patch_cli_db, db_session_factory):
    with db_session_factory() as session:
        pipeline = PipelineOrchestrator(session)
        novel = pipeline.create_novel_concept("Sci-Fi", "Station mystery")
        pipeline.generate_structure(novel.id)
        novel_id = str(novel.id)

    # Interactive sequence: read ch 1 (unwritten) -> write ch 1 (with instruction) -> read ch 1 -> exit
    user_input = "\n".join([
        "read",
        "1",
        "write",
        "1",
        "Open with static on the comms",
        "read",
        "1",
        "exit",
    ]) + "\n"

    res = runner.invoke(cli_main.app, ["manage", novel_id], input=user_input)
    assert res.exit_code == 0
    assert "no written pages yet" in res.output
    # Strip Rich box-drawing borders and collapse whitespace before asserting wrapped prose
    plain = "".join(" " if ch in "│┌┐└┘─┬┴├┤┼" else ch for ch in res.output)
    normalized = " ".join(plain.split())
    assert "Open with static on the comms" in normalized
    assert "Mock Protagonist" in normalized
    assert "36" in normalized


def test_cli_error_messages_for_bad_ids_and_missing_key(patch_cli_db, monkeypatch):
    bad_uuid = runner.invoke(cli_main.app, ["manage", "not-a-uuid"])
    assert bad_uuid.exit_code != 0
    assert "Invalid novel ID" in bad_uuid.output

    missing_novel = runner.invoke(cli_main.app, ["manage", str(uuid4())])
    assert missing_novel.exit_code != 0
    assert "Novel not found" in missing_novel.output

    monkeypatch.setattr(settings, "DEFAULT_PROVIDER", "google")
    monkeypatch.setattr(settings, "GOOGLE_API_KEY", None)
    llm_service.reset()

    missing_key = runner.invoke(cli_main.app, ["create", "--genre", "Noir", "--idea", "Rainy alley"])
    assert missing_key.exit_code != 0
    assert "GOOGLE_API_KEY" in missing_key.output
