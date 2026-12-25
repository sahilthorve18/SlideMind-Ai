"""Limits that keep one visitor from using up what all share: storage, the AI quota, guest sessions and emails."""
import io
import os
from datetime import datetime, timedelta, timezone

import pytest
from PIL import Image

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from database import db
from models import DailyCount, Presentation, User, VisualAsset
from routes import conversations
from services import accounts, counters, limits, mailer
from utils.http import issue_token


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "GEMINI_API_KEY": "test", "RATELIMIT_ENABLED": False,
                      "STORAGE_PROVIDER": "local", "LOCAL_STORAGE_DIR": str(tmp_path), "BREVO_API_KEY": "k", "MAIL_FROM": "a@example.com"})
    with app.app_context():
        db.create_all()
        yield app


def _user(email="a@example.com"):
    u = User(email=email)
    db.session.add(u)
    db.session.commit()
    return u


def _guest(client):
    r = client.post("/api/auth/guest-login")
    assert r.status_code == 200, r.json
    return db.session.get(User, r.json["data"]["user"]["id"])


def _auth(u):
    return {"Authorization": f"Bearer {issue_token(u.id)}"}


def _upload(app, u, colour):
    buf = io.BytesIO()
    Image.effect_noise((700, 700), 90).convert("RGB").save(buf, "PNG")  # noise does not compress: about 1 MB
    buf.seek(0)
    return app.test_client().post("/api/assets/upload", headers=_auth(u), data={"file": (buf, f"{colour}.png")}, content_type="multipart/form-data")


def test_pictures_stop_at_the_account_limit(app):
    app.config.update(ASSET_QUOTA_MB=2, GUEST_ASSET_QUOTA_MB=1)
    u, guest = _user(), _guest(app.test_client())
    assert _upload(app, u, "a").status_code == 201
    r = _upload(app, u, "b")
    assert r.status_code == 413 and r.json["error"]["code"] == "quota_exceeded" and "2 MB" in r.json["error"]["message"]
    assert VisualAsset.query.filter_by(user_id=u.id).count() == 1
    r = _upload(app, guest, "c")
    assert r.status_code == 413 and "sign in" in r.json["error"]["message"]


def test_uploads_stop_before_the_database_is_full(app, monkeypatch):
    u = _user()
    monkeypatch.setattr(limits, "storage_full_error", lambda: limits.fail("storage_full", "full", 507))
    assert _upload(app, u, "a").status_code == 507
    r = app.test_client().post("/api/upload", headers=_auth(u), data={"file": (io.BytesIO(b"Some text."), "a.txt")}, content_type="multipart/form-data")
    assert r.status_code == 507


def test_the_ai_allowance_runs_out_and_returns_the_next_day(app, monkeypatch):
    app.config.update(DAILY_AI_LIMIT=3, GUEST_DAILY_AI_LIMIT=1)
    monkeypatch.setattr(conversations, "run_agent", lambda *a, **k: "ok")
    client, u, other = app.test_client(), _user(), _user("b@example.com")
    for _ in range(3):
        assert client.post("/api/chat", headers=_auth(u), json={"message": "hello"}).status_code == 200
    r = client.post("/api/research", headers=_auth(u), json={"query": "bees"})
    assert r.status_code == 429 and r.json["error"]["code"] == "daily_limit_reached"
    assert client.post("/api/chat", headers=_auth(u), json={"message": "hello"}).status_code == 429
    assert client.post("/api/chat", headers=_auth(other), json={"message": "hello"}).status_code == 200  # one account's limit is its own
    assert client.get("/api/presentations", headers=_auth(u)).status_code == 200  # reading still works

    guest = _guest(client)
    assert client.post("/api/chat", headers=_auth(guest), json={"message": "hello"}).status_code == 200
    assert "Signing in" in client.post("/api/chat", headers=_auth(guest), json={"message": "hello"}).json["error"]["message"]

    DailyCount.query.update({"day": "2020-01-01"})  # tomorrow, yesterday's count does not matter
    db.session.commit()
    assert client.post("/api/chat", headers=_auth(u), json={"message": "hello"}).status_code == 200


def test_counters(app):
    assert [counters.take("x", 2) for _ in range(3)] == [True, True, False] and counters.used("x") == 2
    assert counters.take("y", 0) is False
    day = counters.first_day("thing")
    db.session.add(DailyCount(day="2020-01-01", key="old", count=5))
    DailyCount.query.filter_by(key="keep:thing").update({"day": "2020-01-01"})
    db.session.commit()
    counters.clear_old()
    assert day == counters.today() and counters.first_day("thing") == "2020-01-01"
    assert {r.key for r in DailyCount.query} == {"x", "keep:thing"}


def test_new_guests_stop_at_the_daily_cap(app):
    app.config["GUEST_DAILY_CAP"] = 2
    client = app.test_client()
    assert [client.post("/api/auth/guest-login").status_code for _ in range(3)] == [200, 200, 429]
    assert User.query.count() == 2


def test_sign_in_emails_stop_at_the_daily_cap(app, monkeypatch):
    app.config["EMAIL_DAILY_CAP"] = 2
    sent = []
    monkeypatch.setattr(mailer, "send_login_code", lambda email, code: sent.append(email))
    client = app.test_client()
    codes = [client.post("/api/auth/email/send-code", json={"email": f"p{i}@example.com"}) for i in range(3)]
    assert [r.status_code for r in codes] == [200, 200, 429] and len(sent) == 2
    assert codes[2].json["error"]["code"] == "email_busy"


def _age(user, days):
    db.session.execute(db.text("UPDATE users SET updated_at = :t WHERE id = :i"),
                       {"t": datetime.now(timezone.utc) - timedelta(days=days), "i": user.id})
    db.session.commit()
    db.session.expire_all()


def test_unused_guests_are_removed_and_everyone_else_stays(app):
    client = app.test_client()
    idle, active, account = _guest(client), _guest(client), _user()
    assert _upload(app, idle, "a").status_code == 201
    db.session.add(Presentation(user_id=idle.id, title="Old"))
    db.session.commit()
    idle_id, active_id, account_id = idle.id, active.id, account.id
    for u in (idle, active, account):
        _age(u, 45)

    assert accounts.remove_idle_guests() == 0  # the clean-up is new: nobody is removed in its first 30 days
    DailyCount.query.filter_by(key="keep:guest-cleanup").update({"day": "2020-01-01"})
    db.session.commit()

    assert client.get("/api/auth/me", headers=_auth(db.session.get(User, active_id))).status_code == 200  # a visit counts as use
    assert accounts.remove_idle_guests() == 1
    assert db.session.get(User, idle_id) is None and db.session.get(User, active_id) and db.session.get(User, account_id)
    assert Presentation.query.count() == 0 and VisualAsset.query.count() == 0

    app.config["GUEST_IDLE_DAYS"] = 5  # never sooner than a session lasts
    _age(db.session.get(User, active_id), 10)
    assert accounts.remove_idle_guests() == 0


def test_the_health_check_cleans_up_once_a_day(app, monkeypatch):
    runs = []
    monkeypatch.setattr(accounts, "remove_idle_guests", lambda: runs.append(1) or 0)
    client = app.test_client()
    assert [client.get("/api/health").status_code for _ in range(3)] == [200, 200, 200] and len(runs) == 1
    monkeypatch.setattr(accounts, "daily_cleanup", lambda: 1 / 0)
    assert client.get("/api/health").status_code == 200


def test_the_live_server_trusts_no_local_address(tmp_path):
    from services import google_auth
    live = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "IS_PROD": True, "SECRET_KEY": "s" * 40,
                       "FRONTEND_URL": "http://localhost:5173", "FRONTEND_ORIGINS": ["http://localhost:5173", "https://slide-mind-ai-delta.vercel.app"]})
    client = live.test_client()
    assert "Access-Control-Allow-Origin" not in client.get("/api/health", headers={"Origin": "http://localhost:5173"}).headers
    ok = client.get("/api/health", headers={"Origin": "https://slide-mind-ai-delta.vercel.app"})
    assert ok.headers["Access-Control-Allow-Origin"] == "https://slide-mind-ai-delta.vercel.app"
    with live.app_context():
        assert not google_auth.is_safe_return_url("http://localhost:5173")
        assert google_auth.is_safe_return_url("https://slide-mind-ai-delta.vercel.app")
    # a forwarded host name is not believed
    assert client.get("/api/health", headers={"X-Forwarded-Host": "evil.example"}).request.host == "localhost"


def test_research_errors_do_not_show_internals(app, monkeypatch):
    from services import gemini
    monkeypatch.setattr(gemini, "_client", lambda: (_ for _ in ()).throw(RuntimeError("secret detail at /srv/app.py")))
    r = app.test_client().post("/api/research", headers=_auth(_user()), json={"query": "bees"})
    assert r.status_code == 500 and "secret detail" not in r.get_data(as_text=True)


def test_the_human_check_guards_guests_and_emails(app, monkeypatch):
    import requests
    from services import human_check
    client = app.test_client()
    assert client.get("/api/auth/options").json["data"]["human_check"] is None  # off without keys: the earlier tests ran that way
    app.config.update(TURNSTILE_SITE_KEY="site", TURNSTILE_SECRET_KEY="secret")
    assert client.get("/api/auth/options").json["data"]["human_check"] == "site"
    asked = []

    class Answer:
        status_code = 200

        def __init__(self, good):
            self.good = good

        def json(self):
            return {"success": self.good}

    def cloudflare(url, data, timeout):
        asked.append(data)
        return Answer(data["response"] == "real")

    monkeypatch.setattr(requests, "post", cloudflare)
    monkeypatch.setattr(mailer, "send_login_code", lambda email, code: None)

    for body in (None, {}, {"human_token": ""}, {"human_token": 5}, {"human_token": "fake"}):
        r = client.post("/api/auth/guest-login", json=body)
        assert r.status_code == 403 and r.json["error"]["code"] == "human_check_failed"
    assert User.query.count() == 0 and len(asked) == 1  # only a token is worth asking Cloudflare about
    assert client.post("/api/auth/email/send-code", json={"email": "a@example.com", "human_token": "fake"}).status_code == 403
    assert client.post("/api/auth/guest-login", json={"human_token": "real"}).status_code == 200
    assert client.post("/api/auth/email/send-code", json={"email": "a@example.com", "human_token": "real"}).status_code == 200
    assert asked[-1]["secret"] == "secret" and "secret" not in client.get("/api/auth/options").get_data(as_text=True)

    def down(*a, **k):
        raise requests.ConnectionError()

    monkeypatch.setattr(requests, "post", down)  # Cloudflare unreachable: visitors are not locked out
    assert client.post("/api/auth/guest-login", json={"human_token": "x"}).status_code == 200
    with app.test_request_context(json={}):
        assert human_check.passed() is False
