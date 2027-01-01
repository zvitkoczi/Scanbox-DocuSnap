import pytest

from app import ai_task


@pytest.mark.asyncio
async def test_analyze_document_happy_path(fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "számla",
                "summary_short": "Áramszámla novemberre",
                "summary_long": "Részletes szöveg...",
                "action_required": "true",
                "action_note": "Fizetendő 2026-01-15-ig",
                "due_date": "2026-01-15",
            }
        },
    )

    result = await ai_task.analyze_document(
        fake_ha_client,
        "ai_task.gemini",
        "media-source://media_source/local/documenthandling/images/documents/x.jpg",
        ["számla", "reklám"],
    )

    assert result["category"] == "számla"
    assert result["action_required"] is True
    assert result["due_date"] == "2026-01-15"

    domain, service, data = fake_ha_client.service_calls[0]
    assert (domain, service) == ("ai_task", "generate_data")
    assert data["entity_id"] == "ai_task.gemini"
    assert data["attachments"][0]["media_content_type"] == "image/jpeg"
    assert "category" in data["structure"]
    assert "számla" in data["structure"]["category"]["description"]


@pytest.mark.asyncio
async def test_analyze_document_defaults_when_fields_missing(fake_ha_client):
    fake_ha_client.queue_response("ai_task.generate_data", {"data": {}})

    result = await ai_task.analyze_document(fake_ha_client, "ai_task.x", "media-source://x.jpg", [])

    assert result["category"] == "egyéb"
    assert result["action_required"] is False
    assert result["due_date"] is None


@pytest.mark.asyncio
async def test_analyze_meter_happy_path(fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"meter_type": "GAS", "value": 1234.5, "unit": "m3", "confidence": 0.9}},
    )

    result = await ai_task.analyze_meter(fake_ha_client, "ai_task.local_vlm", "media-source://x.jpg")

    assert result["meter_type"] == "gas"
    assert result["value"] == 1234.5
    assert result["unit"] == "m3"


@pytest.mark.asyncio
async def test_analyze_meter_rejects_unknown_type(fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"meter_type": "unknown_thing", "value": 1, "unit": "x"}},
    )

    with pytest.raises(ai_task.AIAnalysisError):
        await ai_task.analyze_meter(fake_ha_client, "ai_task.local_vlm", "media-source://x.jpg")
