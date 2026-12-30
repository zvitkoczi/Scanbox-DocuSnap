from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from .. import ai_task, meter_sync, storage
from ..config import get_settings
from ..db import get_session
from ..deps import get_ha_client
from ..ha_client import HAClient
from ..models import MeterReading

router = APIRouter(prefix="/api/meters", tags=["meters"])


@router.post("/upload")
async def upload_meter_photo(
    file: UploadFile,
    session: Session = Depends(get_session),
    ha_client: HAClient = Depends(get_ha_client),
) -> MeterReading:
    settings = get_settings()
    if not settings.ai_task_entity_meter:
        raise HTTPException(500, "AI_TASK_ENTITY_METER is not configured")

    image_path, _thumbnail_path, media_ref = storage.save_image(file.file, subfolder="meters")

    try:
        result = await ai_task.analyze_meter(ha_client, settings.ai_task_entity_meter, media_ref)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"AI analysis failed: {exc}") from exc

    entity_id = await meter_sync.push_meter_state(
        ha_client, result["meter_type"], result["value"], result["unit"]
    )

    reading = MeterReading(
        image_path=str(image_path),
        meter_type=result["meter_type"],
        value=result["value"],
        unit=result["unit"],
        confidence=result.get("confidence"),
        ha_entity_id=entity_id,
        ai_backend_used=settings.ai_task_entity_meter,
        ai_raw_response=str(result.get("raw_response")),
    )
    session.add(reading)
    session.commit()
    session.refresh(reading)
    return reading


@router.get("")
def list_meter_readings(
    meter_type: Optional[str] = None,
    session: Session = Depends(get_session),
) -> list[MeterReading]:
    query = select(MeterReading).order_by(MeterReading.created_at.desc())
    if meter_type:
        query = query.where(MeterReading.meter_type == meter_type)
    return session.exec(query).all()


@router.get("/{reading_id}/image")
def get_meter_image(reading_id: str, session: Session = Depends(get_session)) -> FileResponse:
    reading = session.get(MeterReading, reading_id)
    if not reading:
        raise HTTPException(404, "Reading not found")
    return FileResponse(reading.image_path)


@router.patch("/{reading_id}")
def correct_meter_reading(
    reading_id: str,
    value: float,
    session: Session = Depends(get_session),
) -> MeterReading:
    reading = session.get(MeterReading, reading_id)
    if not reading:
        raise HTTPException(404, "Reading not found")
    reading.value = value
    reading.corrected_manually = True
    session.add(reading)
    session.commit()
    session.refresh(reading)
    return reading
