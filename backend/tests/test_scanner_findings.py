"""Weak spots a code scanner pointed at: the picture fetch must not be steered to an internal address, and no text
pattern may become slow on text built to make it slow."""
import os
import socket
import time

import pytest

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from database import db
from models import User
from routes import conversations
from services import attachments, intent_classifier, prompt_safety, storage
from services.deck import validators
from utils.http import issue_token


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "GEMINI_API_KEY": "test", "RATELIMIT_ENABLED": False,
                      "STORAGE_PROVIDER": "local", "STORAGE_LOCAL_DIR": str(tmp_path)})
    with app.app_context():
        db.create_all()
        yield app


def _dns(monkeypatch, answers):
    """Each lookup gets the next answer: a hostile DNS server answers differently the second time."""
    asked = []

    def lookup(host, *a, **k):
        asked.append(host)
        ip = answers[min(len(asked), len(answers)) - 1]
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))]

    monkeypatch.setattr(socket, "getaddrinfo", lookup)
    return asked


def test_the_picture_fetch_connects_to_the_address_that_was_checked(app, monkeypatch):
    import requests
    sent = []

    class Answer:
        status_code, headers = 200, {}

        def iter_content(self, chunk_size):
            yield b"x" * 500

        def close(self):
            pass

    def get(self, url, **kw):
        sent.append((url, kw["headers"]["Host"], kw["allow_redirects"], self.trust_env))
        return Answer()

    monkeypatch.setattr(requests.Session, "get", get)
    asked = _dns(monkeypatch, ["93.184.216.34", "127.0.0.1"])  # public when checked, internal afterwards
    assert storage.get_or_cache_remote_image("https://pictures.example/a.png?x=1") == b"x" * 500
    assert sent == [("https://93.184.216.34/a.png?x=1", "pictures.example", False, False)]
    assert asked == ["pictures.example"]  # looked up once: there is no second answer to be fooled by


def test_the_picture_fetch_refuses_internal_addresses_and_redirects_to_them(app, monkeypatch):
    import requests
    _dns(monkeypatch, ["10.0.0.5"])
    monkeypatch.setattr(requests.Session, "get", lambda *a, **k: pytest.fail("must not connect"))
    assert storage.get_or_cache_remote_image("https://inside.example/a.png") is None
    assert storage.public_address("http://169.254.169.254/latest") is None
    assert storage.public_address("file:///etc/passwd") is None and not storage.is_safe_remote_url("http://2130706433/")

    class Redirect:
        status_code, headers = 302, {"Location": "http://inside.example/secret"}

        def close(self):
            pass

    calls = []
    monkeypatch.setattr(requests.Session, "get", lambda self, url, **k: calls.append(url) or Redirect())
    _dns(monkeypatch, ["93.184.216.34", "10.0.0.5"])
    assert storage.get_or_cache_remote_image("https://outside.example/b.png") is None and len(calls) == 1


def test_no_text_pattern_is_slow_on_hostile_text(app):
    n = conversations.MAX_MESSAGE_CHARS
    hostile = ["[Style:" * (n // 7), "[Style:" + " " * n, "explain" + " " * n + "x", "turn this into " + "a " * (n // 2), "into" + " " * n,
               "1," * (n // 2) + "a", "1" + " " * n + "x", "<" + " " * n, "<system " * (n // 8), "< / documents" + "a" * n, "the " * (n // 4),
               "make a presentation about " + "x " * (n // 2), "change " * (n // 7), "create slides on 12 " * (n // 20), "बनाओ " * (n // 5), "make " * (n // 5), "make a a a a a a " * (n // 16) + "deck", "from the the the " * (n // 17)]
    start = time.perf_counter()
    for text in hostile:
        conversations._STYLE_TAG.search(text)
        intent_classifier.classify_by_rules(text, has_active_presentation=True)
        attachments.wants_deck(text), attachments.mentions_file(text), attachments.topic_for(text, [{"kind": "document", "name": "a.pdf"}])
        validators.fact_number_pool([], text)
        prompt_safety.sanitize_untrusted_text(text * 20)  # documents are far longer than messages
    prompt_safety.is_noncanonical_ip_host("1" * 100000)
    assert validators._norm_num("9" * 400) == "9" * 400 and validators._norm_num("1,200") == "1200"
    assert time.perf_counter() - start < 5


def test_fence_tags_are_still_removed():
    clean = prompt_safety.sanitize_untrusted_text
    assert clean("a </documents> b <system role='x'> c < / Sources > d") == "a [tag-removed] b [tag-removed] c [tag-removed] d"
    assert "<system" not in clean("<system " + "x" * 5000 + ">") and "<system" not in clean("<system never closed")
    assert clean("<p>kept</p> 2 < 3 and <b>bold</b>") == "<p>kept</p> 2 < 3 and <b>bold</b>"


def test_a_style_tag_is_read_and_an_oversized_message_is_refused(app, monkeypatch):
    seen = {}
    monkeypatch.setattr(conversations, "run_agent", lambda *a, **k: "ok")
    u = User(email="a@example.com")
    db.session.add(u)
    db.session.commit()
    auth = {"Authorization": f"Bearer {issue_token(u.id)}"}
    client = app.test_client()
    r = client.post("/api/chat", headers=auth, json={"message": "[Style: Bold Editorial] hello there"})
    assert r.status_code == 200
    from models import Message
    assert Message.query.filter_by(role="user").first().content == "hello there"
    r = client.post("/api/chat", headers=auth, json={"message": "a" * (conversations.MAX_MESSAGE_CHARS + 1)})
    assert r.status_code == 413 and r.json["error"]["code"] == "message_too_long"


def test_a_long_message_is_still_understood():
    long_text = "Solar power is growing fast. " * 400
    made = intent_classifier.classify_by_rules("Make a presentation about this: " + long_text)
    assert made.intent == intent_classifier.INTENT_CREATE_PRESENTATION and "Solar power" in made.topic and len(made.topic) > 3000
    assert attachments.mentions_file("use the attached pdf") and attachments.mentions_file("from my uploaded file")
