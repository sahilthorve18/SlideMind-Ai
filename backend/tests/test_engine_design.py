"""Bundled fonts, real PowerPoint structure, new layouts and measured design defects."""
import io
import os
import zipfile

import fitz
import pytest
from pptx import Presentation as Pptx

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from services.deck import fit, fonts, icons, images, measure
from services.deck.blocks import normalize_blocks
from services.deck.render_pdf import scenes_to_pdf
from services.deck.render_pptx import scenes_to_pptx
from services.deck.solver import build_scene
from services.deck.tokens import COMP, resolve_theme

SPECS = [
    {"kind": "title", "title": "Solar Cold Storage for Farms", "tagline": "Less waste", "kicker": "Pitch"},
    {"title": "Losses reach ₹41 trillion a year", "blocks": [{"type": "stat_row", "items": [{"value": "₹41T", "label": "lost"}, {"value": "40%", "label": "wasted"}]}]},
    {"title": "One number tells the whole story", "blocks": [{"type": "stat_row", "items": [{"value": "20 billion", "label": "payments in a month"}]}]},
    {"title": "Cooling changes who sets the price", "blocks": [{"type": "before_after", "before": {"title": "Before", "points": ["Sell by noon", "Any price"]},
                                                                  "after": {"title": "After", "points": ["Hold for weeks", "Fair price"]}}]},
    {"title": "Two jobs happen at the farm gate", "blocks": [{"type": "cards", "items": [{"title": "Weigh", "body": "Crates are weighed.", "icon": "scale"},
                                                                                        {"title": "Cool", "body": "Crates are cooled.", "icon": "snowflake"}]}]},
]
HINDI = {"title": "वर्षा जल संचयन आसान है", "blocks": [{"type": "bullets", "items": ["छत से पानी इकट्ठा करें", "फिल्टर लगाएँ"]}]}


def scenes(theme, specs=SPECS):
    return [build_scene(s, theme, i, len(specs), "Deck") for i, s in enumerate(specs)]


def test_every_style_uses_bundled_fonts():
    for theme in COMP:
        t = resolve_theme(theme)
        assert fonts.bundled(t.font_title) and fonts.bundled(t.font_body), theme
    assert len({resolve_theme(t).font_title for t in COMP}) >= 10


def test_every_font_ships_with_its_licence():
    for p in fonts.DIR.glob("*-Regular.ttf"):
        licence = (fonts.DIR / "licenses" / f"{p.name.split('-')[0]}-OFL.txt").read_text(encoding="utf-8")
        assert "SIL Open Font License" in licence or "SIL OPEN FONT LICENSE" in licence


@pytest.mark.parametrize("theme", sorted(COMP))
def test_layouts_have_no_measured_defects(theme):
    for i, sc in enumerate(scenes(theme)):
        costly = [d for d in measure.defects(sc) if d["cost"] >= 20]
        assert not costly, (theme, i + 1, costly)


def test_powerpoint_file_has_titles_theme_and_embedded_fonts():
    raw = scenes_to_pptx(scenes("editorial_luxury", SPECS + [HINDI]), "Deck")
    prs = Pptx(io.BytesIO(raw))
    assert [s.shapes.title.text_frame.text for s in prs.slides] == [s["title"] for s in SPECS + [HINDI]]
    z = zipfile.ZipFile(io.BytesIO(raw))
    xml = z.read("ppt/presentation.xml").decode()
    assert 'embedTrueTypeFonts="1"' in xml
    assert all(f'typeface="{n}"' in xml for n in ("Playfair", "DM Sans", "Noto Sans Devanagari"))
    assert all(z.read(n)[34:36] == b"LP" for n in z.namelist() if n.endswith(".fntdata"))
    theme = next(z.read(n).decode() for n in z.namelist() if n.startswith("ppt/theme/theme1"))
    t = resolve_theme("editorial_luxury")
    assert t.accent in theme and 'typeface="Playfair"' in theme
    assert "accent1" in z.read("ppt/slides/slide2.xml").decode()
    assert 'lang="hi-IN"' in z.read("ppt/slides/slide6.xml").decode()


def test_pdf_embeds_fonts_and_shapes_hindi():
    doc = fitz.open(stream=scenes_to_pdf(scenes("editorial_luxury", SPECS + [HINDI]), "Deck"), filetype="pdf")
    names = " ".join(f[3] for p in doc for f in p.get_fonts())
    assert "Playfair" in names and "Devanagari" in names
    assert "₹41" in doc[1].get_text()


def test_text_falls_back_per_character():
    assert fonts.runs("Cost ₹5", "Syne")[0][0] == "Syne"
    assert {f for f, _ in fonts.runs("जल is water", "Inter")} == {"Noto Sans Devanagari", "Inter"}
    joined = fonts.width_em("क्ष", "Inter")
    assert joined < fonts.width_em("क", "Inter") + fonts.width_em("ष", "Inter")
    assert fit.text_width_in("Wide", 20, True) > fit.text_width_in("Wide", 20)


def test_icons_are_checked_and_drawn():
    b = normalize_blocks([{"type": "cards", "items": [{"title": "A", "body": "b", "icon": "scale"}, {"title": "B", "body": "b", "icon": "../x"}]}])
    assert b[0]["items"][0]["icon"] == "scale" and "icon" not in b[0]["items"][1]
    assert all(c[0] in "MLCZ" for d in icons.all_icons().values() for c in icons.commands(d))


def test_photo_with_one_statement_fills_the_slide(monkeypatch):
    monkeypatch.setattr(images, "image_bytes", lambda *a, **k: None)
    sc = build_scene({"title": "One village, no waste", "image": {"url": "x"}, "blocks": [{"type": "callout", "text": "It paid for itself."}]}, "swiss_minimal")
    img = next(p for p in sc["items"] if p["k"] == "image")
    assert img["w"] > 13 and img["h"] >= 7.5


def test_measured_defects_are_found():
    sc = build_scene(SPECS[1], "swiss_minimal")
    base = [p for p in sc["items"] if p["k"] == "text" and p["g"] >= 1][0]
    sc["items"].append({**base, "text": "On top of it"})
    sc["items"].append({**base, "y": 6.0, "text": "faint", "size": 9, "color": sc["bg"]})
    found = " ".join(d["problem"] for d in measure.defects(sc))
    assert "overlaps" in found and "9 pt" in found and "contrast" in found
