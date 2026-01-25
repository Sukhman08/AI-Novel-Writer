from typing import List, Dict, Any, Optional
from uuid import UUID
import logging
from sqlalchemy.orm import Session
import json

from src.novel_agent.database.models import Novel, Chapter, Page, Character, PlotThread, WorldState
from src.novel_agent.database.repository import NovelRepository, CharacterRepository, PlotRepository
from src.novel_agent.llm.service import llm_service
from src.novel_agent.utils.parsing import extract_json
from src.novel_agent.core.context import ContextManager

logger = logging.getLogger(__name__)

class StoryGenesisModule:
    def __init__(self, db: Session):
        self.db = db
        self.llm = llm_service.get_provider("story_planning")

    def create_story_bible(self, genre: str, rough_idea: str = "") -> Dict[str, Any]:
        """
        Generates the initial story bible: Title, Premise, Characters, World.
        """
        prompt = f"""
        You are a best-selling author and editor. Create a comprehensive Story Bible for a new novel.

        Genre: {genre}
        Rough Idea: {rough_idea if rough_idea else "Surprise me with a unique, hooking concept."}

        Output valid JSON with the following structure:
        {{
            "title": "Novel Title",
            "premise": "A detailed 1-paragraph premise...",
            "themes": ["Theme 1", "Theme 2"],
            "characters": [
                {{
                    "name": "Name",
                    "role": "Protagonist",
                    "profile": {{ "age": 25, "traits": "..." }},
                    "goal": "Main goal",
                    "conflict": "Main internal/external conflict"
                }}
            ],
            "world_elements": [
                {{
                    "type": "Setting",
                    "description": "Description of the main setting...",
                    "rules": {{ "key": "value" }}
                }}
            ]
        }}
        """
        response = self.llm.generate_text(prompt, temperature=0.8)
        try:
            data = extract_json(response.content)
            return data
        except Exception as e:
            logger.error(f"Failed to parse Story Genesis: {e}")
            raise

class NarrativeArchitectureModule:
    def __init__(self, db: Session):
        self.db = db
        self.llm = llm_service.get_provider("story_planning")
        self.context_manager = ContextManager(db)

    def generate_outline(self, novel_id: UUID) -> List[Dict[str, Any]]:
        """
        Generates a chapter-by-chapter outline.
        """
        context = self.context_manager.assemble_context(novel_id)

        prompt = f"""
        Based on the provided Story Bible and Context, create a detailed chapter outline for the novel.
        Aim for 10-15 chapters for this initial outline.

        CONTEXT:
        {context}

        Output valid JSON with the following structure:
        {{
            "plot_threads": [
                {{ "type": "Main", "description": "...", "status": "Active" }}
            ],
            "chapters": [
                {{
                    "number": 1,
                    "title": "Chapter Title",
                    "summary": "Detailed summary of events...",
                    "pov_character": "Character Name"
                }}
            ]
        }}
        """
        response = self.llm.generate_text(prompt, temperature=0.7)
        try:
            data = extract_json(response.content)
            return data
        except Exception as e:
            logger.error(f"Failed to parse Outline: {e}")
            raise

class ProseGenerationModule:
    def __init__(self, db: Session):
        self.db = db
        self.llm = llm_service.get_provider("prose_generation")
        self.context_manager = ContextManager(db)

    def generate_scene(self, novel_id: UUID, chapter_id: UUID, scene_instruction: Optional[str] = None) -> str:
        """
        Generates prose for a scene/page.
        """
        context = self.context_manager.assemble_context(novel_id, current_chapter_id=chapter_id)

        # Get chapter info for specific guidance
        chapter = self.db.get(Chapter, chapter_id)
        chapter_guidance = f"Chapter {chapter.chapter_number}: {chapter.title}"

        # In a real pipeline, we'd have scene-specific breakdowns. Here we use the chapter title/summary implicit in context
        # or explicit instruction.

        prompt = f"""
        Write the next scene for the novel.
        Focus on immersive sensory details, strong character voice, and moving the plot forward.
        Write roughly 600-800 words.

        CURRENT CHAPTER: {chapter_guidance}
        INSTRUCTION: {scene_instruction if scene_instruction else "Continue the story naturally from the context."}

        CONTEXT:
        {context}

        Output only the story text. Do not include meta-commentary.
        """

        response = self.llm.generate_text(prompt, temperature=0.85)
        return response.content
