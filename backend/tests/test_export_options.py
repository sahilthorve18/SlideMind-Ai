"""The choices in the export window change the file: page shape, speaker notes and picture size."""
import io
import os

import fitz
import pytest
from PIL import Image
from pptx import Presentation as Pptx
from pptx.util import Inches

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from app import create_app
from database import db
from models import Presentation, Slide, User
from services import google_auth, slides
from services.deck import images
from services.deck.adapter import to_4_3
from services.deck.solver import build_scene
from services.deck.tokens import COMP
from tests.test_engine_design import SPECS


def photo(size=(2400, 1600)):
    buf = io.BytesIO()
    Image.effect_noise(size, 60).convert("RGB").save(buf, "JPEG", quality=95)
    return buf.getvalue()


@pytest.fixture
def client(monkeypatch):
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "RATELIMIT_ENABLED": False})
    raw = photo()
    monkeypatch.setattr(images, "image_bytes", lambda *a, **k: raw)
    c = app.test_client()
    token = c.post("/api/auth/guest-login", json={}).get_json()["data"]["token"]
    c.environ_base["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    with app.app_context():
        p = Presentation(user_id=User.query.first().id, title="Deck", settings={"theme": "swiss_minimal"}, status="draft")
        db.session.add(p)
        db.session.flush()
        for i, s in enumerate(SPECS, 1):
            content = {"spec": {"kind": "content", **s}}
            if i == 2:
                content["image"] = {"url": "https://example.com/a.jpg"}
            db.session.add(Slide(presentation_id=p.id, position=i, title=s["title"], content=content, speaker_notes=f"Say this {i}"))
        db.session.commit()
        c.pid = p.id
    c.app = app
    return c


def get(c, **params):
    r = c.get(f"/api/presentation/{c.pid}/download", query_string=params)
    assert r.status_code == 200, r.data[:300]
    return r.data


def test_page_shape(client):
    for shape, height in (("16:9", 7.5), ("4:3", 10)):
        prs = Pptx(io.BytesIO(get(client, format="pptx", aspect_ratio=shape)))
        assert abs(prs.slide_height - Inches(height)) < 10
        page = fitz.open(stream=get(client, format="pdf", aspect_ratio=shape), filetype="pdf")[0].rect
        assert abs(page.height - height * 72) < 1 and abs(page.width - 13.333 * 72) < 1
    assert client.get(f"/api/presentation/{client.pid}/download?aspect_ratio=1:1").status_code == 400


def test_speaker_notes_can_be_left_out(client):
    assert all(s.has_notes_slide for s in Pptx(io.BytesIO(get(client, format="pptx"))).slides)
    without = get(client, format="pptx", notes=0)
    assert not any(s.has_notes_slide for s in Pptx(io.BytesIO(without)).slides)


def test_smaller_pictures_make_a_smaller_file(client):
    for fmt in ("pptx", "pdf"):
        assert len(get(client, format=fmt, compact=1)) < len(get(client, format=fmt)) * 0.6
    data, w, h = images.to_png_or_jpeg(photo(), 1280)
    assert (w, h) == (1280, 853) and Image.open(io.BytesIO(data)).size == (w, h)


def test_a_published_deck_uses_googles_copy_only_when_nothing_was_changed(client, monkeypatch):
    with client.app.app_context():
        db.session.get(Presentation, client.pid).google_presentation_id = "g1"
        db.session.commit()
    monkeypatch.setattr(google_auth, "is_connected", lambda u: True)
    monkeypatch.setattr(google_auth, "credentials_for", lambda u: object())
    monkeypatch.setattr(slides, "build_services", lambda c: None)
    monkeypatch.setattr(slides, "export_file", lambda *a: b"from google")
    assert get(client, format="pptx") == b"from google"
    for choice in ({"aspect_ratio": "4:3"}, {"notes": 0}, {"compact": 1}):
        assert get(client, format="pptx", **choice)[:2] == b"PK"


@pytest.mark.parametrize("theme", sorted(COMP))
def test_4_3_keeps_everything_on_the_page_and_backgrounds_full(theme):
    wide = [build_scene(s, theme, i, len(SPECS), "Deck") for i, s in enumerate(SPECS)]
    for before, after in zip(wide, to_4_3(wide)):
        assert (before["h"], after["h"]) == (7.5, 10)  # the original scenes are not changed
        for a, b in zip(before["items"], after["items"]):
            if a["k"] == "text":
                assert b["size"] == a["size"] and b["h"] == a["h"] and abs(b["y"] - a["y"] - 1.25) < 1e-9
            if a["k"] in ("rect", "image") and a["y"] <= 0 and a["y"] + a["h"] >= 7.5:
                assert b["y"] <= 0 and b["y"] + b["h"] >= 10
