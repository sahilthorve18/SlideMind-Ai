"""Who may enter an account, how long a session lasts, and what happens to the work inside it."""
import os

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from datetime import datetime, timedelta, timezone

import pytest

from app import create_app
from database import db
from models import (BackgroundJob, BrandTemplate, Conversation, Document, DocumentChunk, LoginCode, Presentation, ShareLink,
                    Slide, StoredFile, ToolExecutionLog, User, VisualAsset)
from services import google_auth, login_codes, mailer
from utils import http

BASE = {"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "RATELIMIT_ENABLED": False,
        "DEV_LOGIN_ENABLED": True, "GEMINI_API_KEY": "k", "SECRET_KEY": "test-secret", "BREVO_API_KEY": "k",
        "MAIL_FROM": "hello@example.com", "GOOGLE_CLIENT_ID": "id", "GOOGLE_CLIENT_SECRET": "secret",
        "FRONTEND_URL": "https://site.example", "FRONTEND_ORIGINS": []}


@pytest.fixture
def app():
    # PostgreSQL also checks that no row is left pointing at a removed account
    url = os.getenv("TEST_POSTGRES_URL")
    app = create_app({**BASE, **({"SQLALCHEMY_DATABASE_URI": url, "SQLALCHEMY_ENGINE_OPTIONS": {}} if url else {})})
    with app.app_context():
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def c(app):
    return app.test_client()


@pytest.fixture
def inbox(monkeypatch):
    box = {}
    monkeypatch.setattr(mailer, "send_login_code", lambda email, code: box.__setitem__(email, code))
    return box


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def code_sign_in(c, inbox, email):
    assert c.post("/api/auth/email/send-code", json={"email": email}).status_code == 200
    r = c.post("/api/auth/email/verify-code", json={"email": email, "code": inbox[email.strip().lower()]})
    assert r.status_code == 200
    return r.get_json()["data"]["token"]


def guest(c):
    d = c.post("/api/auth/guest-login").get_json()["data"]
    return d["token"], d["user"]["id"]


def google_sign_in(c, monkeypatch, email, sub="g-1"):
    monkeypatch.setattr(google_auth, "exchange_code", lambda code, **kw: {
        "sub": sub, "email": email, "email_verified": True, "name": "N", "picture": None, "refresh_token": None, "scopes": []})
    state = c.post("/api/auth/google").get_json()["data"]["state"]
    return c.get(f"/api/auth/google/callback?code=x&state={state}").headers["Location"].split("token=")[1].split("&")[0]


def test_knowing_an_email_is_not_enough(c, inbox):
    c.post("/api/auth/email/send-code", json={"email": "owner@example.com"})
    wrong = "000000" if inbox["owner@example.com"] != "000000" else "111111"
    r = c.post("/api/auth/email/verify-code", json={"email": "owner@example.com", "code": wrong})
    assert r.status_code == 403 and User.query.count() == 0


def test_code_signs_in_once_and_ignores_case_and_spaces(c, inbox):
    token = code_sign_in(c, inbox, " Owner@Example.com ")
    assert c.get("/api/auth/me", headers=bearer(token)).get_json()["data"]["email"] == "owner@example.com"
    again = c.post("/api/auth/email/verify-code", json={"email": "owner@example.com", "code": inbox["owner@example.com"]})
    assert again.status_code == 403


def test_code_stops_after_five_wrong_tries_and_after_ten_minutes(c, inbox):
    c.post("/api/auth/email/send-code", json={"email": "a@example.com"})
    right = inbox["a@example.com"]
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        assert c.post("/api/auth/email/verify-code", json={"email": "a@example.com", "code": wrong}).status_code == 403
    assert c.post("/api/auth/email/verify-code", json={"email": "a@example.com", "code": right}).status_code == 403

    c.post("/api/auth/email/send-code", json={"email": "b@example.com"})
    db.session.get(LoginCode, "b@example.com").expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    db.session.commit()
    assert c.post("/api/auth/email/verify-code", json={"email": "b@example.com", "code": inbox["b@example.com"]}).status_code == 403


def test_codes_are_limited_per_email_and_stored_hashed(c, inbox, monkeypatch):
    assert c.post("/api/auth/email/send-code", json={"email": "a@example.com"}).status_code == 200
    assert inbox["a@example.com"] not in db.session.get(LoginCode, "a@example.com").code_hash
    assert c.post("/api/auth/email/send-code", json={"email": "a@example.com"}).status_code == 429
    monkeypatch.setattr(login_codes, "RESEND_AFTER", timedelta(0))
    results = [c.post("/api/auth/email/send-code", json={"email": "a@example.com"}).status_code for _ in range(10)]
    assert results == [200] * 9 + [429]


@pytest.mark.parametrize("email", ["", "x", "@a.com", "a@b", "a b@c.com", "a@b.com,c@d.com", "guest_1@slidemind.ai"])
def test_bad_addresses_are_refused(c, inbox, email):
    assert c.post("/api/auth/email/send-code", json={"email": email}).status_code == 400 and not inbox


def test_email_sign_in_is_off_without_a_key(app, c):
    app.config.update(BREVO_API_KEY="", IS_PROD=True)
    assert c.get("/api/auth/options").get_json()["data"] == {"email": False, "google": True, "human_check": None}
    assert c.post("/api/auth/email/send-code", json={"email": "a@example.com"}).status_code == 503


def test_mail_failure_is_reported_without_details(c, monkeypatch):
    class R:
        status_code, text = 401, "private provider message"
    monkeypatch.setattr(mailer.requests, "post", lambda *a, **k: R())
    r = c.post("/api/auth/email/send-code", json={"email": "a@example.com"})
    assert r.status_code == 502 and "private" not in r.get_data(as_text=True)


@pytest.mark.parametrize("way", ["google", "code"])
def test_proving_ownership_ends_a_squatters_session(c, inbox, monkeypatch, way):
    squatter = c.post("/api/auth/dev-login", json={"email": "owner@example.com"}).get_json()["data"]["token"]
    old_style = http._serializer().dumps({"uid": User.query.one().id})
    assert c.get("/api/auth/me", headers=bearer(old_style)).status_code == 200
    sign_in = (lambda: google_sign_in(c, monkeypatch, "owner@example.com")) if way == "google" else (
        lambda: code_sign_in(c, inbox, "owner@example.com"))
    owner = sign_in()
    for t in (squatter, old_style):
        assert c.get("/api/auth/me", headers=bearer(t)).status_code == 401
    assert c.get("/api/auth/me", headers=bearer(owner)).status_code == 200
    if way == "google":  # signing in again on another device keeps the first one signed in
        sign_in()
        assert c.get("/api/auth/me", headers=bearer(owner)).status_code == 200


def test_sign_out_everywhere(c, inbox):
    token = code_sign_in(c, inbox, "a@example.com")
    assert c.post("/api/auth/logout-everywhere", headers=bearer(token)).status_code == 200
    assert c.get("/api/auth/me", headers=bearer(token)).status_code == 401


def _age(monkeypatch, days):
    real = http.time.time
    import itsdangerous.timed as timed
    monkeypatch.setattr(timed.time, "time", lambda: real() + days * 86400)


def test_sessions_renew_while_in_use_and_unproven_ones_do_not(c, inbox, monkeypatch):
    owner, (g, _) = code_sign_in(c, inbox, "a@example.com"), guest(c)
    unproven = c.post("/api/auth/dev-login", json={"email": "z@example.com"}).get_json()["data"]["token"]
    assert "token" not in c.get("/api/auth/me", headers=bearer(owner)).get_json()["data"]
    _age(monkeypatch, 8)
    for t in (owner, g):
        fresh = c.get("/api/auth/me", headers=bearer(t)).get_json()["data"]["token"]
        assert c.get("/api/auth/me", headers=bearer(fresh)).status_code == 200
    assert c.get("/api/auth/me", headers=bearer(unproven)).status_code == 401


def test_sessions_end_after_thirty_idle_days(c, monkeypatch):
    g, _ = guest(c)
    _age(monkeypatch, 31)
    assert c.get("/api/auth/me", headers=bearer(g)).status_code == 401


def _work(uid, name="Deck"):
    p = Presentation(user_id=uid, title=name, settings={}, status="draft")
    db.session.add(p)
    db.session.flush()
    db.session.add_all([
        Slide(presentation_id=p.id, position=1, title="S", content={}), ShareLink(presentation_id=p.id, token=f"t-{uid}"),
        Conversation(user_id=uid, title="Chat", active_presentation_id=p.id), BrandTemplate(user_id=uid, name="B", data={}),
        Document(user_id=uid, filename="n.txt", file_type="txt", size_bytes=1, content_hash="same", status="indexed"),
        Document(user_id=uid, filename="m.txt", file_type="txt", size_bytes=1, content_hash=uid, status="indexed"),
        BackgroundJob(user_id=uid, kind="generate_presentation", status="done"),
        StoredFile(storage_key=f"{uid}/a.png", data=b"x"), StoredFile(storage_key=f"{uid}/orphan.png", data=b"x"),
        VisualAsset(user_id=uid, filename="a.png", original_filename="a.png", file_type="png", mime_type="image/png",
                    size_bytes=1, content_hash=uid, storage_key=f"{uid}/a.png", storage_provider="database"),
    ])
    own = Document.query.filter_by(user_id=uid, content_hash=uid).one()
    db.session.add_all([DocumentChunk(document_id=own.id, user_id=uid, chunk_index=0, text="x"),
                        ToolExecutionLog(user_id=uid, tool_name="t", status="success")])
    db.session.commit()
    return p.id


def _owners():
    """Owner ids found in each table that records an owner, so a table added later cannot be forgotten."""
    return {t.name: {o for (o,) in db.session.execute(db.select(t.c.user_id))} for t in db.metadata.sorted_tables if "user_id" in t.c}


def test_guest_work_moves_to_the_account(c, inbox):
    g, gid = guest(c)
    pid = _work(gid)
    token = code_sign_in(c, inbox, "a@example.com")
    uid = c.get("/api/auth/me", headers=bearer(token)).get_json()["data"]["id"]
    db.session.add(Document(user_id=uid, filename="n.txt", file_type="txt", size_bytes=1, content_hash="same", status="indexed"))
    db.session.commit()
    assert c.post("/api/auth/claim-guest", json={"guest_token": g}, headers=bearer(token)).status_code == 200
    assert c.get(f"/api/presentation/{pid}", headers=bearer(token)).status_code == 200
    for model, n in ((Presentation, 1), (Conversation, 1), (BrandTemplate, 1), (BackgroundJob, 1), (VisualAsset, 1), (Document, 2)):
        assert model.query.filter_by(user_id=uid).count() == model.query.count() == n, model
    owners = _owners()
    assert len(owners) >= 8 and all(o == {uid} for o in owners.values()), owners
    assert db.session.get(User, gid) is None
    assert c.get("/api/auth/me", headers=bearer(g)).status_code == 401


def test_only_guest_work_can_be_claimed_and_not_mid_job(c, inbox):
    victim, thief = code_sign_in(c, inbox, "v@example.com"), code_sign_in(c, inbox, "t@example.com")
    (g, gid), (g2, _) = guest(c), guest(c)
    claim = lambda token, who: c.post("/api/auth/claim-guest", json={"guest_token": token}, headers=bearer(who)).status_code
    assert claim(victim, thief) == 400 and claim("junk", thief) == 400 and claim(g, g2) == 400
    db.session.add(BackgroundJob(user_id=gid, kind="generate_presentation", status="running"))
    db.session.commit()
    assert claim(g, thief) == 409 and db.session.get(User, gid) is not None


def test_deleting_an_account_leaves_nothing(c, inbox):
    token = code_sign_in(c, inbox, "a@example.com")
    uid = c.get("/api/auth/me", headers=bearer(token)).get_json()["data"]["id"]
    _, other = guest(c)
    _work(uid), _work(other)
    assert c.post("/api/user/delete-account", headers=bearer(token)).status_code == 200
    for model in (Presentation, Slide, ShareLink, Conversation, BrandTemplate, BackgroundJob, VisualAsset):
        assert model.query.count() == 1, model  # only the other person's
    assert {f.storage_key.split("/")[0] for f in StoredFile.query} == {other}
    assert all(o == {other} for o in _owners().values()), _owners()
    assert LoginCode.query.count() == 0 and [u.id for u in User.query] == [other]


def test_daily_deck_limit(app, c, inbox):
    token = code_sign_in(c, inbox, "a@example.com")
    uid = User.query.one().id
    old = datetime.now(timezone.utc) - timedelta(days=2)
    job = lambda **k: BackgroundJob(user_id=uid, kind="generate_presentation", **{"status": "done", **k})
    app.config["DAILY_DECK_LIMIT"] = 2
    from services.limits import deck_limit_error
    db.session.add_all([job(), job(status="failed"), job(created_at=old)])
    db.session.commit()
    with app.test_request_context():
        assert deck_limit_error(User.query.one()) is None
    db.session.add(job())
    db.session.commit()
    r = c.post("/api/presentation/create", json={}, headers=bearer(token))
    assert r.status_code == 429 and r.get_json()["error"]["code"] == "daily_limit_reached"
    r = c.post("/api/chat", json={"message": "create a presentation about bees"}, headers=bearer(token))
    assert r.status_code == 429


def test_limits_count_visitors_not_the_proxy():
    app = create_app({**BASE, "RATELIMIT_ENABLED": True, "CLIENT_IP_HEADER": "CF-Connecting-IP",
                      "GUEST_RATE_LIMIT": "5 per hour"})
    ask = lambda ip: app.test_client().post("/api/auth/guest-login", headers={"CF-Connecting-IP": ip}).status_code
    assert [ask("203.0.113.1") for _ in range(6)] == [200] * 5 + [429] and ask("203.0.113.2") == 200


def test_local_addresses_are_not_trusted_in_production():
    from cryptography.fernet import Fernet
    app = create_app({**BASE, "IS_PROD": True, "TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode()})
    seen = lambda o: app.test_client().get("/api/health", headers={"Origin": o}).headers.get("Access-Control-Allow-Origin")
    assert seen("http://localhost:3000") is None and seen("https://slidemind-evil.vercel.app") is None
    assert seen("https://site.example") == "https://site.example"
    assert seen("https://slide-mind-ai-delta.vercel.app") == "https://slide-mind-ai-delta.vercel.app"


def test_server_errors_carry_an_id_that_is_also_in_the_log(app, c, monkeypatch, caplog):
    def broken():
        raise RuntimeError("private detail")
    monkeypatch.setitem(app.view_functions, "auth.sign_in_options", broken)
    r = c.get("/api/auth/options")
    error = r.get_json()["error"]
    assert r.status_code == 500 and error["details"]["error_id"] in error["message"] and "private" not in str(error)
    assert error["details"]["error_id"] in caplog.text
