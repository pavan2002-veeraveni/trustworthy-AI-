"""Tests for authentication (JWT + scrypt) and RBAC across admin, developer, and end-user roles."""
from app.services.documents import seed_corpus
from app.services.llm import MockProvider

from .conftest import TEST_PASSWORDS


def _headers(client, username: str, password: str) -> dict[str, str]:
    res = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return {"Authorization": f"Bearer {res.json()['data']['access_token']}"}


def test_unauthenticated_requests_are_rejected(anon_client):
    assert anon_client.get("/health").status_code == 200
    assert anon_client.get("/api/v1/documents").status_code == 401
    assert anon_client.get("/api/v1/auth/me").status_code == 401
    assert anon_client.post("/api/v1/generation/generate", json={
        "title": "Test", "audience": "end-user", "prompt": "Test prompt"
    }).status_code == 401


def test_login_and_register_assign_end_user_role(anon_client):
    bad = anon_client.post("/api/v1/auth/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401
    reg = anon_client.post("/api/v1/auth/register", json={
        "username": "alice", "email": "alice@example.com", "full_name": "Alice",
        "password": "Password123", "role": "admin",  # attempted privilege escalation ignored
    })
    assert reg.status_code == 201
    data = reg.json()["data"]
    assert data["user"]["role"] == "end-user"
    me = anon_client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200 and me.json()["data"]["username"] == "alice"


def test_end_user_rbac_boundaries(anon_client, db, settings):
    seed_corpus(db, MockProvider(), settings)
    h = _headers(anon_client, "enduser", TEST_PASSWORDS["enduser"])
    assert anon_client.get("/api/v1/documents", headers=h).status_code == 200
    assert anon_client.get("/api/v1/analytics/dashboard", headers=h).status_code == 200
    assert anon_client.post("/api/v1/documents/seed", headers=h).status_code == 403
    assert anon_client.post("/api/v1/documents/upload", headers=h,
                            files={"file": ("u.txt", b"hello")}).status_code == 403
    assert anon_client.post("/api/v1/validation/validate", headers=h, json={"raw_output": "{}"}).status_code == 403
    assert anon_client.get("/api/v1/traces", headers=h).status_code == 403
    assert anon_client.get("/api/v1/evaluation", headers=h).status_code == 403
    assert anon_client.get("/api/v1/users", headers=h).status_code == 403
    assert anon_client.get("/api/v1/reports/claims.csv", headers=h).status_code == 403
    assert anon_client.post("/api/v1/generation/generate", headers=h, json={
        "title": "Blocked admin note", "audience": "admin", "prompt": "What changed in SSO?"
    }).status_code == 403
    ok = anon_client.post("/api/v1/generation/generate", headers=h, json={
        "title": "Offline mobile", "audience": "end-user", "prompt": "Explain offline editing in mobile"
    })
    assert ok.status_code == 201 and ok.json()["data"]["audience"] == "end-user"


def test_developer_rbac_boundaries(anon_client, db, settings):
    seed_corpus(db, MockProvider(), settings)
    h = _headers(anon_client, "developer", TEST_PASSWORDS["developer"])
    up = anon_client.post("/api/v1/documents/upload", headers=h, files={"file": ("devdoc.txt", b"Dev doc.")})
    assert up.status_code == 201
    doc_id = up.json()["data"]["id"]
    assert anon_client.delete(f"/api/v1/documents/{doc_id}", headers=h).status_code == 403
    assert anon_client.get("/api/v1/traces", headers=h).status_code == 200
    assert anon_client.get("/api/v1/evaluation", headers=h).status_code == 200
    assert anon_client.get("/api/v1/users", headers=h).status_code == 403
    assert anon_client.post("/api/v1/evaluation/claims/fake/label", headers=h,
                            json={"label": "SUPPORTED"}).status_code == 403


def test_admin_user_management_and_self_protection(anon_client):
    h = _headers(anon_client, "admin", TEST_PASSWORDS["admin"])
    admin_id = anon_client.get("/api/v1/auth/me", headers=h).json()["data"]["id"]
    assert anon_client.get("/api/v1/users", headers=h).status_code == 200
    assert anon_client.get("/api/v1/users/rbac", headers=h).status_code == 200
    assert anon_client.post(f"/api/v1/users/{admin_id}/role", headers=h,
                            json={"role": "developer"}).status_code == 400
    assert anon_client.post(f"/api/v1/users/{admin_id}/status", headers=h,
                            json={"is_active": False}).status_code == 400
    created = anon_client.post("/api/v1/users", headers=h, json={
        "username": "bob", "email": "bob@example.com", "full_name": "Bob",
        "password": "Password123", "role": "developer",
    })
    assert created.status_code == 201
    bob_id = created.json()["data"]["id"]
    assert anon_client.post(f"/api/v1/users/{bob_id}/role", headers=h,
                            json={"role": "end-user"}).json()["data"]["role"] == "end-user"
    assert anon_client.post(f"/api/v1/users/{bob_id}/status", headers=h,
                            json={"is_active": False}).json()["data"]["is_active"] is False
    assert anon_client.post("/api/v1/auth/login", json={
        "username": "bob", "password": "Password123"
    }).status_code == 401
    assert anon_client.delete(f"/api/v1/users/{bob_id}", headers=h).status_code == 204
