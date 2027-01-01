"""Database models (SQLModel = SQLAlchemy + Pydantic in one class)."""
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlmodel import Field, SQLModel


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Document(SQLModel, table=True):
    id: str = Field(default_factory=_uuid, primary_key=True)
    created_at: datetime = Field(default_factory=_now)

    image_path: str
    thumbnail_path: str

    category: str
    summary_short: str
    summary_long: str
    raw_extracted_text: Optional[str] = None

    action_required: bool = False
    action_note: Optional[str] = None
    action_done: bool = False
    due_date: Optional[date] = None
    calendar_event_created: bool = False
    archived: bool = False

    ai_backend_used: Optional[str] = None
    ai_raw_response: Optional[str] = None


class Category(SQLModel, table=True):
    id: str = Field(default_factory=_uuid, primary_key=True)
    name: str = Field(unique=True, index=True)
    created_at: datetime = Field(default_factory=_now)


class MeterType:
    ELECTRICITY = "electricity"
    GAS = "gas"
    WATER = "water"


class MeterReading(SQLModel, table=True):
    id: str = Field(default_factory=_uuid, primary_key=True)
    created_at: datetime = Field(default_factory=_now)

    image_path: str
    meter_type: str  # electricity / gas / water
    value: float
    unit: str

    confidence: Optional[float] = None
    ha_entity_id: Optional[str] = None
    corrected_manually: bool = False

    ai_backend_used: Optional[str] = None
    ai_raw_response: Optional[str] = None
