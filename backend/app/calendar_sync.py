"""Creates Home Assistant calendar events for document action items.

Live-verified (2026-12-30) against a real Home Assistant instance, HA
Developer Tools -> Actions, with the actual `calendar.create_event` /
`calendar.get_events` actions on a Local Calendar entity:

- `end_date` is EXCLUSIVE: a one-day all-day event needs
  `end_date = start_date + 1 day`. Passing the same date for both is
  rejected ("Expected minimum event duration of 0:00:01").
- `calendar.create_event` returns no response data at all (no uid/event_id).
- `calendar.get_events` likewise never includes a uid in its event dicts.
- There is no `calendar.delete_event` action in this Home Assistant version
  (confirmed via the action picker: "No matching actions found").

So there is currently no supported way to look up or delete a specific
event we created through the service-call API. Calendar sync is therefore
one-way (create only): marking a document's action as done in the app does
not remove the calendar event. This is an acceptable, honestly-documented
limitation rather than code that would silently fail.
"""
import logging
from datetime import date, timedelta
from typing import Optional

from .config import get_settings
from .ha_client import HAClient

logger = logging.getLogger(__name__)

DEFAULT_REMINDER_OFFSET_DAYS = 3


def build_document_deep_link(document_id: str) -> str:
    settings = get_settings()
    return f"{settings.app_base_url.rstrip('/')}/#/documents/{document_id}"


async def create_action_event(
    client: HAClient,
    document_id: str,
    category: str,
    summary_short: str,
    action_note: Optional[str],
    due_date: Optional[date],
) -> bool:
    """Creates the calendar event. Returns whether it succeeded (best-effort:
    failures are logged, never raised, so this can't block the rest of the
    document-upload flow)."""
    settings = get_settings()
    start = due_date or (date.today() + timedelta(days=DEFAULT_REMINDER_OFFSET_DAYS))
    end = start + timedelta(days=1)  # end_date is exclusive, see module docstring
    deep_link = build_document_deep_link(document_id)

    description_parts = [action_note or "", f"Dokumentum: {deep_link}"]
    description = "\n\n".join(p for p in description_parts if p)

    try:
        await client.call_service(
            "calendar",
            "create_event",
            {
                "entity_id": settings.calendar_entity,
                "summary": f"{category}: {summary_short}",
                "description": description,
                "start_date": start.isoformat(),
                "end_date": end.isoformat(),
            },
        )
        return True
    except Exception:  # noqa: BLE001 - calendar sync is best-effort, never block the user
        logger.exception("Failed to create calendar event for document %s", document_id)
        return False
