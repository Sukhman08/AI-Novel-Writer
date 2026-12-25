from typing import Optional
from uuid import UUID
import logging

from sqlalchemy.orm import Session

from novel_agent.database.models import Novel
from novel_agent.database.repository import (
    NovelRepository,
    ChapterRepository,
    PageRepository,
    CharacterRepository,
    PlotRepository,
)
from novel_agent.llm.service import llm_service

logger = logging.getLogger(__name__)


class ContextManager:
    def __init__(self, db: Session):
        self.db = db
        self.novel_repo = NovelRepository(db)
        self.chapter_repo = ChapterRepository(db)
        self.page_repo = PageRepository(db)
        self.char_repo = CharacterRepository(db)
        self.plot_repo = PlotRepository(db)

        self.compressor_llm = llm_service.get_provider("context_compression")

    def assemble_context(self, novel_id: UUID, current_chapter_id: Optional[UUID] = None) -> str:
        """
        Assembles the full context for the LLM based on the hierarchical strategy.
        """
        novel = self.novel_repo.get(novel_id)
        if not novel:
            raise ValueError(f"Novel not found: {novel_id}")

        context_parts = []

        # 1. Story Bible Metadata
        story_lines = [f"## NOVEL: {novel.title}", f"Genre: {novel.genre}"]
        if novel.premise:
            story_lines.append(f"Premise: {novel.premise}")
        if novel.themes:
            themes_str = ", ".join(str(t) for t in novel.themes)
            story_lines.append(f"Themes: {themes_str}")
        context_parts.append("\n".join(story_lines))

        # 2. Character & World State
        context_parts.append(self._get_character_context(novel_id))
        context_parts.append(self._get_world_context(novel))

        # 3. Plot Structure
        context_parts.append(self._get_plot_context(novel_id))

        # 4. Historical Content & Summaries
        if current_chapter_id:
            history_context = self._get_historical_context(novel_id, current_chapter_id)
            if history_context:
                context_parts.append(history_context)

        return "\n\n".join(context_parts)

    def _get_character_context(self, novel_id: UUID) -> str:
        chars = self.char_repo.get_by_novel(novel_id)
        if not chars:
            return "## CHARACTERS\nNo characters defined yet."

        lines = ["## CHARACTERS"]
        for char in chars:
            lines.append(f"Name: {char.name} ({char.role})")
            profile_str = ", ".join([f"{k}: {v}" for k, v in char.profile.items()]) if char.profile else ""
            lines.append(f"  Profile: {profile_str}")
            if char.current_state:
                lines.append(f"  Current State: {char.current_state}")
        return "\n".join(lines)

    def _get_world_context(self, novel: Novel) -> str:
        elements = novel.world_elements
        if not elements:
            return "## WORLD SETTING\nNo specific world details defined."

        lines = ["## WORLD SETTING"]
        for el in elements:
            lines.append(f"[{el.element_type}] {el.description}")
        return "\n".join(lines)

    def _get_plot_context(self, novel_id: UUID) -> str:
        plots = self.plot_repo.get_by_novel(novel_id)
        if not plots:
            return "## PLOT STRUCTURE\nNo plot threads defined."

        lines = ["## PLOT STRUCTURE"]
        for p in plots:
            lines.append(f"Thread: {p.thread_type} - {p.status}")
            lines.append(f"Description: {p.description}")
        return "\n".join(lines)

    def _get_historical_context(self, novel_id: UUID, current_chapter_id: UUID) -> str:
        """
        Retrieves last 5 pages full content, current chapter summary, and previous chapter summaries.
        """
        chapters = self.chapter_repo.get_by_novel(novel_id)
        current_idx = next((i for i, c in enumerate(chapters) if c.id == current_chapter_id), -1)

        if current_idx == -1:
            return ""

        context_lines = ["## STORY SO FAR"]

        prev_chapters = chapters[:current_idx]
        if prev_chapters:
            context_lines.append("### Previous Chapters")
            relevant_prev = prev_chapters[-3:]
            for ch in relevant_prev:
                summary = ch.summary
                if not summary:
                    pages = self.page_repo.get_by_chapter(ch.id)
                    if pages and pages[-1].condensed_summary:
                        summary = pages[-1].condensed_summary
                    else:
                        summary = "No summary available."
                context_lines.append(f"Chapter {ch.chapter_number}: {ch.title}\nSummary: {summary}\n")

        curr_pages = self.page_repo.get_by_chapter(current_chapter_id)
        if curr_pages:
            context_lines.append(f"### Current Chapter: {chapters[current_idx].title}")

            if len(curr_pages) > 5:
                early_pages = curr_pages[:-5]
                recent_pages = curr_pages[-5:]

                early_summaries = []
                for p in early_pages:
                    if p.condensed_summary:
                        early_summaries.append(f"Page {p.page_number}: {p.condensed_summary}")

                if early_summaries:
                    context_lines.append("#### Recent Events (Summarized)")
                    context_lines.append("\n".join(early_summaries))
            else:
                recent_pages = curr_pages

            context_lines.append("#### Recent Pages (Full Text)")
            for p in recent_pages:
                context_lines.append(f"--- Page {p.page_number} ---\n{p.content}\n")

        return "\n".join(context_lines)

    def compress_page(self, page_content: str) -> str:
        """
        Uses the LLM to generate a condensed summary of a page.
        """
        prompt = f"""
        Analyze the following text from a novel page and provide a concise summary (max 100 words).
        Focus on key events, character development, and important plot points.

        TEXT:
        {page_content}
        """
        response = self.compressor_llm.generate_text(prompt)
        return response.content.strip()

    def update_page_summary(self, page_id: UUID) -> Optional[str]:
        """
        Generates and persists the summary for a specific page.
        """
        page = self.page_repo.get(page_id)
        if page and page.content:
            summary = self.compress_page(page.content)
            self.page_repo.update(page.id, condensed_summary=summary)
            return summary
        return None
