import io

from PIL import Image


def _sample_jpeg():
    img = Image.new("RGB", (600, 400), color=(5, 5, 5))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)
    return buf


def test_upload_meter_photo_pushes_sensor_state(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"meter_type": "electricity", "value": 4821.3, "unit": "kWh", "confidence": 0.95}},
    )

    resp = client.post(
        "/api/meters/upload", files={"file": ("meter.jpg", _sample_jpeg(), "image/jpeg")}
    )

    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["meter_type"] == "electricity"
    assert body["value"] == 4821.3
    assert body["ha_entity_id"] == "sensor.villanyora_allas"

    assert "sensor.villanyora_allas" in fake_ha_client.states
    assert fake_ha_client.states["sensor.villanyora_allas"]["state"] == "4821.3"

    image_resp = client.get(f"/api/meters/{body['id']}/image")
    assert image_resp.status_code == 200


def test_list_meter_readings_filters_by_type(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"meter_type": "gas", "value": 10, "unit": "m3"}},
    )
    client.post("/api/meters/upload", files={"file": ("m.jpg", _sample_jpeg(), "image/jpeg")})

    resp = client.get("/api/meters", params={"meter_type": "gas"})
    assert resp.status_code == 200
    assert all(r["meter_type"] == "gas" for r in resp.json())

    resp_empty = client.get("/api/meters", params={"meter_type": "water"})
    assert resp_empty.json() == []


def test_correct_meter_reading(client, fake_ha_client):
    fake_ha_client.queue_response(
        "ai_task.generate_data",
        {"data": {"meter_type": "water", "value": 100, "unit": "m3"}},
    )
    reading_id = client.post(
        "/api/meters/upload", files={"file": ("m.jpg", _sample_jpeg(), "image/jpeg")}
    ).json()["id"]

    resp = client.patch(f"/api/meters/{reading_id}", params={"value": 101.5})
    assert resp.status_code == 200
    assert resp.json()["value"] == 101.5
    assert resp.json()["corrected_manually"] is True
