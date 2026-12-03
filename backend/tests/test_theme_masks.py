"""Task 14 tests: creative image masks (arch, diagonal, blob, polaroid), asset storage, and theme title signatures."""
import io
import zipfile

import pytest
from PIL import Image

from agents import registry
from agents.registry import ToolContext
from app import create_app
from database import db
from models import Presentation, Slide, User, VisualAsset
from services import storage
from services.deck import adapter, image_masks, images, render_gslides, render_pdf, render_pptx, visuals
from services.deck.solver import build_scene
from services.deck.validators import assert_no_text_overlap


def _sample_png_bytes(w: int = 320, h: int = 240, color=(190, 90, 60, 255)) -> bytes:
    buf = io.BytesIO()
    im = Image.new("RGBA", (w, h), color)
    im.save(buf, format="PNG")
    return buf.getvalue()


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


@pytest.mark.parametrize(
    "mask_type,transparent_corners",
    [
        ("arch", [(0, 0), (-1, 0)]),
        ("diagonal", [(0, 0), (-1, -1)]),
        ("blob", [(0, 0), (-1, 0), (0, -1), (-1, -1)]),
        ("polaroid", [(0, 0), (-1, 0), (0, -1), (-1, -1)]),
    ],
)
def test_apply_mask_bytes_outputs_rgba_with_transparent_corners(mask_type, transparent_corners):
    raw = _sample_png_bytes()
    out_bytes = image_masks.apply_mask_bytes(raw, mask_type)
    with Image.open(io.BytesIO(out_bytes)) as im:
        assert im.format == "PNG"
        assert im.mode == "RGBA"
        w, h = im.size
        assert w > 0 and h > 0
        for cx, cy in transparent_corners:
            px = (w + cx) if cx < 0 else cx
            py = (h + cy) if cy < 0 else cy
            assert im.getpixel((px, py))[3] == 0, f"{mask_type}: expected transparent corner at {(px, py)}"
        # Center of masked image remains opaque
        assert im.getpixel((w // 2, h // 2))[3] > 200
        if mask_type == "diagonal":
            # Verify bright cyan neon rim pixel exists along the polygon border
            mid_top = im.getpixel((int(w * 0.65), 1))
            assert mid_top[2] > 200 and mid_top[3] > 200


def test_theme_masking_lifecycle_scene_and_exporters(app):
    raw = _sample_png_bytes(400, 300, (180, 95, 55, 255))

    with app.app_context():
        u = User(email="masks@test.com")
        db.session.add(u)
        db.session.flush()

        skey, prov = storage.save_asset_file(u.id, "hero.png", raw, "image/png")
        asset = VisualAsset(
            user_id=u.id,
            filename="hero.png",
            original_filename="hero.png",
            file_type="png",
            mime_type="image/png",
            size_bytes=len(raw),
            content_hash="raw_hero_hash",
            storage_key=skey,
            storage_provider=prov,
            width=400,
            height=300,
            aspect_ratio=1.333,
        )
        db.session.add(asset)
        db.session.flush()
        orig_url = storage.absolute_asset_url(storage.build_secure_asset_url(asset.id, u.id))
        orig_img = {"url": orig_url, "asset_id": asset.id, "title": "Studio Hero", "source": "User Uploads"}

        p = Presentation(user_id=u.id, title="Design That Moves People", settings={"theme": "editorial_luxury"})
        db.session.add(p)
        db.session.flush()

        s1 = Slide(
            presentation_id=p.id,
            position=1,
            title="Design That Moves People",
            content={"layout": "composed", "spec": {"kind": "title", "kicker": "Brand Strategy", "title": "Design That Moves People", "tagline": "Calm whitespace and emotional storytelling.", "blocks": []}},
        )
        s2 = Slide(
            presentation_id=p.id,
            position=2,
            title="Creator Workflow",
            content={"layout": "composed", "spec": {"kind": "content", "kicker": "Process", "title": "Creator Workflow Overview", "blocks": [{"type": "cards", "items": [{"title": "Draft", "body": "24% faster ideation in Q1"}, {"title": "Ship", "body": "38% higher deck completion"}]}]}},
        )
        db.session.add_all([s1, s2])
        db.session.commit()

        # 1. Attaching in editorial_luxury creates an "arch" masked VisualAsset & retains original_image
        visuals.attach_image(s1, orig_img, flag=True)
        visuals.attach_image(s2, orig_img, flag=True)
        db.session.commit()

        c1 = s1.content
        assert c1["original_image"]["url"] == orig_url
        assert c1["image"]["mask"] == "arch"
        assert "/api/assets/" in c1["image"]["url"] and "token=" in c1["image"]["url"]
        assert c1["image"]["url"] != orig_url

        # Scene has masked arch image + italic highlight pill in editorial_luxury title
        scenes = adapter.build_scenes(p)
        sc1 = scenes[0]
        assert_no_text_overlap(sc1)
        img_items = [it for it in sc1["items"] if it.get("k") == "image"]
        assert len(img_items) == 1
        assert img_items[0]["src"]["mask"] == "arch"
        assert img_items[0]["fit"] == "contain"
        italic_items = [it for it in sc1["items"] if it.get("k") == "text" and it.get("italic")]
        assert len(italic_items) == 1

        # Editorial luxury without image: clean typographic title slide, NO placeholder circles
        sc_no_img = build_scene(
            {"kind": "title", "kicker": "Editorial", "title": "Design That Moves People", "tagline": "Clean type.", "blocks": []},
            "editorial_luxury",
            idx=0,
            total=4,
        )
        assert_no_text_overlap(sc_no_img)
        assert not [it for it in sc_no_img["items"] if it.get("k") == "ellipse"]
        assert any(it.get("k") == "text" and it.get("italic") for it in sc_no_img["items"])

        # 2. Check all exporters preserve RGBA transparency & masked image URLs
        # PPTX stores RGBA PNG bytes inside ppt/media/
        pptx_bytes = render_pptx.scenes_to_pptx(scenes, p.title, owner_user_id=u.id)
        with zipfile.ZipFile(io.BytesIO(pptx_bytes)) as zf:
            media = [n for n in zf.namelist() if n.startswith("ppt/media/")]
            assert len(media) >= 1
            with Image.open(io.BytesIO(zf.read(media[0]))) as emb:
                assert emb.format == "PNG"
                assert emb.mode == "RGBA"
                assert emb.getpixel((0, 0))[3] == 0

        # PDF exports cleanly with masked RGBA image
        pdf_bytes = render_pdf.scenes_to_pdf(scenes, p.title, owner_user_id=u.id)
        assert pdf_bytes.startswith(b"%PDF") and len(pdf_bytes) > 1000

        # Google Slides emits createImage referencing signed masked URL
        reqs, _, nr = render_gslides.deck_requests(scenes, backend_url="https://api.example.com", owner_user_id=u.id)
        assert nr == []
        g_urls = [r["createImage"]["url"] for r in reqs if "createImage" in r]
        assert any(c1["image"]["asset_id"] in u_g for u_g in g_urls)

        # 3. Theme switches re-mask from unmasked original_image without double-masking
        ctx = ToolContext(user_id=u.id)
        registry.execute("apply_design_theme", {"presentation_id": p.id, "theme": "bold_dark_tech"}, ctx)
        db.session.expire_all()
        s1_bdt = Slide.query.filter_by(presentation_id=p.id, position=1).first()
        assert s1_bdt.content["image"]["mask"] == "diagonal"
        assert s1_bdt.content["original_image"]["url"] == orig_url

        registry.execute("apply_design_theme", {"presentation_id": p.id, "theme": "vibrant_retro_modern"}, ctx)
        db.session.expire_all()
        s1_vrm = Slide.query.filter_by(presentation_id=p.id, position=1).first()
        s2_vrm = Slide.query.filter_by(presentation_id=p.id, position=2).first()
        assert s1_vrm.content["image"]["mask"] == "blob"
        assert s2_vrm.content["image"]["mask"] == "polaroid"

        registry.execute("apply_design_theme", {"presentation_id": p.id, "theme": "swiss_minimal"}, ctx)
        db.session.expire_all()
        s1_sw = Slide.query.filter_by(presentation_id=p.id, position=1).first()
        assert s1_sw.content["image"]["url"] == orig_url
        assert "mask" not in s1_sw.content["image"]


def test_masked_asset_excluded_from_library_and_quota_but_loads_via_signed_url_and_cleans_up(app):
    """Task 17d: masked_* derived assets are hidden from /api/assets & quota, serve via signed URL, and clean up."""
    from routes.assets import user_asset_quota_bytes
    from services.deck import visuals
    from services import storage
    from utils.http import _serializer

    with app.app_context():
        u = User(email="mask_cleanup@test.com")
        db.session.add(u)
        db.session.flush()

        # Upload 1 normal user photo
        buf = io.BytesIO(); Image.new('RGB', (400, 300), (190, 90, 60)).save(buf, format='PNG'); raw_png = buf.getvalue()
        skey, prov = storage.save_asset_file(u.id, "user_photo.png", raw_png, "image/png")
        orig_asset = VisualAsset(
            user_id=u.id,
            filename="user_photo.png",
            original_filename="user_photo.png",
            file_type="png",
            mime_type="image/png",
            size_bytes=len(raw_png),
            content_hash="orig_mask_cleanup_hash",
            storage_key=skey,
            storage_provider=prov,
            width=400,
            height=300,
            aspect_ratio=1.333,
            visual_category="general",
        )
        db.session.add(orig_asset)
        db.session.flush()
        orig_url = storage.absolute_asset_url(storage.build_secure_asset_url(orig_asset.id, u.id))

        p = Presentation(user_id=u.id, title="Cleanup Deck", settings={"theme": "editorial_luxury"})
        db.session.add(p)
        db.session.flush()
        sl = Slide(
            presentation_id=p.id,
            position=1,
            title="Hero",
            content={"layout": "composed", "spec": {"kind": "title", "title": "Hero", "blocks": []}},
        )
        db.session.add(sl)
        db.session.commit()

        visuals.attach_image(sl, {"url": orig_url, "asset_id": orig_asset.id, "title": "Hero"}, flag=True)
        db.session.commit()

        masked_asset_id = sl.content["image"]["asset_id"]
        masked_url = sl.content["image"]["url"]
        assert masked_asset_id != orig_asset.id
        masked_row = db.session.get(VisualAsset, masked_asset_id)
        assert masked_row is not None and masked_row.visual_category == "masked_arch"

        # 1. Quota excludes derived masked asset
        assert user_asset_quota_bytes(u.id) == len(raw_png)

        # 2. GET /api/assets excludes derived masked asset
        client = app.test_client()
        auth_h = {"Authorization": f"Bearer {_serializer().dumps({'uid': u.id})}"}
        r_list = client.get("/api/assets", headers=auth_h)
        assert r_list.status_code == 200
        listed_ids = [item["id"] for item in r_list.get_json()["data"]]
        assert orig_asset.id in listed_ids
        assert masked_asset_id not in listed_ids

        # 3. Signed asset URL still loads the masked PNG cleanly (even without Bearer header)
        rel_signed = masked_url.split("/api/assets/", 1)[1]
        r_view = client.get(f"/api/assets/{rel_signed}")
        assert r_view.status_code == 200
        assert r_view.mimetype == "image/png"
        assert r_view.data.startswith(b"\x89PNG")

        # 4. Switching theme to swiss_minimal makes the arch mask obsolete and deletes it
        p.settings = {**(p.settings or {}), "theme": "swiss_minimal"}
        visuals.remask_presentation_images(p, flag=True)
        db.session.commit()
        assert db.session.get(VisualAsset, masked_asset_id) is None
        assert db.session.get(VisualAsset, orig_asset.id) is not None

        # 5. Deleting presentation cleans up derived assets
        p.settings = {**(p.settings or {}), "theme": "bold_dark_tech"}
        visuals.remask_presentation_images(p, flag=True)
        db.session.commit()
        diag_id = sl.content["image"]["asset_id"]
        assert db.session.get(VisualAsset, diag_id) is not None
        deleted = visuals.cleanup_presentation_derived_assets(p)
        db.session.delete(p)
        db.session.commit()
        assert deleted == 1
        assert db.session.get(VisualAsset, diag_id) is None
        assert db.session.get(VisualAsset, orig_asset.id) is not None
