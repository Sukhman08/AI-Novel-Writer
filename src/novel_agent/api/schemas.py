from datetime import datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict


# Novel Schemas
class NovelCreate(BaseModel):
    genre: str
    rough_idea: str
    target_length: Optional[int] = None


class NovelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    genre: str
    premise: Optional[str] = None
    themes: Optional[List[str]] = None
    target_length: int
    current_word_count: int
    status: str
    created_at: datetime
    updated_at: datetime


# Chapter Schemas
class ChapterResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    chapter_number: int
    title: str
    summary: Optional[str] = None
    word_count: int
    pov_character_id: Optional[UUID] = None


# Page Schemas
class PageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    page_number: int
    content: str
    word_count: int
    condensed_summary: Optional[str] = None


# Detailed Novel Response
class NovelDetailResponse(NovelResponse):
    chapters: List[ChapterResponse]


# Action Schemas
class WriteChapterRequest(BaseModel):
    scene_instruction: Optional[str] = None
