from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime

# Novel Schemas
class NovelCreate(BaseModel):
    genre: str
    rough_idea: str
    target_length: Optional[int] = 80000

class NovelResponse(BaseModel):
    id: UUID
    title: str
    genre: str
    status: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

# Chapter Schemas
class ChapterResponse(BaseModel):
    id: UUID
    chapter_number: int
    title: str
    word_count: int
    pov_character_id: Optional[UUID]

    class Config:
        from_attributes = True

# Page Schemas
class PageResponse(BaseModel):
    id: UUID
    page_number: int
    content: str
    word_count: int
    condensed_summary: Optional[str]

    class Config:
        from_attributes = True

# Detailed Novel Response
class NovelDetailResponse(NovelResponse):
    chapters: List[ChapterResponse]

# Action Schemas
class GenerateStructureRequest(BaseModel):
    novel_id: UUID

class WriteChapterRequest(BaseModel):
    novel_id: UUID
    chapter_id: UUID
