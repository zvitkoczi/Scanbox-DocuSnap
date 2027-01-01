"""Matches an AI-suggested or manually typed category name against the
existing Category table, case- and accent-insensitively, creating a new row
only when nothing matches. This lets the AI Task (see ai_task.py) pick from a
fixed set most of the time while still being free to introduce a new
category when none of the existing ones fit.
"""
import unicodedata

from sqlmodel import Session, select

from .models import Category


def _normalize(name: str) -> str:
    decomposed = unicodedata.normalize("NFKD", name.strip().casefold())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def list_category_names(session: Session) -> list[str]:
    return [c.name for c in session.exec(select(Category).order_by(Category.name)).all()]


def resolve_category(session: Session, raw_name: str) -> str:
    name = raw_name.strip() or "egyéb"
    target = _normalize(name)
    for category in session.exec(select(Category)).all():
        if _normalize(category.name) == target:
            return category.name
    session.add(Category(name=name))
    session.commit()
    return name
