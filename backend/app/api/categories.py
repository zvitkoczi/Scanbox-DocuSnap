from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session
from ..models import Category

router = APIRouter(prefix="/api/categories", tags=["categories"])


@router.get("")
def list_categories(session: Session = Depends(get_session)) -> list[Category]:
    return session.exec(select(Category).order_by(Category.name)).all()
