from typing import Optional, Dict, Any
from uuid import UUID
from sqlalchemy.orm import Session
import logging

from src.novel_agent.database.models import Novel, Chapter, Page, Character, PlotThread, WorldState
from src.novel_agent.database.repository import NovelRepository, CharacterRepository, PlotRepository, ChapterRepository, PageRepository
from src.novel_agent.core.generators import StoryGenesisModule, NarrativeArchitectureModule, ProseGenerationModule
from src.novel_agent.core.context import ContextManager

logger = logging.getLogger(__name__)

class PipelineOrchestrator:
    def __init__(self, db: Session):
        self.db = db
        self.genesis = StoryGenesisModule(db)
        self.architecture = NarrativeArchitectureModule(db)
        self.prose = ProseGenerationModule(db)
        self.context_manager = ContextManager(db)

        self.novel_repo = NovelRepository(db)
        self.chapter_repo = ChapterRepository(db)
        self.page_repo = PageRepository(db)
        self.char_repo = CharacterRepository(db)
        self.plot_repo = PlotRepository(db)

    def create_novel_concept(self, genre: str, rough_idea: str) -> Novel:
        """
        Phase 1: Generates story bible and saves to DB.
        """
        logger.info(f"Generating concept for genre: {genre}")
        data = self.genesis.create_story_bible(genre, rough_idea)

        # Create Novel
        novel = Novel(
            title=data.get("title", "Untitled"),
            genre=genre,
            target_length=80000, # Default
            status="planning"
        )
        self.novel_repo.create(novel)

        # Create Characters
        for char_data in data.get("characters", []):
            char = Character(
                novel_id=novel.id,
                name=char_data.get("name"),
                role=char_data.get("role", "Support"),
                profile=char_data.get("profile", {}),
                development_arc={"goal": char_data.get("goal"), "conflict": char_data.get("conflict")}
            )
            self.char_repo.create(char)

        # Create World Elements
        for world_data in data.get("world_elements", []):
            world = WorldState(
                novel_id=novel.id,
                element_type=world_data.get("type", "General"),
                description=world_data.get("description", ""),
                rules=world_data.get("rules", {})
            )
            self.db.add(world)
        self.db.commit()

        return novel

    def generate_structure(self, novel_id: UUID):
        """
        Phase 2: Generates plot and chapter outline.
        """
        logger.info(f"Generating structure for novel: {novel_id}")
        data = self.architecture.generate_outline(novel_id)

        # Save Plot Threads
        for thread in data.get("plot_threads", []):
            pt = PlotThread(
                novel_id=novel_id,
                thread_type=thread.get("type", "Main"),
                description=thread.get("description", ""),
                status=thread.get("status", "Active")
            )
            self.plot_repo.create(pt)

        # Save Chapters
        # Look up characters to map POV
        chars = {c.name: c.id for c in self.char_repo.get_by_novel(novel_id)}

        for ch_data in data.get("chapters", []):
            pov_name = ch_data.get("pov_character")
            pov_id = chars.get(pov_name) if pov_name else None

            chapter = Chapter(
                novel_id=novel_id,
                chapter_number=ch_data.get("number"),
                title=ch_data.get("title"),
                pov_character_id=pov_id
            )
            self.chapter_repo.create(chapter)

            # We might want to save the summary somewhere, currently Page model has summary
            # We can create a placeholder Page 0 or just store it later.
            # For now, we leave it.

    def write_chapter(self, novel_id: UUID, chapter_id: UUID) -> Page:
        """
        Phase 3: Writes content for a chapter.
        This simple version writes one 'page' (scene) at a time.
        """
        logger.info(f"Writing chapter: {chapter_id}")

        # Determine page number
        existing_pages = self.page_repo.get_by_chapter(chapter_id)
        page_num = len(existing_pages) + 1

        content = self.prose.generate_scene(novel_id, chapter_id)

        page = Page(
            chapter_id=chapter_id,
            page_number=page_num,
            content=content,
            word_count=len(content.split())
        )
        self.page_repo.create(page)

        # Trigger summary generation immediately
        self.context_manager.update_page_summary(page.id)

        return page
