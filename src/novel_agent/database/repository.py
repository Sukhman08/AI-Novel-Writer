from typing import List, Optional, Type, TypeVar, Generic
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select, update, delete

from src.novel_agent.database.models import Novel, Chapter, Page, Character, PlotThread, WorldState, Base

T = TypeVar("T", bound=Base)

class BaseRepository(Generic[T]):
    def __init__(self, db: Session, model: Type[T]):
        self.db = db
        self.model = model

    def get(self, id: UUID) -> Optional[T]:
        return self.db.get(self.model, id)

    def get_all(self) -> List[T]:
        return self.db.scalars(select(self.model)).all()

    def create(self, obj: T) -> T:
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj

    def update(self, id: UUID, **kwargs) -> Optional[T]:
        obj = self.get(id)
        if obj:
            for key, value in kwargs.items():
                setattr(obj, key, value)
            self.db.commit()
            self.db.refresh(obj)
        return obj

    def delete(self, id: UUID) -> bool:
        obj = self.get(id)
        if obj:
            self.db.delete(obj)
            self.db.commit()
            return True
        return False

class NovelRepository(BaseRepository[Novel]):
    def __init__(self, db: Session):
        super().__init__(db, Novel)

    def get_with_chapters(self, novel_id: UUID) -> Optional[Novel]:
        # Simple eager load isn't strictly necessary with modern sqlalchemy unless accessing outside session
        return self.get(novel_id)

class ChapterRepository(BaseRepository[Chapter]):
    def __init__(self, db: Session):
        super().__init__(db, Chapter)

    def get_by_novel(self, novel_id: UUID) -> List[Chapter]:
        return self.db.scalars(
            select(Chapter)
            .where(Chapter.novel_id == novel_id)
            .order_by(Chapter.chapter_number)
        ).all()

class PageRepository(BaseRepository[Page]):
    def __init__(self, db: Session):
        super().__init__(db, Page)

    def get_by_chapter(self, chapter_id: UUID) -> List[Page]:
        return self.db.scalars(
            select(Page)
            .where(Page.chapter_id == chapter_id)
            .order_by(Page.page_number)
        ).all()

    def get_last_n_pages(self, chapter_id: UUID, n: int) -> List[Page]:
        # This logic might need to be across chapters, but for now strict per chapter
        return self.db.scalars(
            select(Page)
            .where(Page.chapter_id == chapter_id)
            .order_by(Page.page_number.desc())
            .limit(n)
        ).all()

class CharacterRepository(BaseRepository[Character]):
    def __init__(self, db: Session):
        super().__init__(db, Character)

    def get_by_novel(self, novel_id: UUID) -> List[Character]:
        return self.db.scalars(
            select(Character).where(Character.novel_id == novel_id)
        ).all()

class PlotRepository(BaseRepository[PlotThread]):
    def __init__(self, db: Session):
        super().__init__(db, PlotThread)

    def get_by_novel(self, novel_id: UUID) -> List[PlotThread]:
        return self.db.scalars(
            select(PlotThread).where(PlotThread.novel_id == novel_id)
        ).all()
