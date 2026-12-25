from contextlib import asynccontextmanager
from typing import List, Optional
from uuid import UUID

from fastapi import Body, Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from novel_agent.api import schemas
from novel_agent.config import settings
from novel_agent.core.pipeline import PipelineOrchestrator
from novel_agent.database.connection import get_db, init_db
from novel_agent.database.repository import NovelRepository, ChapterRepository, PageRepository
from novel_agent.llm.service import MissingAPIKeyError


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title=settings.APP_NAME, version=settings.APP_VERSION, lifespan=lifespan)


@app.get("/")
def root():
    return {"message": "AI Novel Writer Agent API is running"}


@app.post("/novels/", response_model=schemas.NovelResponse)
def create_novel(request: schemas.NovelCreate, db: Session = Depends(get_db)):
    try:
        pipeline = PipelineOrchestrator(db)
        return pipeline.create_novel_concept(
            request.genre,
            request.rough_idea,
            target_length=request.target_length,
        )
    except MissingAPIKeyError as e:
        raise HTTPException(status_code=400, detail=str(e))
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
    repo = NovelRepository(db)
    if not repo.get(novel_id):
        raise HTTPException(status_code=404, detail="Novel not found")

    try:
        pipeline = PipelineOrchestrator(db)
        pipeline.generate_structure(novel_id)
        return {"status": "Structure generated"}
    except MissingAPIKeyError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/chapters/{chapter_id}/write", response_model=schemas.PageResponse)
def write_chapter(
    chapter_id: UUID,
    request: Optional[schemas.WriteChapterRequest] = Body(default=None),
    db: Session = Depends(get_db),
):
    repo = ChapterRepository(db)
    chapter = repo.get(chapter_id)
    if not chapter:
        raise HTTPException(status_code=404, detail="Chapter not found")

    scene_instruction = request.scene_instruction if request else None
    try:
        pipeline = PipelineOrchestrator(db)
        return pipeline.write_chapter(
            chapter.novel_id,
            chapter_id,
            scene_instruction=scene_instruction,
        )
    except MissingAPIKeyError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/chapters/{chapter_id}/pages", response_model=List[schemas.PageResponse])
def get_chapter_pages(chapter_id: UUID, db: Session = Depends(get_db)):
    chapter_repo = ChapterRepository(db)
    if not chapter_repo.get(chapter_id):
        raise HTTPException(status_code=404, detail="Chapter not found")
    page_repo = PageRepository(db)
    return page_repo.get_by_chapter(chapter_id)
