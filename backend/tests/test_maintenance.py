from tests.conftest import API, jpeg_bytes, submit, verify_report


def _task(client, headers, report_id, team_id, **extra):
    r = client.post(f"{API}/maintenance/tasks", headers=headers,
                    json={"report_id": report_id, "team_id": team_id, "priority": "high",
                          "due_date": "2030-01-01T00:00:00Z", **extra})
    return r


def test_cannot_assign_unverified_report(client, citizen, admin_a, org):
    rep = submit(client, citizen)
    r = _task(client, admin_a, rep["id"], org["team_id"])
    assert r.status_code == 400 and r.json()["error"]["code"] == "report_not_verified"


def test_full_maintenance_workflow(client, citizen, admin_a, org):
    rep = submit(client, citizen)
    verify_report(client, admin_a, rep["id"])

    created = _task(client, admin_a, rep["id"], org["team_id"])
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["status"] == "pending" and task["report_status"] == "assigned"
    assert _task(client, admin_a, rep["id"], org["team_id"]).status_code == 409  # one active task

    before = client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a,
                         data={"kind": "before", "note": "Site inspected", "status": "in_progress"},
                         files={"file": ("before.jpg", jpeg_bytes(), "image/jpeg")})
    assert before.status_code == 201, before.text
    assert before.json()["status"] == "in_progress"
    assert before.json()["report_status"] == "in_progress"

    done = client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a,
                       data={"kind": "progress", "note": "Patched", "status": "completed"})
    assert done.json()["status"] == "completed"

    no_photo = client.post(f"{API}/maintenance/tasks/{task['id']}/verify", headers=admin_a, json={"approved": True})
    assert no_photo.status_code == 400 and no_photo.json()["error"]["code"] == "after_photo_required"

    after = client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a,
                        data={"kind": "after", "note": "After photo"},
                        files={"file": ("after.jpg", jpeg_bytes((60, 60, 60)), "image/jpeg")})
    assert after.status_code == 201 and len(after.json()["after_images"]) == 1

    verified = client.post(f"{API}/maintenance/tasks/{task['id']}/verify", headers=admin_a,
                           json={"approved": True, "note": "Looks good"})
    assert verified.status_code == 200, verified.text
    assert verified.json()["status"] == "verified"
    assert verified.json()["report_status"] == "repaired"

    report = client.get(f"{API}/reports/{rep['id']}", headers=citizen).json()
    assert report["status"] == "repaired"
    chain = [h["to_status"] for h in report["history"]]
    assert chain[-4:] == ["verified", "assigned", "in_progress", "repaired"]
    titles = [n["title"] for n in client.get(f"{API}/notifications", headers=citizen).json()["items"]]
    assert any("repaired" in t for t in titles)

    closed = client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a, data={"note": "late"})
    assert closed.status_code == 400


def test_repair_rejection_reopens_task(client, citizen, admin_a, org):
    rep = submit(client, citizen)
    verify_report(client, admin_a, rep["id"])
    task = _task(client, admin_a, rep["id"], org["team_id"]).json()
    for status in ("in_progress", "completed"):
        client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a, data={"status": status})
    r = client.post(f"{API}/maintenance/tasks/{task['id']}/verify", headers=admin_a,
                    json={"approved": False, "note": "Patch already cracking"})
    assert r.status_code == 200
    assert r.json()["status"] == "in_progress" and r.json()["report_status"] == "in_progress"


def test_cancel_returns_report_to_verified(client, citizen, admin_a, org):
    rep = submit(client, citizen)
    verify_report(client, admin_a, rep["id"])
    task = _task(client, admin_a, rep["id"], org["team_id"]).json()
    r = client.post(f"{API}/maintenance/tasks/{task['id']}/updates", headers=admin_a,
                    data={"status": "cancelled", "note": "Duplicate work order"})
    assert r.status_code == 201
    assert r.json()["report_status"] == "verified"


def test_teams_crud_and_scope(client, admin_a, admin_b, org):
    r = client.post(f"{API}/maintenance/teams", headers=admin_a,
                    json={"name": "Crack sealing crew", "members": [{"name": "Arjun"}, {"name": "Meera"}]})
    assert r.status_code == 201
    team = r.json()
    assert len(team["members"]) == 2 and team["department_id"] == org["dept_a"]
    names_b = [t["name"] for t in client.get(f"{API}/maintenance/teams", headers=admin_b).json()]
    assert "Crack sealing crew" not in names_b
    upd = client.put(f"{API}/maintenance/teams/{team['id']}", headers=admin_b, json={"name": "hijack"})
    assert upd.status_code == 404


def test_task_list_filters(client, citizen, admin_a, admin_b, org):
    rep = submit(client, citizen)
    verify_report(client, admin_a, rep["id"])
    _task(client, admin_a, rep["id"], org["team_id"], due_date="2000-01-01T00:00:00Z")
    listed = client.get(f"{API}/maintenance/tasks", headers=admin_a, params={"overdue": True}).json()
    assert listed["total"] == 1 and listed["items"][0]["is_overdue"] is True
    assert client.get(f"{API}/maintenance/tasks", headers=admin_b).json()["total"] == 0
