"""Speaker notes stay prose, answer formats are enforced, and the critique uses one call per sheet."""
import io
import os
import types

import pytest
from google.genai import errors
from PIL import Image

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from database import db
from models import Presentation, Slide, User
from services import gemini, visual_quality_checker as vqc
from services.deck import schemas
from services.notes_text import notes_to_text


@pytest.fixture
def app():
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "GEMINI_API_KEY": "test"})
    with app.app_context():
        db.create_all()
        yield app


@pytest.mark.parametrize("raw,expected", [
    (["First.", "Second."], "First. Second."),
    ("['First.', \"It's second.\"]", "First. It's second."),
    ("['First.', 'Second.'] (Note: general knowledge.)", "First. Second. (Note: general knowledge.)"),
    ("Plain notes [see chart].", "Plain notes [see chart]."),
    ("['cut off mid sen", "['cut off mid sen"),
    ("[pause] Then speak.", "[pause] Then speak."),
    (None, None),
    ("", ""),
])
def test_notes_to_text(raw, expected):
    assert notes_to_text(raw) == expected


def test_notes_already_saved_as_a_list_read_back_as_prose(app):
    u = User(email="n@example.com")
    db.session.add(u)
    db.session.flush()
    p = Presentation(user_id=u.id, title="T")
    db.session.add(p)
    db.session.flush()
    s = Slide(presentation_id=p.id, position=1, title="A", speaker_notes=["One.", "Two."])
    assert s.speaker_notes == "One. Two."
    db.session.add(s)
    db.session.commit()
    db.session.execute(db.text("UPDATE slides SET speaker_notes = :n"), {"n": "['Old.', 'Notes.']"})
    db.session.commit()
    db.session.expire_all()
    assert Slide.query.one().speaker_notes == "Old. Notes."


def _client(monkeypatch, fn):
    monkeypatch.setattr(gemini, "_client", lambda: types.SimpleNamespace(models=types.SimpleNamespace(generate_content=fn)))


def test_schema_is_sent_to_the_model(app, monkeypatch):
    seen = []

    def gen(model, contents, config):
        seen.append(config.response_json_schema)
        return types.SimpleNamespace(text='{"slides": []}')

    _client(monkeypatch, gen)
    gemini.generate_json("p", schema=schemas.SPECS)
    assert seen == [schemas.SPECS]


def test_refused_schema_is_retried_without_it(app, monkeypatch):
    seen = []

    def gen(model, contents, config):
        seen.append(config.response_json_schema is not None)
        if config.response_json_schema is not None:
            raise errors.ClientError(400, {"error": {"code": 400, "status": "INVALID_ARGUMENT", "message": "schema too complex"}})
        return types.SimpleNamespace(text='{"facts": []}')

    _client(monkeypatch, gen)
    assert gemini.generate_json("p", schema=schemas.FACTS) == {"facts": []}
    assert seen == [True, False]


def _png():
    b = io.BytesIO()
    Image.new("RGB", (320, 180), "white").save(b, "PNG")
    return b.getvalue()


def test_sheet_critique_is_one_call_and_never_invents_a_pass(app, monkeypatch):
    calls = []

    def fake(prompt, **kw):
        calls.append(kw)
        with Image.open(io.BytesIO(kw["images"][0])) as im:
            assert im.width > 1900  # two readable slides per row
        return {"slides": [{"n": 1, "score": 90, "problems": [], "fix_instruction": ""},
                           {"n": 2, "score": 40, "problems": ["Text cut off"], "fix_instruction": "Shorten"},
                           {"n": 99, "score": 100, "problems": [], "fix_instruction": ""}]}

    monkeypatch.setattr(gemini, "generate_json", fake)
    items = [{"slide_number": n, "image_bytes": _png()} for n in (1, 2, 3)]
    out = vqc.critique_sheet_with_vision(items, {1: "A", 2: "B", 3: "C"}, "topic")
    assert len(calls) == 1 and set(out) == {1, 2, 3}
    assert out[1]["passed"] is True and out[2]["passed"] is False
    assert out[3]["status"] == "error" and out[3]["score"] is None
