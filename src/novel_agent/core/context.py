from typing import List, Dict, Optional
from uuid import UUID
import logging
from sqlalchemy.orm import Session

from src.novel_agent.database.models import Novel, Chapter, Page, Character, PlotThread, WorldState
from src.novel_agent.database.repository import NovelRepository, ChapterRepository, PageRepository, CharacterRepository, PlotRepository
from src.novel_agent.llm.service import llm_service
from src.novel_agent.config import settings

logger = logging.getLogger(__name__)

class ContextManager:
    def __init__(self, db: Session):
        self.db = db
        self.novel_repo = NovelRepository(db)
        self.chapter_repo = ChapterRepository(db)
        self.page_repo = PageRepository(db)
        self.char_repo = CharacterRepository(db)
        self.plot_repo = PlotRepository(db)

        # We use the context compression model for... compression
        self.compressor_llm = llm_service.get_provider("context_compression")

    def assemble_context(self, novel_id: UUID, current_chapter_id: Optional[UUID] = None) -> str:
        """
        Assembles the full context for the LLM based on the hierarchical strategy.
        """
        novel = self.novel_repo.get(novel_id)
        if not novel:
            raise ValueError("Novel not found")

        # 1. System Instructions are handled by the caller/prompt template usually,
        # but we can return a structured context object.
        # Here we will build a large string block for the "Context" section of the prompt.

        context_parts = []

        # 2. Character & World State
        context_parts.append(self._get_character_context(novel_id))
        context_parts.append(self._get_world_context(novel))

        # 3. Plot Structure
        context_parts.append(self._get_plot_context(novel_id))

        # 4. Historical Content & Summaries
        if current_chapter_id:
            history_context = self._get_historical_context(novel_id, current_chapter_id)
            context_parts.append(history_context)

        return "\n\n".join(context_parts)

    def _get_character_context(self, novel_id: UUID) -> str:
        chars = self.char_repo.get_by_novel(novel_id)
        if not chars:
            return "CHARACTERS: No characters defined yet."

        lines = ["## CHARACTERS"]
        for char in chars:
            lines.append(f"Name: {char.name} ({char.role})")
            # Convert JSON profile to string representation
            profile_str = ", ".join([f"{k}: {v}" for k, v in char.profile.items()]) if char.profile else ""
            lines.append(f"  Profile: {profile_str}")
            if char.current_state:
                lines.append(f"  Current State: {char.current_state}")
        return "\n".join(lines)

    def _get_world_context(self, novel: Novel) -> str:
        # Assuming we can access relationship directly or use repo
        # Using repo approach for consistency usually, but relationships are loaded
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
        # Find current chapter index
        current_idx = next((i for i, c in enumerate(chapters) if c.id == current_chapter_id), -1)

        if current_idx == -1:
            return ""

        context_lines = ["## STORY SO FAR"]

        # Previous Chapters (Summaries)
        # We take all previous chapters. If too many, we might need to rely on the "Condensed Historical"
        # but for now let's assume we list their titles/summaries if available.
        # Since 'summary' isn't a column on Chapter (it is on Page?), I'll check the spec.
        # Spec: "Chapter Summaries (Current + Previous 3)".
        # Spec says "Pages" have "condensed_summary". Chapter table doesn't have summary column in my model.
        # I should probably aggregate page summaries or assume the last page of a chapter holds the chapter summary.
        # For this implementation, I will list previous chapters and maybe the summary of their last page.

        prev_chapters = chapters[:current_idx]
        if prev_chapters:
            context_lines.append("### Previous Chapters")
            # Limit to last 3 for detailed summary as per spec
            relevant_prev = prev_chapters[-3:]
            for ch in relevant_prev:
                # Get last page to see if it has a summary
                pages = self.page_repo.get_by_chapter(ch.id)
                summary = "No summary available."
                if pages and pages[-1].condensed_summary:
                    summary = pages[-1].condensed_summary
                context_lines.append(f"Chapter {ch.chapter_number}: {ch.title}\nSummary: {summary}\n")

        # Current Chapter (So far)
        # We need "Last 5 Pages Full Content"
        # And "Condensed" for the rest of the current chapter?
        # Let's get all pages for current chapter
        curr_pages = self.page_repo.get_by_chapter(current_chapter_id)

        if curr_pages:
            context_lines.append(f"### Current Chapter: {chapters[current_idx].title}")

            # If more than 5 pages, summarize the early ones
            if len(curr_pages) > 5:
                early_pages = curr_pages[:-5]
                recent_pages = curr_pages[-5:]

                # We should have summaries for early pages ideally stored
                # If not, we might need to generate them, but that's expensive here.
                # We assume the pipeline generates them after writing.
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

    def update_page_summary(self, page_id: UUID):
        """
        Updates the summary for a specific page.
        """
        page = self.page_repo.get(page_id)
        if page and page.content:
            summary = self.compress_page(page.content)
            self.page_repo.update(page.id, condensed_summary=summary)
