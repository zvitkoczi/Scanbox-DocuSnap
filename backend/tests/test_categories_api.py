import io

from PIL import Image


def _sample_jpeg():
    img = Image.new("RGB", (600, 400), color=(10, 20, 30))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_upload_with_new_category_adds_it_to_the_list(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "albérleti szerződés",
                "summary_short": "x",
                "summary_long": "y",
                "action_required": "false",
            }
        },
    )

    resp = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["category"] == "albérleti szerződés"

    names = [c["name"] for c in client.get("/api/categories").json()]
    assert "albérleti szerződés" in names


def test_upload_matches_existing_category_case_and_accent_insensitively(client, fake_ha_client):
    # Seed the canonical category by first creating a document with it.
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"category": "számla", "summary_short": "a", "summary_long": "b", "action_required": "false"}},
    )
    client.post("/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")})

    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {
            "data": {
                "category": "Szamla",  # no accent, different case from "számla"
                "summary_short": "x",
                "summary_long": "y",
                "action_required": "false",
            }
        },
    )
    resp = client.post(
        "/api/documents/upload", files={"file": ("doc2.jpg", _sample_jpeg(), "image/jpeg")}
    )
    assert resp.json()["category"] == "számla"  # matched the existing one, not a near-duplicate

    names = [c["name"] for c in client.get("/api/categories").json()]
    assert names.count("számla") == 1
    assert "Szamla" not in names


def test_manual_category_change_creates_new_category(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"category": "egyéb", "summary_short": "x", "summary_long": "y", "action_required": "false"}},
    )
    doc_id = client.post(
        "/api/documents/upload", files={"file": ("doc.jpg", _sample_jpeg(), "image/jpeg")}
    ).json()["id"]

    patch_resp = client.patch(f"/api/documents/{doc_id}", params={"category": "garancia"})
    assert patch_resp.status_code == 200
    assert patch_resp.json()["category"] == "garancia"

    names = [c["name"] for c in client.get("/api/categories").json()]
    assert "garancia" in names
