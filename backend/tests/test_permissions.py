import pytest

from tests.conftest import API, submit


@pytest.mark.parametrize("method,path", [
    ("get", "/users"),
    ("get", "/admin/audit-logs"),
    ("get", "/admin/config"),
    ("get", "/admin/roles"),
    ("get", "/models"),
    ("get", "/analytics/overview"),
    ("get", "/analytics/system"),
    ("get", "/maintenance/tasks"),
    ("get", "/maintenance/teams"),
    ("get", "/reports/export.csv"),
])
def test_citizen_forbidden(client, citizen, method, path):
    r = getattr(client, method)(f"{API}{path}", headers=citizen)
    assert r.status_code == 403, (path, r.text)
    assert r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("path", ["/users", "/admin/audit-logs", "/admin/config", "/models", "/analytics/system"])
def test_dept_admin_cannot_use_super_admin_endpoints(client, admin_a, path):
    assert client.get(f"{API}{path}", headers=admin_a).status_code == 403


def test_super_admin_has_access(client, superadmin):
    for path in ["/users", "/admin/audit-logs", "/admin/config", "/models", "/analytics/system", "/admin/roles"]:
        assert client.get(f"{API}{path}", headers=superadmin).status_code == 200, path


def test_citizen_sees_only_own_reports(client, citizen, citizen2):
    mine = submit(client, citizen)
    other = submit(client, citizen2)
    ids = [r["id"] for r in client.get(f"{API}/reports", headers=citizen).json()["items"]]
    assert mine["id"] in ids and other["id"] not in ids
    assert client.get(f"{API}/reports/{other['id']}", headers=citizen).status_code == 404


def test_department_scoping(client, citizen, admin_a, admin_b):
    rep = submit(client, citizen)  # Bengaluru → routed to department A
    assert client.get(f"{API}/reports/{rep['id']}", headers=admin_a).status_code == 200
    assert client.get(f"{API}/reports/{rep['id']}", headers=admin_b).status_code == 404
    r = client.post(f"{API}/reports/{rep['id']}/status", headers=admin_b, json={"status": "verified"})
    assert r.status_code == 403
    listed_b = client.get(f"{API}/reports", headers=admin_b).json()
    assert listed_b["total"] == 0


def test_citizen_cannot_change_status(client, citizen):
    rep = submit(client, citizen)
    r = client.post(f"{API}/reports/{rep['id']}/status", headers=citizen, json={"status": "verified"})
    assert r.status_code == 403


def test_super_admin_cannot_lock_self_out(client, superadmin):
    me = client.get(f"{API}/auth/me", headers=superadmin).json()
    r = client.patch(f"{API}/users/{me['id']}", headers=superadmin, json={"is_active": False})
    assert r.status_code == 400


def test_role_permission_change_takes_effect(client, superadmin, citizen):
    roles = {r["name"]: r for r in client.get(f"{API}/admin/roles", headers=superadmin).json()}
    cit = roles["citizen"]
    r = client.put(f"{API}/admin/roles/{cit['id']}/permissions", headers=superadmin,
                   json={"permissions": ["reports:read_own"]})
    assert r.status_code == 200
    files = [("files", ("a.jpg", b"\xff\xd8\xff" + b"0" * 10, "image/jpeg"))]
    denied = client.post(f"{API}/reports", headers=citizen, files=files, data={"latitude": "1", "longitude": "1"})
    assert denied.status_code == 403
    assert client.put(f"{API}/admin/roles/{roles['super_admin']['id']}/permissions", headers=superadmin,
                      json={"permissions": []}).status_code == 400
