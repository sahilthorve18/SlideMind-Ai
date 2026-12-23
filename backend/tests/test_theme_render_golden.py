"""Task 16: Golden render tests across new and existing themes (no AI calls)."""
import io
from pathlib import Path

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


def _make_gradient_shapes_photo(width: int = 800, height: int = 600) -> bytes:
    """Generate a vivid gradient + geometric shapes test photo (distinct from all 3 theme backgrounds)."""
    from PIL import ImageDraw

    im = Image.new("RGBA", (width, height), (20, 140, 110, 255))
    px = im.load()
    for y in range(height):
        for x in range(width):
            r = int(20 + 170 * (x / max(width - 1, 1)))
            g = int(140 - 70 * (y / max(height - 1, 1)))
            b = int(120 + 115 * (y / max(height - 1, 1)))
            px[x, y] = (r, g, b, 255)
    draw = ImageDraw.Draw(im)
    draw.ellipse([120, 90, 420, 390], fill=(235, 195, 45, 255), outline=(255, 255, 255, 255), width=6)
    draw.rectangle([420, 170, 700, 470], fill=(215, 55, 125, 255), outline=(255, 240, 180, 255), width=6)
    draw.polygon([(260, 480), (500, 120), (680, 500)], outline=(40, 240, 210, 255), width=5)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def _hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def _rgb_dist(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2) ** 0.5


def _expected_transparent_corners(mask_type: str) -> list[str]:
    if mask_type == "arch":
        return ["tl", "tr"]
    if mask_type == "diagonal":
        return ["tl", "br"]
    return ["tl", "tr", "bl", "br"]


def test_new_themes_real_photo_masks_and_rendered_corners(app, tmp_path):
    """Task 17e: verify masked RGBA corners, scene original_url, rendered background corners, and save title PNGs."""
    pytest.importorskip("fitz", reason="PyMuPDF (fitz) is required for PDF-to-PNG golden rendering")
    pytest.importorskip("reportlab", reason="reportlab is required for PDF rendering")
    from services import visual_quality_checker

    new_themes = ("editorial_luxury", "bold_dark_tech", "vibrant_retro_modern")
    photo_bytes = _make_gradient_shapes_photo()
    saved_paths = {}

    with app.app_context():
        for theme_id in new_themes:
            t = resolve_theme(theme_id)
            u = User(email=f"golden_photo_{theme_id}@test.com")
            db.session.add(u)
            db.session.flush()

            skey, prov = storage.save_asset_file(u.id, f"photo_{theme_id}.png", photo_bytes, "image/png")
            orig_asset = VisualAsset(
                user_id=u.id,
                filename=f"photo_{theme_id}.png",
                original_filename=f"photo_{theme_id}.png",
                file_type="png",
                mime_type="image/png",
                size_bytes=len(photo_bytes),
                content_hash=f"grad_shapes_{theme_id}",
                storage_key=skey,
                storage_provider=prov,
                width=800,
                height=600,
                aspect_ratio=1.333,
                visual_category="general",
            )
            db.session.add(orig_asset)
            db.session.flush()
            orig_url = storage.absolute_asset_url(storage.build_secure_asset_url(orig_asset.id, u.id))
            photo_ref = {"url": orig_url, "asset_id": orig_asset.id, "title": "Gradient Shapes Photo", "source": "User Uploads"}

            p = Presentation(user_id=u.id, title=f"{theme_id} Photo Deck", settings={"theme": theme_id})
            db.session.add(p)
            db.session.flush()

            title_spec = {
                "kind": "title",
                "kicker": "Creative Showcase",
                "title": "Design That Moves People",
                "tagline": "Rich masked imagery rendered cleanly across every theme.",
                "blocks": [],
            }
            content_spec = {
                "kind": "content",
                "kicker": "Visual Study",
                "title": "Masked photography preserves clean slide backgrounds",
                "blocks": [{"type": "bullets", "items": [
                    "ERCOT added 4.2 GW of utility batteries in 2024.",
                    "CAISO daytime curtailment fell 19% year over year.",
                    "Arizona microgrids cut diesel peaker hours by 31%.",
                ]}],
            }
            s_title = Slide(
                presentation_id=p.id,
                position=1,
                title=title_spec["title"],
                content={"layout": "composed", "spec": title_spec},
                speaker_notes="Title slide notes.",
            )
            s_content = Slide(
                presentation_id=p.id,
                position=2,
                title=content_spec["title"],
                content={"layout": "composed", "spec": content_spec},
                speaker_notes="Content slide notes.",
            )
            db.session.add_all([s_title, s_content])
            db.session.commit()

            visuals.attach_image(s_title, photo_ref, flag=True)
            visuals.attach_image(s_content, photo_ref, flag=True)
            db.session.commit()

            scenes = adapter.build_scenes(p)
            assert len(scenes) == 2

            rendered = visual_quality_checker.render_presentation_slides_to_images(p)
            assert len(rendered) == 2

            # Save rendered title-slide PNG in tmp_path
            out_png = tmp_path / f"title_{theme_id}.png"
            out_png.write_bytes(rendered[0]["image_bytes"])
            saved_paths[theme_id] = str(out_png)

            bg_rgb = _hex_to_rgb(t.bg)

            for slide_idx, (sl, sc, page_info) in enumerate(((s_title, scenes[0], rendered[0]), (s_content, scenes[1], rendered[1])), start=1):
                img_items = [it for it in sc["items"] if it.get("k") == "image"]
                assert img_items, f"{theme_id} slide {slide_idx} missing image item in scene"
                img_it = img_items[0]

                # Scene image points to masked URL and preserves original_url
                src_obj = img_it.get("src")
                masked_url = src_obj.get("url") if isinstance(src_obj, dict) else (src_obj or "")
                assert masked_url and masked_url != orig_url
                if isinstance(src_obj, dict):
                    assert src_obj.get("original_url") == orig_url
                assert sl.content["image"].get("original_url") == orig_url
                assert sl.content["image"].get("url", "").split("?")[0] == masked_url.split("?")[0]
                mask_type = sl.content["image"].get("mask")
                assert mask_type in ("arch", "diagonal", "blob", "polaroid")

                # Verify stored masked RGBA PNG has alpha == 0 at expected corners
                masked_asset = db.session.get(VisualAsset, sl.content["image"]["asset_id"])
                assert masked_asset is not None
                masked_raw = storage.read_asset_file(masked_asset.storage_key, masked_asset.storage_provider)
                with Image.open(io.BytesIO(masked_raw)) as mim:
                    assert mim.mode == "RGBA"
                    mw, mh = mim.size
                    corner_coords = {
                        "tl": (2, 2),
                        "tr": (mw - 3, 2),
                        "bl": (2, mh - 3),
                        "br": (mw - 3, mh - 3),
                    }
                    for cname in _expected_transparent_corners(mask_type):
                        cx, cy = corner_coords[cname]
                        assert mim.getpixel((cx, cy))[3] == 0, f"{theme_id} slide {slide_idx} ({mask_type}) corner {cname} not transparent"

                # Verify rendered slide PNG shows slide background at the masked image's transparent corners
                with Image.open(io.BytesIO(page_info["image_bytes"])) as rim:
                    rgb_im = rim.convert("RGB")
                    rw, rh = rgb_im.size
                    sw, sh = float(sc.get("w", 13.333)), float(sc.get("h", 7.5))
                    ix0 = int(round((float(img_it["x"]) / sw) * rw))
                    iy0 = int(round((float(img_it["y"]) / sh) * rh))
                    ix1 = int(round(((float(img_it["x"]) + float(img_it["w"])) / sw) * rw))
                    iy1 = int(round(((float(img_it["y"]) + float(img_it["h"])) / sh) * rh))
                    # Sample 3px inside the image bounding box at each transparent corner
                    render_corners = {
                        "tl": (min(max(ix0 + 3, 0), rw - 1), min(max(iy0 + 3, 0), rh - 1)),
                        "tr": (min(max(ix1 - 4, 0), rw - 1), min(max(iy0 + 3, 0), rh - 1)),
                        "bl": (min(max(ix0 + 3, 0), rw - 1), min(max(iy1 - 4, 0), rh - 1)),
                        "br": (min(max(ix1 - 4, 0), rw - 1), min(max(iy1 - 4, 0), rh - 1)),
                    }
                    for cname in _expected_transparent_corners(mask_type):
                        px_rgb = rgb_im.getpixel(render_corners[cname])
                        dist = _rgb_dist(px_rgb, bg_rgb)
                        assert dist <= 32, (
                            f"{theme_id} slide {slide_idx} ({mask_type}) rendered corner {cname} pixel {px_rgb} "
                            f"does not match slide bg {bg_rgb} (dist={dist:.1f})"
                        )

    assert len(saved_paths) == 3
    for tid, pth in saved_paths.items():
        assert Path(pth).exists() and Path(pth).stat().st_size > 5000


def test_filler_validator_logs_rule_slide_and_truncated_line(caplog):
    """Task 17f: is_generic_filler_line logs slide number, rule name, and line cut to 120 chars at INFO."""
    import logging
    from services.deck.validators import is_generic_filler_line

    long_filler = "Driving strategic impact across teams with seamless alignment " + ("and synergy " * 15)
    with caplog.at_level(logging.INFO, logger="services.deck.validators"):
        rejected = is_generic_filler_line(
            long_filler,
            facts=[{"claim": "Solar battery storage grew in Texas."}],
            user_text="grid storage",
            slide_number=4,
        )
    assert rejected is True
    records = [r for r in caplog.records if r.levelno == logging.INFO and "filler_validator rejected" in r.getMessage()]
    assert records, "Expected INFO log record from filler validator"
    msg = records[-1].getMessage()
    assert "slide=4" in msg
    assert any(rule in msg for rule in ("filler_template_regex", "no_specific_tokens", "no_topic_overlap"))
    # Verify the logged line excerpt is capped at 120 characters
    logged_excerpt = long_filler.strip()[:120]
    assert logged_excerpt in msg
    assert long_filler.strip()[:135] not in msg


NEW_AESTHETIC_THEMES = (
    "organic_botanical",
    "pastel_bento",
    "aurora_saas",
    "broadsheet_press",
    "espresso_chrome",
    "kyoto_matcha",
    "cloud_lilac",
)


def test_seven_new_aesthetic_themes_registered_and_render_cleanly(tmp_path):
    from app import create_app
    from database import db
    from models import Presentation, Slide, User
    from services import design_systems, exporter, slides
    from services.deck import adapter, tokens, visuals
    from tools import draft

    db_file = str(tmp_path / "seven_themes.sqlite3").replace("\\", "/")
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
    })

    sec_bgs = set()
    with app.app_context():
        u = User(email="aesthetic@test.com", name="Designer")
        db.session.add(u)
        db.session.flush()

        for tid in NEW_AESTHETIC_THEMES:
            assert tid in design_systems.DESIGN_SYSTEMS
            assert tid in slides.THEME_STYLES
            assert tid in draft.THEMES
            t = tokens.resolve_theme(tid)
            assert t.id == tid

            p = Presentation(user_id=u.id, title=f"{tid} Deck", settings={"theme": tid})
            db.session.add(p)
            db.session.flush()

            for idx, spec in enumerate([
                {"kind": "title", "kicker": "INTRO", "title": f"{tid} Deck Title", "tagline": "Aesthetic test tagline", "blocks": []},
                {"kind": "section", "kicker": "PART 1", "title": "Core Architecture", "tagline": "Section overview", "blocks": []},
                {"kind": "content", "kicker": "INSIGHTS", "title": "Three clear advantages", "blocks": [
                    {"type": "cards", "items": [
                        {"title": "Clarity", "body": "Focused typography and calm spacing."},
                        {"title": "Contrast", "body": "Balanced palette for readable slides."},
                        {"title": "Craft", "body": "Distinct ornaments and photo masks."},
                    ]}
                ]},
            ], start=1):
                db.session.add(Slide(
                    presentation_id=p.id,
                    position=idx,
                    title=spec["title"],
                    content={"layout": "composed", "spec": spec},
                    speaker_notes="Notes.",
                ))
            db.session.commit()

            scenes = adapter.build_scenes(p)
            assert len(scenes) == 3
            for sc in scenes:
                assert_no_text_overlap(sc)
            sec_bgs.add(scenes[1]["bg"])

            pdf_bytes = exporter.export_pdf(p)
            assert pdf_bytes.startswith(b"%PDF")
            assert len(pdf_bytes) > 2000

            pptx_bytes = exporter.export_pptx(p)
            assert pptx_bytes.startswith(b"PK")
            assert len(pptx_bytes) > 10000

            mask = visuals.theme_mask_for_slide(tid, "title", 1)
            if tid == "broadsheet_press":
                assert mask is None
            else:
                assert mask in ("arch", "blob", "diagonal", "polaroid")

    assert len(sec_bgs) >= 5
