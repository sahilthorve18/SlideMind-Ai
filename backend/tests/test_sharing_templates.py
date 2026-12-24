"""Public share links and decks in the user's own PowerPoint template."""
import io

import pytest
from PIL import Image
from pptx import Presentation as Pptx
from pptx.dml.color import RGBColor
from pptx.util import Inches

from models import BrandTemplate, Presentation, ShareLink, Slide, User, db
from services.deck import brand, measure
from services.deck.adapter import build_scenes
from tests.test_phase6 import app, login  # noqa: F401


def template(accent="0B5FFF", font="Georgia", logo=True, bg=None) -> bytes:
    prs = Pptx()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    part = next(r.target_part for r in prs.slide_masters[0].part.rels.values() if r.reltype.endswith("/theme"))
    xml = part.blob.decode()
    a = xml.index("<a:accent1>")
    xml = xml[:a] + f'<a:accent1><a:srgbClr val="{accent}"/></a:accent1>' + xml[xml.index("</a:accent1>") + 12:]
    m = xml.index("<a:majorFont>")
    s = xml.index("typeface=", m)
    xml = xml[:s] + f'typeface="{font}"' + xml[xml.index('"', s + 10) + 1:]
    part._blob = xml.encode()
    if bg:
        prs.slide_masters[0].background.fill.solid()
        prs.slide_masters[0].background.fill.fore_color.rgb = RGBColor.from_string(bg)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    if logo:
        buf = io.BytesIO()
        Image.new("RGB", (300, 100), "navy").save(buf, "PNG")
        slide.shapes.add_picture(io.BytesIO(buf.getvalue()), Inches(11), Inches(0.3), Inches(1.5), Inches(0.5)).name = "Company logo"
    out = io.BytesIO()
    prs.save(out)
    return out.getvalue()


def test_template_colours_fonts_and_logo_are_read():
    t = brand.read_template(template())
    assert t["tokens"]["accent"] == "0B5FFF" and t["tokens"]["bg"] == "FFFFFF"
    assert t["fonts"]["title"]["wanted"] == "Georgia" and t["tokens"]["font_title"] == t["fonts"]["title"]["used"] != "Georgia"
    assert t["logo"][1] == 3.0


def test_unreadable_template_colours_are_corrected():
    dark = brand.read_template(template(accent="101820", bg="101820", logo=False))["tokens"]
    assert dark["bg"] == "101820" and measure.contrast(dark["title"], dark["bg"]) >= 4.5 and measure.contrast(dark["accent"], dark["bg"]) >= 3


@pytest.mark.parametrize("data", [b"", b"not a zip", b"PK\x03\x04broken"])
def test_broken_templates_are_refused(data):
    with pytest.raises(brand.TemplateError):
        brand.read_template(data)


def _deck(app, email="a@example.com", **settings):  # noqa: F811
    with app.app_context():
        u = User.query.filter_by(email=email).one()
        p = Presentation(user_id=u.id, title="Farm plan", settings={"theme": "swiss_minimal", "facts": [{"id": "F1", "claim": "private fact"}], **settings})
        db.session.add(p)
        db.session.flush()
        db.session.add(Slide(presentation_id=p.id, position=1, title="Farm plan", speaker_notes="secret note",
                             content={"layout": "composed", "spec": {"kind": "title", "tagline": "Cold storage", "blocks": [], "notes": "secret note"}}))
        db.session.add(Slide(presentation_id=p.id, position=2, title="Crates stay cold for weeks", speaker_notes="secret note",
                             content={"layout": "composed", "spec": {"kind": "content", "blocks": [{"type": "bullets", "items": ["Cool at the gate", "Sell later"]}]}}))
        db.session.commit()
        return p.id


def test_share_link_is_off_until_turned_on_and_can_be_revoked(app):  # noqa: F811
    with app.test_client() as c:
        h, other = login(c), login(c, "b@example.com")
        pid = _deck(app)
        url = f"/api/presentation/{pid}/share"
        c.delete_cookie("sm_token")
        assert c.get(url, headers=h).get_json()["data"]["token"] is None
        assert c.post(url, headers=other).status_code == 404 and c.post(url).status_code == 401
        token = c.post(url, headers=h).get_json()["data"]["token"]
        assert c.post(url, headers=h).get_json()["data"]["token"] == token and len(token) >= 32
        r = c.get(f"/api/public/deck/{token}")
        body = r.get_json()["data"]
        assert r.status_code == 200 and "noindex" in r.headers["X-Robots-Tag"] and set(body) == {"title", "slides"}
        assert len(body["slides"]) == 2 and body["slides"][1]["scene"]["items"]
        assert "secret note" not in r.get_data(as_text=True) and "private fact" not in r.get_data(as_text=True)
        assert c.delete(url, headers=h).get_json()["data"]["token"] is None
        assert c.get(f"/api/public/deck/{token}").status_code == 404
        again = c.post(url, headers=h).get_json()["data"]["token"]
        assert again != token
        with app.app_context():
            db.session.delete(db.session.get(Presentation, pid))
            db.session.commit()
            assert ShareLink.query.count() == 0
        assert c.get(f"/api/public/deck/{again}").status_code == 404


def test_template_upload_apply_and_export(app, tmp_path, monkeypatch):  # noqa: F811
    app.config["STORAGE_LOCAL_DIR"] = str(tmp_path)
    with app.test_client() as c:
        h, other = login(c), login(c, "b@example.com")
        pid = _deck(app)
        assert c.post("/api/templates/mine", data={"file": (io.BytesIO(b"x"), "a.pdf")}, headers=h).status_code == 415
        assert c.post("/api/templates/mine", data={"file": (io.BytesIO(b"x"), "a.pptx")}, headers=h).status_code == 422
        r = c.post("/api/templates/mine", data={"file": (io.BytesIO(template()), "Farm_Co.pptx")}, headers=h)
        t = r.get_json()["data"]
        assert r.status_code == 201 and t["name"] == "Farm Co" and t["has_logo"]
        assert c.get("/api/templates/mine", headers=other).get_json()["data"] == []
        with app.app_context():  # the logo must not turn up as a photo on a slide
            from services.deck import image_search as vi
            for name in ("search_wikipedia_images", "search_wikimedia_commons", "search_unsplash", "search_pexels"):
                monkeypatch.setattr(vi, name, lambda *a, **k: [])
            uid = User.query.filter_by(email="a@example.com").one().id
            brief = vi.VisualBrief(slide_title="Farm Co logo", main_message="Farm Co logo", key_concepts=["farm", "logo"], search_keywords=["farm logo"])
            assert not [x for x in vi.retrieve_image_candidates(brief, user_id=uid) if x.source == "User Uploads"]
        assert c.post(f"/api/presentation/{pid}/theme", json={"theme": "brand:nope"}, headers=h).status_code != 200
        assert c.post(f"/api/presentation/{pid}/theme", json={"theme": t["id"]}, headers=h).status_code == 200
        with app.app_context():
            scenes = build_scenes(db.session.get(Presentation, pid))
            for sc in scenes:
                assert sc["tokens"]["accent"] == "0B5FFF" and [i["alt"] for i in sc["items"] if i["k"] == "image"] == ["Logo"]
                assert not [d for d in measure.defects(sc) if d["cost"] >= 20]
        assert c.delete(f"/api/templates/mine/{t['id']}", headers=other).status_code == 404
        assert c.delete(f"/api/templates/mine/{t['id']}", headers=h).status_code == 200
        raw = c.get(f"/api/presentation/{pid}/download?format=pptx", headers=h).data  # the deck keeps its look
        prs = Pptx(io.BytesIO(raw))
        assert all(any(sh.shape_type == 13 for sh in s.shapes) for s in prs.slides)
        with app.app_context():
            assert BrandTemplate.query.count() == 0
