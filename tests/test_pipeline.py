import json

import pytest

from novel_agent.core.pipeline import PipelineOrchestrator
from novel_agent.database.repository import ChapterRepository, NovelRepository
from novel_agent.llm.provider import LLMProvider, LLMResponse
from novel_agent.llm.service import llm_service
from novel_agent.utils.parsing import extract_json


class DeterministicTestProvider(LLMProvider):
    def __init__(self):
        self.prompts = []
        self._prose_calls = 0

    def generate_text(self, prompt: str, system_instruction=None, **kwargs) -> LLMResponse:
        self.prompts.append(prompt)
        if "chapter outline" in prompt:
            return LLMResponse(
                content=json.dumps({
                    "plot_threads": [
                        {"type": "Main", "description": "Uncover who built the beacon.", "status": "Active"}
                    ],
                    "chapters": [
                        {
                            "number": 1,
                            "title": "The Descent",
                            "summary": "Mara lowers her pod through the ice fissure.",
                            "pov_character": "Mara Vance",
                        },
                        {
                            "number": 2,
                            "title": "First Signal",
                            "summary": "A repeating chime echoes off the basalt ridge.",
                            "pov_character": "Mara Vance",
                        },
                    ],
                })
            )
        if "Story Bible" in prompt:
            return LLMResponse(
                content=json.dumps({
                    "title": "Echoes of Europa",
                    "premise": "A deep-ice diver discovers a warm ocean city under Europa's crust.",
                    "themes": ["Discovery", "Isolation"],
                    "target_length": 65000,
                    "characters": [
                        {
                            "name": "Mara Vance",
                            "role": "Protagonist",
                            "profile": {"age": 34},
                            "goal": "Map the trench",
                            "conflict": "Oxygen limits versus curiosity",
                        }
                    ],
                    "world_elements": [
                        {
                            "type": "Setting",
                            "description": "Subsurface sea beneath twelve kilometers of ice.",
                            "rules": {"pressure": "extreme"},
                        }
                    ],
                })
            )
        if "concise summary" in prompt.lower():
            return LLMResponse(content=f"Summary for call {self._prose_calls}.")

        self._prose_calls += 1
        return LLMResponse(content=f"Scene {self._prose_calls} unfolds beneath the glowing ice shelf.")

    def count_tokens(self, text: str) -> int:
        return len(text) // 4


def test_full_mock_pipeline_persists_metadata_summaries_and_word_counts(db, db_session_factory):
    provider = DeterministicTestProvider()
    llm_service.providers["mock:mock-model"] = provider

    pipeline = PipelineOrchestrator(db)

    # Phase 1: create novel concept (uses target_length from Story Bible)
    novel = pipeline.create_novel_concept("Sci-Fi", "Ocean city under Europa")
    assert novel.title == "Echoes of Europa"
    assert novel.premise == "A deep-ice diver discovers a warm ocean city under Europa's crust."
    assert novel.themes == ["Discovery", "Isolation"]
    assert novel.target_length == 65000
    assert novel.current_word_count == 0
    assert novel.status == "planning"

    # Phase 2: generate structure and verify chapter summaries + eager loading
    pipeline.generate_structure(novel.id)

    with db_session_factory() as other_session:
        loaded_novel = NovelRepository(other_session).get_with_chapters(novel.id)
    # Accessing chapters outside the session proves selectinload actually eager-loaded them
    assert loaded_novel is not None
    assert [ch.chapter_number for ch in loaded_novel.chapters] == [1, 2]
    assert loaded_novel.chapters[0].summary == "Mara lowers her pod through the ice fissure."
    assert loaded_novel.chapters[1].summary == "A repeating chime echoes off the basalt ridge."

    ch1 = loaded_novel.chapters[0]
    ch2 = loaded_novel.chapters[1]

    # Phase 3a: write first page of chapter 1 with scene_instruction
    page1 = pipeline.write_chapter(novel.id, ch1.id, scene_instruction="Focus on the creaking hull.")
    assert page1.page_number == 1
    assert page1.condensed_summary == "Summary for call 1."
    assert any("Focus on the creaking hull." in p for p in provider.prompts)

    db.refresh(novel)
    ch1_db = ChapterRepository(db).get(ch1.id)
    assert ch1_db.word_count == page1.word_count
    assert novel.current_word_count == page1.word_count
    assert novel.status == "drafting"
    # Outline summary must be preserved alongside the first page summary
    assert "Mara lowers her pod through the ice fissure." in ch1_db.summary
    assert "Page 1: Summary for call 1." in ch1_db.summary

    # Phase 3b: write second page of chapter 1 and one page of chapter 2
    page2 = pipeline.write_chapter(novel.id, ch1.id)
    page3 = pipeline.write_chapter(novel.id, ch2.id)

    db.refresh(novel)
    ch1_db = ChapterRepository(db).get(ch1.id)
    ch2_db = ChapterRepository(db).get(ch2.id)

    assert ch1_db.word_count == page1.word_count + page2.word_count
    assert ch2_db.word_count == page3.word_count
    assert novel.current_word_count == page1.word_count + page2.word_count + page3.word_count
    assert "Mara lowers her pod through the ice fissure." in ch1_db.summary
    assert "Page 1: Summary for call 1." in ch1_db.summary
    assert "Page 2: Summary for call 2." in ch1_db.summary


def test_explicit_target_length_overrides_story_bible_default(db):
    pipeline = PipelineOrchestrator(db)
    novel = pipeline.create_novel_concept("Mystery", "A locked library", target_length=42000)
    assert novel.target_length == 42000
    assert novel.premise is not None
    assert novel.themes is not None


def test_extract_json_handles_fenced_and_invalid_input():
    fenced = 'Sure! ```json\n{"title": "Test"}\n```'
    assert extract_json(fenced) == {"title": "Test"}
    assert extract_json('Result: {"ok": true}') == {"ok": True}
    with pytest.raises(ValueError):
        extract_json("not json at all")
