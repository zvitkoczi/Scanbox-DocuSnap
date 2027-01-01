from datetime import date as date_type
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlmodel import Session, select

from .. import ai_task, calendar_sync, categories, storage
from ..config import get_settings
from ..db import get_session
from ..deps import get_ha_client
from ..ha_client import HAClient
from ..models import Document

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("/upload")
async def upload_document(
    file: UploadFile,
    session: Session = Depends(get_session),
    ha_client: HAClient = Depends(get_ha_client),
) -> Document:
    settings = get_settings()
    if not settings.ai_task_entity_document:
        raise HTTPException(500, "AI_TASK_ENTITY_DOCUMENT is not configured")

    image_path, thumbnail_path, media_ref = storage.save_image(file.file, subfolder="documents")

    category_names = categories.list_category_names(session)
    try:
        result = await ai_task.analyze_document(
            ha_client, settings.ai_task_entity_document, media_ref, category_names
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(502, f"AI analysis failed: {exc}") from exc

    due_date: Optional[date_type] = None
    if result.get("due_date"):
        try:
            due_date = date_type.fromisoformat(result["due_date"])
        except ValueError:
            due_date = None

    document = Document(
        image_path=str(image_path),
        thumbnail_path=str(thumbnail_path),
        category=categories.resolve_category(session, result["category"]),
        summary_short=result["summary_short"],
        summary_long=result["summary_long"],
        action_required=result["action_required"],
        action_note=result["action_note"],
        due_date=due_date,
        ai_backend_used=settings.ai_task_entity_document,
        ai_raw_response=str(result.get("raw_response")),
    )

    if document.action_required:
        document.calendar_event_created = await calendar_sync.create_action_event(
            ha_client,
            document_id=document.id,
            category=document.category,
            summary_short=document.summary_short,
            action_note=document.action_note,
            due_date=document.due_date,
        )

    session.add(document)
    session.commit()
    session.refresh(document)
    return document


@router.get("")
def list_documents(
    category: Optional[str] = None,
    action_pending: Optional[bool] = None,
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> list[Document]:
    query = select(Document).order_by(Document.created_at.desc())
    if not include_archived:
        query = query.where(Document.archived == False)  # noqa: E712
    if category:
        query = query.where(Document.category == category)
    if action_pending is True:
        query = query.where(Document.action_required == True, Document.action_done == False)  # noqa: E712
    return session.exec(query).all()


@router.get("/{document_id}")
def get_document(document_id: str, session: Session = Depends(get_session)) -> Document:
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    return document


@router.get("/{document_id}/image")
def get_document_image(document_id: str, session: Session = Depends(get_session)) -> FileResponse:
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    return FileResponse(document.image_path)


@router.get("/{document_id}/thumbnail")
def get_document_thumbnail(document_id: str, session: Session = Depends(get_session)) -> FileResponse:
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    return FileResponse(document.thumbnail_path)


@router.patch("/{document_id}")
async def update_document(
    document_id: str,
    action_done: Optional[bool] = None,
    archived: Optional[bool] = None,
    category: Optional[str] = None,
    session: Session = Depends(get_session),
) -> Document:
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found")

    if action_done is not None:
        document.action_done = action_done
        # Note: Home Assistant exposes no calendar.delete_event action (verified
        # live, see calendar_sync.py docstring), so the calendar event created
        # for this document is NOT removed here - it's a one-way sync.

    if archived is not None:
        document.archived = archived

    if category is not None:
        document.category = categories.resolve_category(session, category)

    session.add(document)
    session.commit()
    session.refresh(document)
    return document


@router.delete("/{document_id}", status_code=204)
def delete_document(document_id: str, session: Session = Depends(get_session)) -> None:
    document = session.get(Document, document_id)
    if not document:
        raise HTTPException(404, "Document not found")
    storage.delete_files(document.image_path, document.thumbnail_path)
    session.delete(document)
    session.commit()
