import io

from PIL import Image


def _sample_jpeg():
    img = Image.new("RGB", (600, 400), color=(10, 20, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_upload_document_creates_record_and_calendar_event(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "számla",
                "summary_short": "Áramszámla",
                "summary_long": "Részletes...",
                "action_required": "true",
                "action_note": "Fizetendő",
                "due_date": "2026-01-20",
            }
        },
    )
    fake_ha_client.queue_response("calendar.create_event", None)

    resp = client.post(
        "/api/documents/upload",
        files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")},
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["category"] == "számla"
    assert body["action_required"] is True
    assert body["calendar_event_created"] is True
    assert body["due_date"] == "2026-01-20"

    calls = [(d, s) for d, s, _ in fake_ha_client.service_calls]
    assert ("ai_task", "generate_data") in calls
    assert ("calendar", "create_event") in calls


def test_list_and_get_document(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "reklám",
                "summary_short": "Szórólap",
                "summary_long": "...",
                "action_required": "false",
            }
        },
    )

    create_resp = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    )
    doc_id = create_resp.json()["id"]

    list_resp = client.get("/api/documents")
    assert list_resp.status_code == 200
    assert any(d["id"] == doc_id for d in list_resp.json())

    get_resp = client.get(f"/api/documents/{doc_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["category"] == "reklám"

    missing_resp = client.get("/api/documents/does-not-exist")
    assert missing_resp.status_code == 404

    image_resp = client.get(f"/api/documents/{doc_id}/image")
    assert image_resp.status_code == 200
    assert image_resp.headers["content-type"] == "image/jpeg"

    thumb_resp = client.get(f"/api/documents/{doc_id}/thumbnail")
    assert thumb_resp.status_code == 200


def test_archiving_hides_document_from_default_list(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "reklám",
                "summary_short": "x",
                "summary_long": "y",
                "action_required": "false",
            }
        },
    )
    doc_id = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    ).json()["id"]

    patch_resp = client.patch(f"/api/documents/{doc_id}", params={"archived": True})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["archived"] is True

    default_list = client.get("/api/documents").json()
    assert all(d["id"] != doc_id for d in default_list)

    full_list = client.get("/api/documents", params={"include_archived": True}).json()
    assert any(d["id"] == doc_id for d in full_list)

    unarchive_resp = client.patch(f"/api/documents/{doc_id}", params={"archived": False})
    assert unarchive_resp.json()["archived"] is False
    assert any(d["id"] == doc_id for d in client.get("/api/documents").json())


def test_delete_document_removes_record_and_files(client, fake_ha_client):
    import os

    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "reklám",
                "summary_short": "x",
                "summary_long": "y",
                "action_required": "false",
            }
        },
    )
    body = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    ).json()
    doc_id = body["id"]
    image_path = body["image_path"]

    assert os.path.exists(image_path)

    delete_resp = client.delete(f"/api/documents/{doc_id}")
    assert delete_resp.status_code == 204

    assert client.get(f"/api/documents/{doc_id}").status_code == 404
    assert not os.path.exists(image_path)

    missing_resp = client.delete(f"/api/documents/{doc_id}")
    assert missing_resp.status_code == 404


def test_marking_action_done_does_not_touch_calendar(client, fake_ha_client):
    # Home Assistant exposes no calendar.delete_event action (verified live),
    # so marking a document done must NOT attempt to call one - it should
    # just flip the local flag and leave the calendar event alone.
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "számla",
                "summary_short": "x",
                "summary_long": "y",
                "action_required": "true",
            }
        },
    )
    fake_ha_client.queue_response("calendar.create_event", None)

    doc_id = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    ).json()["id"]

    patch_resp = client.patch(f"/api/documents/{doc_id}", params={"action_done": True})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["action_done"] is True
    assert patch_resp.json()["calendar_event_created"] is True

    calls = [(d, s) for d, s, _data in fake_ha_client.service_calls]
    assert ("calendar", "delete_event") not in calls
