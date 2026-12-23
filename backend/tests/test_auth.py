"""Run only against a dedicated development database."""
import os
from uuid import uuid4

import pytest

pytestmark = pytest.mark.skipif(os.getenv("RUN_DB_TESTS") != "1",
                                reason="Set RUN_DB_TESTS=1 with a development database")


def test_auth_and_isolation():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import connect

    client = TestClient(app)
    ids = []
    emails = []
    preferences = {"city":"Hyderabad","diet":"veg","allergens":["peanuts"],"budget":500}
    profile = {**preferences, "address":"Development test address"}
    password = "Phase1Test-password123!"

    def headers(token):
        return {"Authorization": f"Bearer {token}"}

    def signup():
        email = f"test-{uuid4()}@example.com"
        emails.append(email)
        response = client.post("/api/auth/signup", json={**profile,"email":email,"password":password})
        assert response.status_code == 201, response.text
        token = response.json()["token"]
        return email, token

    def get(token):
        response = client.get("/api/profile", headers=headers(token))
        assert response.status_code == 200, response.text
        data = response.json()
        assert "password_hash" not in data
        ids.append(data["id"])
        return data

    try:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/profile").status_code == 401
        assert client.get("/api/profile", headers=headers("not-a-token")).status_code == 401
        email_a, token_a = signup()
        email_b, token_b = signup()
        a, b = get(token_a), get(token_b)
        assert a["id"] != b["id"] and a["allergens"] == ["peanut"]
        assert client.post("/api/auth/signup", json={**profile,"email":email_a,"password":password}).status_code == 409
        assert client.post("/api/auth/login", json={"email":email_a,"password":"wrong"}).status_code == 401
        login = client.post("/api/auth/login", json={"email":email_a,"password":password})
        assert login.status_code == 200
        assert get(login.json()["token"])["id"] == a["id"]

        # Attempt to smuggle B's ID: only A may change because identity comes from A's JWT.
        response = client.put("/api/profile", json={**profile,"id":b["id"],"budget":350}, headers=headers(token_a))
        assert response.status_code == 200
        assert get(token_a)["budget"] == 350
        assert get(token_b)["budget"] == 500
        assert client.put("/api/profile", json={**profile,"diet":"invalid"}, headers=headers(token_a)).status_code == 422
        assert client.put("/api/profile", json={**profile,"budget":-1}, headers=headers(token_a)).status_code == 422

        e1 = client.post("/api/eval/token", json=preferences)
        e2 = client.post("/api/eval/token", json=preferences)
        assert e1.status_code == e2.status_code == 200
        p1, p2 = get(e1.json()["token"]), get(e2.json()["token"])
        assert p1["id"] != p2["id"]
        assert p1["diet"] == "veg" and p1["budget"] == 500 and p1["allergens"] == ["peanut"]

        with connect() as conn:
            row = conn.execute("SELECT password_hash FROM twiggy.users WHERE email=%s", (email_a,)).fetchone()
            assert row["password_hash"].startswith("$argon2") and row["password_hash"] != password
    finally:
        with connect() as conn:
            for email in emails:
                conn.execute("DELETE FROM twiggy.users WHERE email=%s", (email,))
            for user_id in set(ids):
                conn.execute("DELETE FROM twiggy.users WHERE id=%s::uuid AND is_eval_user", (user_id,))
