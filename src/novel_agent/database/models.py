from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID, uuid4

from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Novel(Base):
    __tablename__ = "novels"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    title: Mapped[str] = mapped_column(String(255))
    genre: Mapped[str] = mapped_column(String(100))
    premise: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    themes: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    target_length: Mapped[int] = mapped_column(Integer)
    current_word_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(50), default="planning")  # planning, drafting, completed
    quality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    # Relationships
    chapters: Mapped[List["Chapter"]] = relationship(
        back_populates="novel",
        cascade="all, delete-orphan",
        order_by="Chapter.chapter_number",
    )
    characters: Mapped[List["Character"]] = relationship(back_populates="novel", cascade="all, delete-orphan")
    plot_threads: Mapped[List["PlotThread"]] = relationship(back_populates="novel", cascade="all, delete-orphan")
    world_elements: Mapped[List["WorldState"]] = relationship(back_populates="novel", cascade="all, delete-orphan")
    context_snapshots: Mapped[List["ContextSnapshot"]] = relationship(back_populates="novel", cascade="all, delete-orphan")


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    novel_id: Mapped[UUID] = mapped_column(ForeignKey("novels.id"))
    chapter_number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(255))
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    pov_character_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("characters.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    novel: Mapped["Novel"] = relationship(back_populates="chapters")
    pages: Mapped[List["Page"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Page.page_number",
    )
    pov_character: Mapped[Optional["Character"]] = relationship()


class Page(Base):
    __tablename__ = "pages"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    chapter_id: Mapped[UUID] = mapped_column(ForeignKey("chapters.id"))
    page_number: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    word_count: Mapped[int] = mapped_column(Integer)
    condensed_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_events: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    character_states: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    chapter: Mapped["Chapter"] = relationship(back_populates="pages")
    snapshots: Mapped[List["ContextSnapshot"]] = relationship(back_populates="page")


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    novel_id: Mapped[UUID] = mapped_column(ForeignKey("novels.id"))
    name: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(100))  # Protagonist, Antagonist, Supporting
    profile: Mapped[dict] = mapped_column(JSON)  # Core Identity
    current_state: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    development_arc: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    relationships: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    novel: Mapped["Novel"] = relationship(back_populates="characters")


class PlotThread(Base):
    __tablename__ = "plot_threads"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    novel_id: Mapped[UUID] = mapped_column(ForeignKey("novels.id"))
    thread_type: Mapped[str] = mapped_column(String(100))  # Main, Subplot, Romance, Mystery
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(50))  # Active, Resolved, Abandoned
    key_events: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    resolution_target: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # Chapter number target

    novel: Mapped["Novel"] = relationship(back_populates="plot_threads")


class WorldState(Base):
    __tablename__ = "world_state"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    novel_id: Mapped[UUID] = mapped_column(ForeignKey("novels.id"))
    element_type: Mapped[str] = mapped_column(String(100))  # Geography, Politics, Magic
    description: Mapped[str] = mapped_column(Text)
    rules: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    evolution_history: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)

    novel: Mapped["Novel"] = relationship(back_populates="world_elements")


class ContextSnapshot(Base):
    __tablename__ = "context_snapshots"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    novel_id: Mapped[UUID] = mapped_column(ForeignKey("novels.id"))
    page_id: Mapped[Optional[UUID]] = mapped_column(ForeignKey("pages.id"), nullable=True)
    full_context: Mapped[str] = mapped_column(Text)  # The actual prompt sent to LLM
    compressed_context: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    context_version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    novel: Mapped["Novel"] = relationship(back_populates="context_snapshots")
    page: Mapped["Page"] = relationship(back_populates="snapshots")
