"""Task 16: Golden render tests across new and existing themes (no AI calls)."""
import io

import pytest
from PIL import Image

from app import create_app
from database import db
from models import Presentation, Slide, User, VisualAsset
from services import storage
from services.deck import adapter, visuals
from services.deck.tokens import resolve_theme
from services.deck.validators import _text_bbox, assert_no_text_overlap

SAFE_FONTS = {"Calibri", "Georgia", "Consolas", "Arial", "Inter"}
GOLDEN_THEMES = (
    "editorial_luxury",
    "bold_dark_tech",
    "vibrant_retro_modern",
    "swiss_minimal",
    "linear_dark",
    "apple_keynote",
)


def _sample_photo_png() -> bytes:
    buf = io.BytesIO()
    im = Image.new("RGBA", (640, 480), (195, 102, 68, 255))
    im.save(buf, format="PNG")
    return buf.getvalue()


def _fixed_deck_specs():
    return [
        {
            "kind": "title",
            "kicker": "Executive Brief",
            "title": "Design That Moves People Forward",
            "tagline": "Scaling grid storage across EMEA and North America.",
            "blocks": [],
        },
        {
            "kind": "section",
            "kicker": "Executive Clarity",
            "title": "Regional Capacity Milestones",
            "tagline": "Three grid deployments shipping ahead of schedule in 2026.",
            "blocks": [],
        },
        {
            "kind": "content",
            "kicker": "Grid Impact",
            "title": "Utility storage costs fell sharply across three key grids",
            "blocks": [{"type": "cards", "items": [
                {"title": "ERCOT Texas", "body": "ERCOT added 4.2 GW of utility batteries in 2024."},
                {"title": "CAISO West", "body": "CAISO daytime curtailment fell 19% year over year."},
                {"title": "Arizona Peak", "body": "Salt River microgrids cut diesel peaker hours by 31%."},
            ]}],
        },
        {
            "kind": "content",
            "kicker": "Operator View",
            "title": "Automated dispatch stabilizes peak grid frequency events",
            "blocks": [{"type": "quote", "text": "Sub-second battery dispatch kept Texas feeders stable through August peak demand.", "by": "ERCOT Operations Director"}],
        },
        {
            "kind": "content",
            "kicker": "Market Data",
            "title": "Utility battery capacity doubled between 2023 and 2025",
            "blocks": [{"type": "chart", "kind": "bar", "title": "Installed Storage (GW)", "labels": ["2023", "2024", "2025"], "series": [{"name": "Capacity", "values": [18, 29, 44]}], "unit": "GW", "source": "BloombergNEF"}],
        },
    ]


@pytest.fixture()
def app():
    a = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "GEMINI_API_KEY": "test-key",
    })
    yield a
    with a.app_context():
        db.session.remove()
        db.drop_all()


@pytest.mark.parametrize("theme_id", GOLDEN_THEMES)
def test_theme_golden_scenes_and_png_renders(app, theme_id):
    t = resolve_theme(theme_id)
    allowed_fonts = SAFE_FONTS | {t.font_title, t.font_body}

    with app.app_context():
        u = User(email=f"golden_{theme_id}@test.com")
        db.session.add(u)
        db.session.flush()

        raw_png = _sample_photo_png()
        skey, prov = storage.save_asset_file(u.id, "cover.png", raw_png, "image/png")
        asset = VisualAsset(
            user_id=u.id,
            filename="cover.png",
            original_filename="cover.png",
            file_type="png",
            mime_type="image/png",
            size_bytes=len(raw_png),
            content_hash=f"golden_{theme_id}",
            storage_key=skey,
            storage_provider=prov,
            width=640,
            height=480,
            aspect_ratio=1.333,
        )
        db.session.add(asset)
        db.session.flush()
        hero_url = storage.absolute_asset_url(storage.build_secure_asset_url(asset.id, u.id))
        hero_img = {"url": hero_url, "asset_id": asset.id, "title": "Hero", "source": "User Uploads"}

        p = Presentation(user_id=u.id, title="Grid Storage 2026", settings={"theme": theme_id})
        db.session.add(p)
        db.session.flush()

        slides = []
        for idx, spec in enumerate(_fixed_deck_specs(), start=1):
            sl = Slide(
                presentation_id=p.id,
                position=idx,
                title=spec["title"],
                content={"layout": "composed", "spec": dict(spec)},
                speaker_notes="Speaker notes.",
            )
            db.session.add(sl)
            slides.append(sl)
        db.session.commit()

        # Attach hero image to title slide so masked/hero rendering paths execute end to end
        visuals.attach_image(slides[0], hero_img, flag=True)
        db.session.commit()

        scenes = adapter.build_scenes(p)
        assert len(scenes) == 5

        for slide_idx, sc in enumerate(scenes, start=1):
            assert_no_text_overlap(sc)
            w_lim = float(sc.get("w", 13.333))
            h_lim = float(sc.get("h", 7.5))
            for item in sc["items"]:
                if item.get("k") != "text" or not str(item.get("text") or "").strip():
                    continue
                x0, y0, x1, y1 = _text_bbox(item)
                assert x0 >= -0.05 and y0 >= -0.05, f"{theme_id} slide {slide_idx} text out of top/left bounds: {item['text']!r} {(x0, y0)}"
                assert x1 <= w_lim + 0.12 and y1 <= h_lim + 0.12, f"{theme_id} slide {slide_idx} text out of bottom/right bounds: {item['text']!r} {(x1, y1)}"
                assert item.get("font") in allowed_fonts, f"{theme_id} slide {slide_idx} unexpected font: {item.get('font')}"

        fitz = pytest.importorskip("fitz", reason="PyMuPDF (fitz) is required for PDF-to-PNG golden rendering")
        pytest.importorskip("reportlab", reason="reportlab is required for PDF rendering")
        from services import exporter, visual_quality_checker

        pdf_bytes = exporter.export_pdf(p)
        assert pdf_bytes.startswith(b"%PDF")
        rendered = visual_quality_checker.render_presentation_slides_to_images(p)
        assert len(rendered) == 5
        for page_info in rendered:
            with Image.open(io.BytesIO(page_info["image_bytes"])) as png_im:
                assert png_im.format == "PNG"
                assert page_info["width"] >= 960 and page_info["height"] >= 540
                extrema = png_im.convert("RGB").getextrema()
                assert any(lo < hi for lo, hi in extrema), f"{theme_id} slide {page_info['slide_number']} rendered blank"
        with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
            assert len(doc) == 5


def test_vibrant_retro_modern_title_without_image_has_no_placeholder_card():
    from services.deck.solver import build_scene

    spec = {
        "kind": "title",
        "kicker": "Creator Story",
        "title": "Tell Stories That Stick",
        "tagline": "Expressive visual systems built for modern presenters.",
        "blocks": [],
    }
    sc = build_scene(spec, "vibrant_retro_modern", idx=0, total=5, deck_title="Creator Deck")
    assert_no_text_overlap(sc)

    hero_texts = [it for it in sc["items"] if it.get("k") == "text" and float(it.get("y", 0)) < 6.5]
    assert not any("slides" in str(it.get("text", "")).lower() for it in hero_texts), (
        f"Unexpected 'slides' placeholder text in hero panel: {hero_texts}"
    )
    title_items = [it for it in hero_texts if "Tell Stories" in str(it.get("text", ""))]
    assert title_items and float(title_items[0]["w"]) >= 9.0, "Expected full-width title when no photo is present"

    footer_slide_count = [
        it for it in sc["items"]
        if it.get("k") == "text" and float(it.get("y", 0)) >= 6.7 and "5 slides" in str(it.get("text", "")).lower()
    ]
    assert footer_slide_count and float(footer_slide_count[0]["size"]) <= 13


def test_section_slides_are_distinct_across_three_new_themes():
    from services.deck.solver import build_scene

    spec = {
        "kind": "section",
        "kicker": "Executive Clarity",
        "title": "Regional Capacity Milestones",
        "tagline": "Three grid deployments shipping ahead of schedule in 2026.",
        "blocks": [],
    }
    themes = ("editorial_luxury", "bold_dark_tech", "vibrant_retro_modern")
    bg_fills = {}
    item_kinds = {}

    for tid in themes:
        sc = build_scene(spec, tid, idx=1, total=5, deck_title="Grid Deck")
        assert_no_text_overlap(sc)
        bg_rects = [it for it in sc["items"] if it.get("k") == "rect" and float(it.get("w", 0)) >= 13.0]
        assert bg_rects, f"{tid} missing full-bleed background rect"
        bg_fills[tid] = bg_rects[0].get("fill")
        item_kinds[tid] = {it.get("k") for it in sc["items"]}

        # Kicker rule (Task 13): small label <= 14pt, never the big number
        kicker_items = [it for it in sc["items"] if it.get("k") == "text" and "EXECUTIVE CLARITY" in str(it.get("text", "")).upper()]
        assert kicker_items and float(kicker_items[0]["size"]) <= 14
        num_items = [it for it in sc["items"] if it.get("k") == "text" and str(it.get("text", "")).strip() == "02"]
        assert num_items and float(num_items[0]["size"]) >= 48

    # All 3 themes must have distinct background colours and distinct item kind sets
    assert len(set(bg_fills.values())) == 3, f"Section backgrounds should differ: {bg_fills}"
    assert "line" in item_kinds["editorial_luxury"]
    assert "ellipse" in item_kinds["bold_dark_tech"]
    assert len({frozenset(v) for v in item_kinds.values()}) == 3, f"Item kind sets should differ: {item_kinds}"


@pytest.mark.parametrize("theme_id", ("editorial_luxury", "bold_dark_tech", "vibrant_retro_modern"))
def test_short_three_cards_are_vertically_centered_and_readable(theme_id):
    from services.deck.solver import Ctx, _frame, build_scene

    spec = {
        "kind": "content",
        "kicker": "Grid Impact",
        "title": "Utility storage costs fell sharply across three grids",
        "blocks": [{"type": "cards", "items": [
            {"title": "ERCOT", "body": "Added 4.2 GW in 2024."},
            {"title": "CAISO", "body": "Curtailment fell 19% YoY."},
            {"title": "Arizona", "body": "Cut diesel peakers 31%."},
        ]}],
    }
    t = resolve_theme(theme_id)
    probe = Ctx(t=t, idx=2, total=5, deck_title="Grid Deck")
    _, content_y, _, content_h = _frame(probe, spec["title"], "", spec["kicker"])
    content_center = content_y + content_h / 2.0

    sc = build_scene(spec, theme_id, idx=2, total=5, deck_title="Grid Deck")
    assert_no_text_overlap(sc)

    # Locate the 3 card body/title text items (inside content area)
    card_rects = [
        it for it in sc["items"]
        if it.get("k") == "rect"
        and float(it.get("y", 0)) >= content_y - 0.05
        and float(it.get("y", 0)) + float(it.get("h", 0)) <= content_y + content_h + 0.05
        and float(it.get("h", 0)) >= 0.85
        and float(it.get("w", 0)) >= 2.5
    ]
    assert len(card_rects) >= 3, f"Expected 3 card rects for {theme_id}, found {len(card_rects)}"
    top_y = min(float(it["y"]) for it in card_rects)
    bot_y = max(float(it["y"]) + float(it["h"]) for it in card_rects)
    group_center = (top_y + bot_y) / 2.0
    assert abs(group_center - content_center) <= 0.10 * content_h, (
        f"{theme_id} card group center {group_center:.2f} not within 10% of content center {content_center:.2f} (h={content_h:.2f})"
    )

    body_texts = [
        it for it in sc["items"]
        if it.get("k") == "text" and any(k in str(it.get("text", "")) for k in ("4.2 GW", "19%", "31%"))
    ]
    assert len(body_texts) == 3
    for bt in body_texts:
        assert 16 <= float(bt["size"]) <= 22, f"Body size out of [16, 22]: {bt['size']}"
