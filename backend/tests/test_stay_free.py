"""What keeps the app working on free plans: the Groq backup, saved research, and clear messages about limits."""
import json

import pytest

from models import db
from services import gemini, groq, topic_cache
from tests.test_phase6 import app, make_app  # noqa: F401


class Resp:
    def __init__(self, status, content="", headers=None):
        self.status_code, self.headers, self.text, self.ok = status, headers or {}, content, status < 400
        self._c = content

    def json(self):
        return {"choices": [{"message": {"content": self._c}}]}


@pytest.fixture()
def spent(monkeypatch):
    """Gemini out of quota on every model."""
    monkeypatch.setattr(gemini, "_client", lambda: None)

    def fail(run, candidates=None, caller=""):
        raise gemini.GeminiRateLimitError()
    monkeypatch.setattr(gemini, "call_with_model_fallback", fail)


def script(monkeypatch, *answers):
    sent, todo = [], list(answers)

    def post(url, json=None, headers=None, timeout=None):  # noqa: A002
        sent.append(dict(json))
        return todo.pop(0)
    monkeypatch.setattr(groq.requests, "post", post)
    monkeypatch.setattr(groq.time, "sleep", lambda s: None)
    return sent


def test_without_a_key_nothing_changes(app, spent, monkeypatch):  # noqa: F811
    sent = script(monkeypatch)
    with app.app_context(), pytest.raises(gemini.GeminiRateLimitError):
        gemini.generate_json("hi")
    assert not sent


def test_groq_takes_over_text_steps_when_gemini_is_spent(spent, monkeypatch):
    schema = {"type": "object", "properties": {"facts": {"type": "array"}}}
    sent = script(monkeypatch, Resp(200, '{"facts": [1]}'), Resp(200, "Hello"))
    with make_app(GROQ_API_KEY="k").app_context():
        assert gemini.generate_json("List facts", "SYS", schema=schema) == {"facts": [1]}
        assert gemini.generate_reply([{"role": "user", "content": "hi"}]) == "Hello"
        with pytest.raises(gemini.GeminiRateLimitError):  # pictures stay with Gemini
            gemini.generate_json("Judge", images=[b"\xff\xd8"])
    assert sent[0]["response_format"]["json_schema"]["schema"] == schema and len(sent) == 2


def test_groq_waits_changes_model_and_drops_a_refused_schema(monkeypatch):
    sent = script(monkeypatch, Resp(429, headers={"retry-after": "3"}), Resp(429, headers={"retry-after": "900"}), Resp(400), Resp(200, "{}"))
    with make_app(GROQ_API_KEY="k").app_context():
        assert groq.generate_json("x", None, 0.2, {"type": "object"}) == "{}"
    assert [b["model"] for b in sent] == [groq.MODELS[0], groq.MODELS[0], groq.MODELS[1], groq.MODELS[1]]
    assert sent[-1]["response_format"] == {"type": "json_object"}


def test_the_first_error_is_kept_when_the_backup_fails_too(spent, monkeypatch):
    script(monkeypatch, Resp(401))
    with make_app(GROQ_API_KEY="k").app_context(), pytest.raises(gemini.GeminiRateLimitError):
        gemini.generate_json("x")


def test_long_sources_are_shortened_and_instructions_kept():
    text = "Rules: be exact\n" + "\n".join(f"[P{i}] " + "word " * 600 for i in range(12)) + "\nReturn JSON"
    out = groq.shorten(text)
    assert len(out) <= groq.MAX_CHARS and out.startswith("Rules: be exact\n") and out.endswith("\nReturn JSON") and "[P11]" in out


def test_daily_limit_says_when_it_resets(app):  # noqa: F811
    from google.genai import errors
    calls = []

    def call():
        calls.append(1)
        raise errors.ClientError(429, {"error": {"code": 429, "message": "Quota GenerateRequestsPerDayPerProjectPerModel exceeded"}})
    with app.app_context(), pytest.raises(gemini.GeminiRateLimitError, match=r"resets in about \d+ hour"):
        gemini._call_with_retry(call)
    assert len(calls) == 1  # no point in retrying today


def test_research_is_saved_for_the_same_topic(monkeypatch):
    topic_cache.clear()
    made = []
    with make_app(TOPIC_CACHE=True).app_context():
        for stored in (False, True):  # in memory, then in the database with the memory forgotten
            monkeypatch.setattr(topic_cache, "_stored", lambda s=stored: s)
            for topic in ("Solar  Power", "solar power", "Wind"):
                if stored:
                    topic_cache.clear()
                topic_cache.remember("wikipedia", (topic, stored), lambda: made.append(1) or [{"title": "T"}])
            assert topic_cache.remember("wikipedia", ("solar power", stored), lambda: 1 / 0) == [{"title": "T"}]
        assert len(made) == 4
        assert topic_cache.remember("empty", ("x",), list) == [] and topic_cache.remember("empty", ("x",), lambda: [1]) == [1]
        db.drop_all()
    topic_cache.clear()


def test_schemas_are_plain_json():
    from services.deck import schemas
    for name in ("FACTS", "SPECS", "QUERIES"):
        json.dumps(getattr(schemas, name))
