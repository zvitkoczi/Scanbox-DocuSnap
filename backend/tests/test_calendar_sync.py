from datetime import date, timedelta

import pytest

from app import calendar_sync


@pytest.mark.asyncio
async def test_create_action_event_uses_due_date_and_deep_link(fake_ha_client):
    fake_ha_client.queue_response("calendar.create_event", None)

    ok = await calendar_sync.create_action_event(
        fake_ha_client,
        document_id="doc-1",
        category="számla",
        summary_short="Áramszámla",
        action_note="Fizetendő",
        due_date=date(2026, 1, 15),
    )

    assert ok is True
    domain, service, data = fake_ha_client.service_calls[0]
    assert (domain, service) == ("calendar", "create_event")
    assert data["start_date"] == "2026-01-15"
    # end_date must be exclusive (start + 1 day), confirmed live against HA:
    # a same-day start/end is rejected ("Expected minimum event duration").
    assert data["end_date"] == "2026-01-16"
    assert "doc-1" in data["description"]
    assert data["summary"] == "számla: Áramszámla"


@pytest.mark.asyncio
async def test_create_action_event_falls_back_to_default_offset(fake_ha_client):
    fake_ha_client.queue_response("calendar.create_event", None)

    await calendar_sync.create_action_event(
        fake_ha_client,
        document_id="doc-2",
        category="levél",
        summary_short="valami",
        action_note=None,
        due_date=None,
    )

    _domain, _service, data = fake_ha_client.service_calls[0]
    expected_start = date.today() + timedelta(days=calendar_sync.DEFAULT_REMINDER_OFFSET_DAYS)
    assert data["start_date"] == expected_start.isoformat()
    assert data["end_date"] == (expected_start + timedelta(days=1)).isoformat()


@pytest.mark.asyncio
async def test_create_action_event_is_best_effort_on_failure(fake_ha_client):
    async def _boom(*args, **kwargs):
        raise RuntimeError("HA unreachable")

    fake_ha_client.call_service = _boom  # type: ignore[assignment]

    ok = await calendar_sync.create_action_event(
        fake_ha_client,
        document_id="doc-3",
        category="x",
        summary_short="y",
        action_note=None,
        due_date=None,
    )
    assert ok is False
