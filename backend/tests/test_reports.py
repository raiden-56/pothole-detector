import json

from tests.conftest import API, BLR, jpeg_bytes, submit


def test_submit_runs_ai_pipeline(client, citizen, fake_ai):
    created = submit(client, citizen, description="Big pothole near the bus stop")
    assert created["reference"].startswith("SR-")
    r = client.get(f"{API}/reports/{created['id']}", headers=citizen).json()
    assert r["status"] == "under_review"
    assert r["detection_mode"] == "model"
    assert r["model_version"] == "smartroad-yolo:test"
    codes = sorted(d["category_code"] for d in r["detections"])
    assert codes == ["longitudinal_crack", "pothole"]  # "D00" alias mapped to longitudinal_crack
    assert r["severity"] in {"critical", "high", "medium", "low"}
    assert r["severity_explanation"]["factors"][0]["category"] == "pothole"
    assert "not a physical measurement" in r["severity_explanation"]["disclaimer"]
    kinds = sorted(m["kind"] for m in r["media"])
    assert kinds == ["annotated", "image"]
    assert r["ai_summary"]["damage_count"] == 2
    assert r["ai_summary"]["generator"] == "rule_based"
    assert r["ai_summary"]["location"]["latitude"] == round(BLR[0], 6)
    statuses = [h["to_status"] for h in r["history"]]
    assert statuses == ["submitted", "ai_processing", "under_review"]
    assert r["city_id"] is not None and r["department_id"] is not None


def test_demo_mode_produces_no_fake_detections(client, citizen, fake_ai):
    fake_ai.mode = "demo"
    created = submit(client, citizen)
    r = client.get(f"{API}/reports/{created['id']}", headers=citizen).json()
    assert r["detection_mode"] == "demo"
    assert r["detections"] == []
    assert r["severity"] is None
    assert "demo" in r["ai_message"].lower()
    assert r["ai_summary"]["suggested_action"]["title"] == "Manual inspection required"
    assert r["status"] == "under_review"


def test_ai_unavailable_keeps_report_reviewable(client, citizen, fake_ai):
    fake_ai.mode = "down"
    created = submit(client, citizen)
    r = client.get(f"{API}/reports/{created['id']}", headers=citizen).json()
    assert r["detection_mode"] == "unavailable"
    assert r["status"] == "under_review"
    assert "unreachable" in r["ai_message"]


def test_location_required(client, citizen):
    files = [("files", ("a.jpg", jpeg_bytes(), "image/jpeg"))]
    r = client.post(f"{API}/reports", headers=citizen, files=files)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "location_required"


def test_exif_gps_used_when_no_browser_location(client, citizen):
    img = jpeg_bytes(exif_gps=(12.9352, 77.6245))
    created = submit(client, citizen, lat=None, images=[img])
    r = client.get(f"{API}/reports/{created['id']}", headers=citizen).json()
    assert r["location"]["source"] == "exif"
    assert abs(r["location"]["latitude"] - 12.9352) < 1e-3
    assert abs(r["location"]["longitude"] - 77.6245) < 1e-3


def test_video_report_with_gps_track(client, citizen, fake_ai):
    video = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 200
    track = json.dumps([{"t": 0, "lat": 12.9716, "lon": 77.5946}, {"t": 4, "lat": 12.9720, "lon": 77.5950}])
    r = client.post(f"{API}/reports", headers=citizen, files=[("files", ("drive.mp4", video, "video/mp4"))],
                    data={"gps_track": track})
    assert r.status_code == 201, r.text
    rep = client.get(f"{API}/reports/{r.json()['id']}", headers=citizen).json()
    assert rep["source"] == "video"
    assert rep["location"]["source"] == "video"
    det = rep["detections"][0]
    assert det["track_id"] == 1 and det["timestamp_s"] == 1.0 and det["latitude"] == 12.9717
    assert any(m["kind"] == "frame" for m in rep["media"])


def test_anonymous_report_and_tracking(client, fake_ai, org):
    files = [("files", ("a.jpg", jpeg_bytes(), "image/jpeg"))]
    r = client.post(f"{API}/reports/anonymous", files=files, data={"latitude": BLR[0], "longitude": BLR[1]})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["tracking_token"]
    t = client.get(f"{API}/reports/track/{body['reference']}", params={"token": body["tracking_token"]})
    assert t.status_code == 200 and t.json()["status"] == "under_review"
    wrong = client.get(f"{API}/reports/track/{body['reference']}", params={"token": "wrong-token-123"})
    assert wrong.status_code == 404


def test_anonymous_honeypot(client, fake_ai):
    files = [("files", ("a.jpg", jpeg_bytes(), "image/jpeg"))]
    r = client.post(f"{API}/reports/anonymous", files=files,
                    data={"latitude": 1, "longitude": 1, "website": "http://spam"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "spam_detected"


def test_anonymous_can_be_disabled(client, superadmin, fake_ai):
    assert client.put(f"{API}/admin/config/anonymous_reports", headers=superadmin,
                      json={"value": {"enabled": False}}).status_code == 200
    files = [("files", ("a.jpg", jpeg_bytes(), "image/jpeg"))]
    r = client.post(f"{API}/reports/anonymous", files=files, data={"latitude": 1, "longitude": 1})
    assert r.status_code == 403


def test_status_workflow_rules(client, citizen, admin_a):
    rep = submit(client, citizen)
    bad = client.post(f"{API}/reports/{rep['id']}/status", headers=admin_a, json={"status": "repaired"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "status_managed_by_tasks"
    no_note = client.post(f"{API}/reports/{rep['id']}/status", headers=admin_a, json={"status": "rejected"})
    assert no_note.status_code == 400 and no_note.json()["error"]["code"] == "note_required"
    ok = client.post(f"{API}/reports/{rep['id']}/status", headers=admin_a,
                     json={"status": "verified", "note": "Confirmed on site photos"})
    assert ok.status_code == 200 and ok.json()["status"] == "verified"
    hist = ok.json()["history"][-1]
    assert hist["from_status"] == "under_review" and hist["to_status"] == "verified"
    notes = client.get(f"{API}/notifications", headers=citizen).json()
    assert any("verified" in n["title"] for n in notes["items"])
    assert notes["unread"] >= 1


def test_detection_verification_recomputes_severity(client, citizen, admin_a):
    rep = submit(client, citizen)
    detail = client.get(f"{API}/reports/{rep['id']}", headers=admin_a).json()
    pothole = next(d for d in detail["detections"] if d["category_code"] == "pothole")
    before = detail["severity_score"]
    r = client.post(f"{API}/reports/{rep['id']}/detections/{pothole['id']}/verify", headers=admin_a,
                    json={"verified": False})
    assert r.status_code == 200
    after = r.json()
    assert after["severity_score"] < before
    assert after["detection_count"] == 1
    crack = next(d for d in after["detections"] if d["category_code"] == "longitudinal_crack")
    relabel = client.post(f"{API}/reports/{rep['id']}/detections/{crack['id']}/verify", headers=admin_a,
                          json={"verified": True, "category_code": "transverse_crack"})
    assert relabel.status_code == 200
    assert "transverse_crack" in relabel.json()["categories"]


def test_manual_detection(client, citizen, admin_a):
    rep = submit(client, citizen)
    detail = client.get(f"{API}/reports/{rep['id']}", headers=admin_a).json()
    image = next(m for m in detail["media"] if m["kind"] == "image")
    r = client.post(f"{API}/reports/{rep['id']}/detections", headers=admin_a,
                    json={"media_id": image["id"], "category_code": "damaged_patch", "box": [10, 10, 200, 150]})
    assert r.status_code == 201, r.text
    manual = [d for d in r.json()["detections"] if d["source"] == "manual"]
    assert manual and manual[0]["verified"] is True
    out = client.post(f"{API}/reports/{rep['id']}/detections", headers=admin_a,
                      json={"media_id": image["id"], "category_code": "pothole", "box": [10, 10, 9999, 150]})
    assert out.status_code == 400


def test_list_filters_and_export(client, citizen, admin_a, fake_ai):
    submit(client, citizen)
    fake_ai.mode = "demo"
    submit(client, citizen, lat=12.99, lon=77.60)
    all_ = client.get(f"{API}/reports", headers=admin_a).json()
    assert all_["total"] == 2
    potholes = client.get(f"{API}/reports", headers=admin_a, params={"category": "pothole"}).json()
    assert potholes["total"] == 1
    demo = client.get(f"{API}/reports", headers=admin_a, params={"detection_mode": "demo"}).json()
    assert demo["total"] == 1
    bbox = client.get(f"{API}/reports", headers=admin_a, params={"bbox": "77.59,12.98,77.61,13.0"}).json()
    assert bbox["total"] == 1
    csv = client.get(f"{API}/reports/export.csv", headers=admin_a)
    assert csv.status_code == 200 and csv.text.count("\n") == 3
    gj = client.get(f"{API}/reports/export.geojson", headers=admin_a).json()
    assert len(gj["features"]) == 2


def test_reprocess(client, citizen, admin_a, fake_ai):
    fake_ai.mode = "demo"
    rep = submit(client, citizen)
    fake_ai.mode = "model"
    r = client.post(f"{API}/reports/{rep['id']}/reprocess", headers=admin_a)
    assert r.status_code == 200
    detail = client.get(f"{API}/reports/{rep['id']}", headers=admin_a).json()
    assert detail["detection_mode"] == "model" and len(detail["detections"]) == 2
