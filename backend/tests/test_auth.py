from app.core.security import create_refresh_token
from tests.conftest import API, login


def test_register_and_me(client):
    r = client.post(f"{API}/auth/register", json={"email": "New@Example.com", "password": "abcdef12",
                                                  "full_name": "New Person"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["user"]["role"] == "citizen"
    assert body["user"]["email"] == "new@example.com"
    assert "reports:create" in body["user"]["permissions"]
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200 and me.json()["full_name"] == "New Person"


def test_register_rejects_weak_password_and_duplicate(client):
    weak = client.post(f"{API}/auth/register", json={"email": "a@b.com", "password": "short", "full_name": "AB"})
    assert weak.status_code == 422
    assert weak.json()["error"]["code"] == "validation_error"
    ok = {"email": "dup@b.com", "password": "abcdef12", "full_name": "Dup"}
    assert client.post(f"{API}/auth/register", json=ok).status_code == 201
    again = client.post(f"{API}/auth/register", json=ok)
    assert again.status_code == 409 and again.json()["error"]["code"] == "email_taken"


def test_login_wrong_password(client, org):
    r = client.post(f"{API}/auth/login", json={"email": "citizen@test.local", "password": "nope12345"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"


def test_requires_token(client):
    r = client.get(f"{API}/auth/me")
    assert r.status_code == 401
    bad = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"})
    assert bad.status_code == 401


def test_refresh_token_cannot_be_used_as_access(client, org):
    headers = login(client, "citizen@test.local", "CitizenPass123")
    me = client.get(f"{API}/auth/me", headers=headers).json()
    refresh = create_refresh_token(me["id"])
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {refresh}"}).status_code == 401
    r = client.post(f"{API}/auth/refresh", json={"refresh_token": refresh})
    assert r.status_code == 200 and r.json()["access_token"]


def test_oauth2_token_endpoint(client, org):
    r = client.post(f"{API}/auth/token", data={"username": "citizen@test.local", "password": "CitizenPass123"})
    assert r.status_code == 200


def test_change_password(client, citizen):
    r = client.post(f"{API}/auth/change-password", headers=citizen,
                    json={"current_password": "CitizenPass123", "new_password": "BrandNew999"})
    assert r.status_code == 200
    login(client, "citizen@test.local", "BrandNew999")


def test_disabled_user_cannot_login_or_use_token(client, superadmin, citizen):
    users = client.get(f"{API}/users?q=citizen@test.local", headers=superadmin).json()["items"]
    uid = users[0]["id"]
    assert client.patch(f"{API}/users/{uid}", headers=superadmin, json={"is_active": False}).status_code == 200
    assert client.get(f"{API}/auth/me", headers=citizen).status_code == 401
    r = client.post(f"{API}/auth/login", json={"email": "citizen@test.local", "password": "CitizenPass123"})
    assert r.status_code == 403
