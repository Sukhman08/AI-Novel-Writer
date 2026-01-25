import sys
import os
import json
from src.novel_agent.database.connection import init_db, get_db_context
from src.novel_agent.core.pipeline import PipelineOrchestrator
from src.novel_agent.llm.service import llm_service
from src.novel_agent.llm.provider import LLMProvider, LLMResponse

# --- Mock Setup ---
class IntegrationMockProvider(LLMProvider):
    def generate_text(self, prompt: str, **kwargs) -> LLMResponse:
        content = ""
        if "chapter outline" in prompt:
            content = json.dumps({
                "plot_threads": [{"type": "Main", "description": "Testing", "status": "Active"}],
                "chapters": [{"number": 1, "title": "Setup", "pov_character": "Tester"}]
            })
        elif "Story Bible" in prompt:
            content = json.dumps({
                "title": "Integration Test Novel",
                "premise": "Testing the full agent flow.",
                "characters": [{"name": "Tester", "role": "Protag", "profile": {}, "goal": "Pass", "conflict": "Bugs"}],
                "world_elements": [{"type": "Repo", "description": "The Codebase"}]
            })
        else:
            content = "This is the content of the chapter."

        return LLMResponse(content=content)

    def count_tokens(self, text: str) -> int:
        return 10

mock = IntegrationMockProvider()
llm_service.providers["google:gemini-1.5-pro-latest"] = mock
llm_service.providers["google:gemini-1.5-flash"] = mock
llm_service.providers["mock:gemini-1.5-pro-latest"] = mock

# --- Verification Logic ---
def verify_full_flow():
    print(">>> Initializing DB...")
    init_db()

    with get_db_context() as db:
        pipeline = PipelineOrchestrator(db)

        print(">>> 1. Creating Novel Concept...")
        novel = pipeline.create_novel_concept("Tech", "Build an agent")
        assert novel.title == "Integration Test Novel"
        print(f"    Novel created: {novel.id}")

        print(">>> 2. Generating Structure...")
        pipeline.generate_structure(novel.id)
        db.refresh(novel)
        assert len(novel.chapters) == 1
        print("    Structure generated.")

        print(">>> 3. Writing Chapter...")
        chap_id = novel.chapters[0].id
        page = pipeline.write_chapter(novel.id, chap_id)
        assert "This is the content" in page.content
        print("    Chapter written.")

        print("\n>>> SUCCESS: Full flow verified.")

if __name__ == "__main__":
    verify_full_flow()
