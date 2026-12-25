from typing import Optional
from uuid import UUID
import logging

from sqlalchemy.orm import Session

from novel_agent.database.models import Novel, Chapter, Page, Character, PlotThread, WorldState
from novel_agent.database.repository import (
    NovelRepository,
    CharacterRepository,
    PlotRepository,
    ChapterRepository,
    PageRepository,
)
from novel_agent.core.generators import (
    StoryGenesisModule,
    NarrativeArchitectureModule,
    ProseGenerationModule,
)
from novel_agent.core.context import ContextManager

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

    def create_novel_concept(
        self,
        genre: str,
        rough_idea: str,
        target_length: Optional[int] = None,
    ) -> Novel:
        """
        Phase 1: Generates a Story Bible and persists the novel, characters, and world state.
        """
        logger.info(f"Generating concept for genre: {genre}")
        data = self.genesis.create_story_bible(genre, rough_idea)

        raw_target = data.get("target_length")
        resolved_target_length = (
            target_length
            if target_length is not None
            else (int(raw_target) if raw_target else 80000)
        )

        novel = Novel(
            title=data.get("title", "Untitled"),
            genre=genre,
            premise=data.get("premise"),
            themes=data.get("themes"),
            target_length=resolved_target_length,
            status="planning",
        )
        self.novel_repo.create(novel)

        for char_data in data.get("characters", []):
            char = Character(
                novel_id=novel.id,
                name=char_data.get("name", "Unnamed"),
                role=char_data.get("role", "Support"),
                profile=char_data.get("profile", {}),
                development_arc={
                    "goal": char_data.get("goal"),
                    "conflict": char_data.get("conflict"),
                },
            )
            self.char_repo.create(char)

        for world_data in data.get("world_elements", []):
            world = WorldState(
                novel_id=novel.id,
                element_type=world_data.get("type", "General"),
                description=world_data.get("description", ""),
                rules=world_data.get("rules", {}),
            )
            self.db.add(world)
        self.db.commit()
        self.db.refresh(novel)

        return novel

    def generate_structure(self, novel_id: UUID) -> None:
        """
        Phase 2: Generates plot threads and chapter outline.
        """
        novel = self.novel_repo.get(novel_id)
        if not novel:
            raise ValueError(f"Novel not found: {novel_id}")

        logger.info(f"Generating structure for novel: {novel_id}")
        data = self.architecture.generate_outline(novel_id)

        for thread in data.get("plot_threads", []):
            pt = PlotThread(
                novel_id=novel_id,
                thread_type=thread.get("type", "Main"),
                description=thread.get("description", ""),
                status=thread.get("status", "Active"),
            )
            self.plot_repo.create(pt)

        chars = {c.name: c.id for c in self.char_repo.get_by_novel(novel_id)}

        for ch_data in data.get("chapters", []):
            pov_name = ch_data.get("pov_character")
            pov_id = chars.get(pov_name) if pov_name else None

            chapter = Chapter(
                novel_id=novel_id,
                chapter_number=ch_data.get("number"),
                title=ch_data.get("title", "Untitled Chapter"),
                summary=ch_data.get("summary"),
                pov_character_id=pov_id,
            )
            self.chapter_repo.create(chapter)

    def write_chapter(
        self,
        novel_id: UUID,
        chapter_id: UUID,
        scene_instruction: Optional[str] = None,
    ) -> Page:
        """
        Phase 3: Writes one page (scene) for a chapter and updates summaries and word counts.
        """
        novel = self.novel_repo.get(novel_id)
        if not novel:
            raise ValueError(f"Novel not found: {novel_id}")

        chapter = self.chapter_repo.get(chapter_id)
        if not chapter or chapter.novel_id != novel_id:
            raise ValueError(f"Chapter not found for novel {novel_id}: {chapter_id}")

        logger.info(f"Writing chapter: {chapter_id}")

        existing_pages = self.page_repo.get_by_chapter(chapter_id)
        page_num = len(existing_pages) + 1

        content = self.prose.generate_scene(
            novel_id,
            chapter_id,
            scene_instruction=scene_instruction,
        )

        page = Page(
            chapter_id=chapter_id,
            page_number=page_num,
            content=content,
            word_count=len(content.split()),
        )
        self.page_repo.create(page)

        page_summary = self.context_manager.update_page_summary(page.id)

        # Preserve prior chapter summary / outline context when updating chapter summary
        if page_summary:
            entry = f"Page {page.page_number}: {page_summary}"
            if chapter.summary:
                updated_summary = f"{chapter.summary}\n{entry}"
            else:
                updated_summary = entry
        else:
            updated_summary = chapter.summary

        # Recalculate chapter word count from all persisted pages
        all_chapter_pages = self.page_repo.get_by_chapter(chapter_id)
        chapter_word_count = sum(p.word_count for p in all_chapter_pages)
        self.chapter_repo.update(
            chapter_id,
            word_count=chapter_word_count,
            summary=updated_summary,
        )

        # Recalculate novel total word count across all chapters
        all_chapters = self.chapter_repo.get_by_novel(novel_id)
        novel_word_count = sum(ch.word_count for ch in all_chapters)
        novel_updates = {"current_word_count": novel_word_count}
        if novel.status == "planning":
            novel_updates["status"] = "drafting"
        self.novel_repo.update(novel_id, **novel_updates)

        self.db.refresh(page)
        return page
