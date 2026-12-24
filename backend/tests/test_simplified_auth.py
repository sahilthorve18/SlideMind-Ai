import os

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

import pytest
from app import create_app
from database import db


@pytest.fixture
def client():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "RATELIMIT_ENABLED": False,
        "DEV_LOGIN_ENABLED": True,
        "GEMINI_API_KEY": "",
    })
    with app.test_client() as cl:
        yield cl
    with app.app_context():
        db.drop_all()


def test_guest_login_flow(client):
    res = client.post("/api/auth/guest-login")
    assert res.status_code == 200
    data = res.get_json()
    assert data["ok"] is True
    assert "token" in data["data"]
    user = data["data"]["user"]
    assert "guest_" in user["email"]
    assert "Guest Explorer" in user["name"]


def test_old_email_login_is_gone(client):
    assert client.post("/api/auth/email-login", json={"email": "a@example.com"}).status_code == 404
