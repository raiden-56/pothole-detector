import io
import zipfile

from tests.conftest import API, submit


def test_city_department_crud(client, superadmin):
    c = client.post(f"{API}/admin/cities", headers=superadmin,
                    json={"name": "Mysuru", "center_lat": 12.2958, "center_lon": 76.6394, "radius_km": 20})
    assert c.status_code == 201
    cid = c.json()["id"]
    d = client.post(f"{API}/admin/departments", headers=superadmin, json={"name": "Mysuru Roads", "city_id": cid})
    assert d.status_code == 201
    bad = client.post(f"{API}/admin/departments", headers=superadmin, json={"name": "Ghost", "city_id": 99999})
    assert bad.status_code == 400
    upd = client.put(f"{API}/admin/cities/{cid}", headers=superadmin,
                     json={"name": "Mysuru", "center_lat": 12.3, "center_lon": 76.64, "radius_km": 25})
    assert upd.json()["radius_km"] == 25
    invalid = client.post(f"{API}/admin/cities", headers=superadmin,
                          json={"name": "X", "center_lat": 200, "center_lon": 0})
    assert invalid.status_code == 422


def test_create_admin_user_requires_department(client, superadmin, org):
    r = client.post(f"{API}/users", headers=superadmin, json={"email": "x@y.com", "password": "Passw0rd!",
                                                              "full_name": "X Y", "role": "dept_admin"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "department_required"
    ok = client.post(f"{API}/users", headers=superadmin,
                     json={"email": "x@y.com", "password": "Passw0rd!", "full_name": "X Y", "role": "dept_admin",
                           "department_id": org["dept_a"]})
    assert ok.status_code == 201 and ok.json()["city_id"] == org["city_id"]


def test_categories(client, superadmin, citizen):
    cats = client.get(f"{API}/admin/categories").json()
    assert {c["code"] for c in cats} == {"pothole", "alligator_crack", "longitudinal_crack", "transverse_crack",
                                         "surface_deterioration", "damaged_patch"}
    r = client.post(f"{API}/admin/categories", headers=superadmin,
                    json={"code": "edge_break", "name": "Edge break", "severity_weight": 0.6})
    assert r.status_code == 201
    assert client.post(f"{API}/admin/categories", headers=citizen,
                       json={"code": "x_y", "name": "XY"}).status_code == 403
    pothole = next(c for c in cats if c["code"] == "pothole")
    immut = client.put(f"{API}/admin/categories/{pothole['id']}", headers=superadmin,
                       json={**pothole, "code": "renamed"})
    assert immut.status_code == 400


def test_config_validation_and_effect(client, superadmin, citizen, admin_a):
    bad = client.put(f"{API}/admin/config/severity", headers=superadmin,
                     json={"value": {"thresholds": {"critical": 10, "high": 50, "medium": 30}}})
    assert bad.status_code == 400
    unknown = client.put(f"{API}/admin/config/whatever", headers=superadmin, json={"value": {}})
    assert unknown.status_code == 400
    ok = client.put(f"{API}/admin/config/severity", headers=superadmin,
                    json={"value": {"thresholds": {"critical": 99.5, "high": 99, "medium": 98}}})
    assert ok.status_code == 200 and ok.json()["value"]["min_confidence"] == 0.25  # merged with defaults
    rep = submit(client, citizen)
    assert client.get(f"{API}/reports/{rep['id']}", headers=admin_a).json()["severity"] == "low"


def test_audit_log_records_admin_actions(client, superadmin):
    client.post(f"{API}/admin/cities", headers=superadmin,
                json={"name": "Audit City", "center_lat": 10, "center_lon": 76})
    logs = client.get(f"{API}/admin/audit-logs", headers=superadmin, params={"action": "city."}).json()
    assert logs["total"] == 1 and logs["items"][0]["details"]["name"] == "Audit City"
    logins = client.get(f"{API}/admin/audit-logs", headers=superadmin, params={"action": "auth.login"}).json()
    assert logins["total"] >= 1


def test_model_registry_and_evaluations(client, superadmin, fake_ai):
    r = client.post(f"{API}/models", headers=superadmin,
                    json={"name": "smartroad-yolo", "version": "test", "architecture": "yolov8s",
                          "classes": ["pothole", "longitudinal_crack"]})
    assert r.status_code == 201
    mid = r.json()["id"]
    assert client.post(f"{API}/models", headers=superadmin,
                       json={"name": "smartroad-yolo", "version": "test"}).status_code == 409
    ev = client.post(f"{API}/models/{mid}/evaluations", headers=superadmin,
                     json={"dataset": "RDD2022-India test", "precision": 0.61, "recall": 0.55, "map50": 0.58,
                           "map50_95": 0.29, "num_images": 400, "per_class": {"pothole": {"ap50": 0.7}}})
    assert ev.status_code == 201
    bad = client.post(f"{API}/models/{mid}/evaluations", headers=superadmin,
                      json={"dataset": "x1", "precision": 1.5, "recall": 0, "map50": 0, "map50_95": 0})
    assert bad.status_code == 422
    assert client.post(f"{API}/models/{mid}/activate", headers=superadmin).status_code == 200
    status = client.get(f"{API}/models/ai-service", headers=superadmin).json()
    assert status["reachable"] and status["matches_registry"] is True
    listed = client.get(f"{API}/models", headers=superadmin).json()
    assert listed[0]["is_active"] and listed[0]["evaluations"][0]["map50"] == 0.58


def test_training_export_contains_only_verified(client, superadmin, citizen, admin_a):
    rep = submit(client, citizen)
    detail = client.get(f"{API}/reports/{rep['id']}", headers=admin_a).json()
    d1, d2 = detail["detections"]
    client.post(f"{API}/reports/{rep['id']}/detections/{d1['id']}/verify", headers=admin_a, json={"verified": True})
    client.post(f"{API}/reports/{rep['id']}/detections/{d2['id']}/verify", headers=admin_a, json={"verified": False})
    r = client.get(f"{API}/models/training-export", headers=superadmin)
    assert r.status_code == 200
    zf = zipfile.ZipFile(io.BytesIO(r.content))
    names = zf.namelist()
    labels = [n for n in names if n.startswith("labels/")]
    assert len(labels) == 1 and any(n.startswith("images/") for n in names) and "data.yaml" in names
    lines = zf.read(labels[0]).decode().strip().splitlines()
    assert len(lines) == 1
    cls, cx, cy, w, h = lines[0].split()
    assert 0 < float(cx) < 1 and 0 < float(w) <= 1


def test_health_and_metrics(client):
    assert client.get("/health/live").json()["status"] == "ok"
    ready = client.get("/health/ready").json()
    assert ready["checks"]["database"] == "ok"
    client.get(f"{API}/admin/categories")
    assert "smartroad_http_requests_total" in client.get("/metrics").text


def test_openapi_and_structured_404(client):
    spec = client.get(f"{API}/openapi.json").json()
    assert "/api/v1/reports" in spec["paths"]
    r = client.get(f"{API}/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found" and r.json()["request_id"]
