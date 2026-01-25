from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List
from uuid import UUID

from src.novel_agent.config import settings
from src.novel_agent.database.connection import get_db, init_db
from src.novel_agent.database.repository import NovelRepository, ChapterRepository, PageRepository
from src.novel_agent.core.pipeline import PipelineOrchestrator
from src.novel_agent.api import schemas

app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION)

@app.on_event("startup")
def on_startup():
    init_db()

@app.get("/")
def root():
    return {"message": "AI Novel Writer Agent API is running"}

@app.post("/novels/", response_model=schemas.NovelResponse)
def create_novel(request: schemas.NovelCreate, db: Session = Depends(get_db)):
    pipeline = PipelineOrchestrator(db)
    try:
        novel = pipeline.create_novel_concept(request.genre, request.rough_idea)
        return novel
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/novels/", response_model=List[schemas.NovelResponse])
def list_novels(db: Session = Depends(get_db)):
    repo = NovelRepository(db)
    return repo.get_all()

@app.get("/novels/{novel_id}", response_model=schemas.NovelDetailResponse)
def get_novel(novel_id: UUID, db: Session = Depends(get_db)):
    repo = NovelRepository(db)
    novel = repo.get_with_chapters(novel_id)
    if not novel:
        raise HTTPException(status_code=404, detail="Novel not found")
    return novel

@app.post("/novels/{novel_id}/structure")
def generate_structure(novel_id: UUID, db: Session = Depends(get_db)):
    pipeline = PipelineOrchestrator(db)
    try:
        pipeline.generate_structure(novel_id)
        return {"status": "Structure generated"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/chapters/{chapter_id}/write", response_model=schemas.PageResponse)
def write_chapter(chapter_id: UUID, db: Session = Depends(get_db)):
    # We need novel_id. Fetch chapter first.
    repo = ChapterRepository(db)
    chapter = repo.get(chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    pipeline = PipelineOrchestrator(db)
    try:
        page = pipeline.write_chapter(chapter.novel_id, chapter_id)
        return page
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/chapters/{chapter_id}/pages", response_model=List[schemas.PageResponse])
def get_chapter_pages(chapter_id: UUID, db: Session = Depends(get_db)):
    repo = PageRepository(db)
    return repo.get_by_chapter(chapter_id)
