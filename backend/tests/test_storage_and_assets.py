"""Unit & Integration tests for VisualAsset model, persistent storage service,
and secure asset endpoints (Phase 2).
"""
import io
import time
from PIL import Image
import pytest
from app import create_app
from database import db
from models import User, VisualAsset
from services import storage


@pytest.fixture
def app():
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "SECRET_KEY": "test-secret-key-12345",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "STORAGE_PROVIDER": "local",
    })
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


def _make_test_image(width=400, height=300, color="blue", fmt="PNG") -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (width, height), color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _login(client, email="designer@example.com"):
    resp = client.post("/api/auth/dev-login", json={"email": email})
    data = resp.get_json()["data"]
    return data["token"], data["user"]["id"]


# ---------------------------------------------------------------------------
# 1. Storage Operations & Pillow Metadata Inspection
# ---------------------------------------------------------------------------

def test_storage_save_read_delete(app):
    img_bytes = _make_test_image(800, 450, color="green")
    storage_key, provider = storage.save_asset_file("user_123", "test_photo.png", img_bytes, "image/png")

    assert provider == "local"
    assert "user_123" in storage_key

    read_bytes = storage.read_asset_file(storage_key, provider)
    assert read_bytes == img_bytes

    info = storage.inspect_image_bytes(img_bytes)
    assert info["width"] == 800
    assert info["height"] == 450
    assert round(info["aspect_ratio"], 2) == 1.78  # 16:9

    deleted = storage.delete_asset_file(storage_key, provider)
    assert deleted is True


# ---------------------------------------------------------------------------
# 2. Cryptographic Signed URL Tokens (HMAC-SHA256)
# ---------------------------------------------------------------------------

def test_signed_asset_tokens(app):
    asset_id = "asset_xyz_789"
    user_id = "user_abc_123"

    token = storage.generate_signed_asset_token(asset_id, user_id, expires_in_seconds=3600)
    assert token and "." in token

    # Valid token passes
    assert storage.verify_signed_asset_token(asset_id, user_id, token) is True

    # Wrong asset_id fails
    assert storage.verify_signed_asset_token("other_asset", user_id, token) is False

    # Wrong user_id fails
    assert storage.verify_signed_asset_token(asset_id, "other_user", token) is False

    # Tampered signature fails
    tampered = token[:-4] + "zzzz"
    assert storage.verify_signed_asset_token(asset_id, user_id, tampered) is False

    # Expired token fails
    expired_token = storage.generate_signed_asset_token(asset_id, user_id, expires_in_seconds=-10)
    assert storage.verify_signed_asset_token(asset_id, user_id, expired_token) is False


# ---------------------------------------------------------------------------
# 3. Visual Tagging & Categorization
# ---------------------------------------------------------------------------

def test_visual_tagging_heuristics(app):
    logo_bytes = _make_test_image(200, 200, color="white")
    logo_meta = storage.extract_visual_metadata_and_tags(
        "company_acme_logo_vector.png",
        logo_bytes,
        {"width": 200, "height": 200, "aspect_ratio": 1.0},
    )
    assert logo_meta["is_logo"] is True
    assert logo_meta["category"] == "logo"
    assert "logo" in logo_meta["tags"]

    product_meta = storage.extract_visual_metadata_and_tags(
        "solar_inverter_product_hardware.png",
        logo_bytes,
        {"width": 1280, "height": 720, "aspect_ratio": 1.78},
    )
    assert product_meta["is_product"] is True
    assert product_meta["category"] == "product"


# ---------------------------------------------------------------------------
# 4. End-to-End Asset Upload, Listing & Security Enforcement
# ---------------------------------------------------------------------------

def test_asset_endpoints_flow(client, app):
    token, user_id = _login(client, "creator@example.com")
    headers = {"Authorization": f"Bearer {token}"}

    # Upload test image
    img_data = _make_test_image(1280, 720, color="teal")
    upload_resp = client.post(
        "/api/assets/upload",
        data={"file": (io.BytesIO(img_data), "wind_turbine_prototype_product.png", "image/png")},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert upload_resp.status_code == 201
    asset_data = upload_resp.get_json()["data"]
    asset_id = asset_data["id"]

    assert asset_data["width"] == 1280
    assert asset_data["height"] == 720
    assert asset_data["is_product_photo"] is True
    assert "token=" in asset_data["secure_url"]

    # Deduplication test
    dup_resp = client.post(
        "/api/assets/upload",
        data={"file": (io.BytesIO(img_data), "wind_turbine_duplicate.png", "image/png")},
        content_type="multipart/form-data",
        headers=headers,
    )
    assert dup_resp.status_code == 200
    assert dup_resp.get_json()["data"]["duplicate"] is True

    # List assets
    list_resp = client.get("/api/assets", headers=headers)
    assert list_resp.status_code == 200
    assets = list_resp.get_json()["data"]
    assert len(assets) >= 1
    assert any(a["id"] == asset_id for a in assets)

    # Security test: Unauthenticated request without token must fail (401)
    unauth_resp = client.get(f"/api/assets/{asset_id}/view")
    assert unauth_resp.status_code == 401

    # Security test: Other user session without token must fail (401)
    other_token, _ = _login(client, "intruder@example.com")
    forbidden_resp = client.get(f"/api/assets/{asset_id}/view", headers={"Authorization": f"Bearer {other_token}"})
    assert forbidden_resp.status_code == 401

    # Authorized test: Signed token access succeeds
    signed_url = asset_data["secure_url"]
    query_str = signed_url.split("?")[1]
    view_resp = client.get(f"/api/assets/{asset_id}/view?{query_str}")
    assert view_resp.status_code == 200
    assert view_resp.mimetype == "image/png"
    assert view_resp.data == img_data

    # Authorized test: Owner Bearer token succeeds
    owner_view_resp = client.get(f"/api/assets/{asset_id}/view", headers=headers)
    assert owner_view_resp.status_code == 200
    assert owner_view_resp.data == img_data

    # Delete asset
    del_resp = client.delete(f"/api/assets/{asset_id}", headers=headers)
    assert del_resp.status_code == 200

    # Verify deleted
    post_del_resp = client.get(f"/api/assets/{asset_id}/view?{query_str}")
    assert post_del_resp.status_code == 404


def test_slides_image_requests_integration():
    """Verify Google Slides API generator creates createImage requests when an image is present."""
    from services import slides

    slide_dict = {
        "title": "Solar Photovoltaic Tech",
        "bullets": ["High efficiency bifacial cells"],
        "layout": "split_screen",
        "image": {
            "url": "https://example.com/solar_panel.jpg",
            "alt": "Solar panel array",
            "composition": "split_right",
        },
    }

    reqs, ids, nr = slides.slide_requests(1, slide_dict, "modern_light")
    image_ops = [r for r in reqs if "createImage" in r]
    assert len(image_ops) == 1
    assert image_ops[0]["createImage"]["url"] == "https://example.com/solar_panel.jpg"


def test_pptx_and_pdf_image_rendering(app):
    """Verify PPTX and PDF exporter handle split_screen slides with images."""
    from models import Presentation, Slide
    from services import exporter

    with app.app_context():
        user = User(email="exporter@example.com")
        db.session.add(user)
        db.session.commit()

        p = Presentation(title="Renewable Energy Deck", user_id=user.id)
        db.session.add(p)
        db.session.commit()

        s1 = Slide(
            presentation_id=p.id,
            position=1,
            title="Clean Energy Revolution",
            content={"layout": "full_bleed_hero", "bullets": [{"text": "Pioneering the grid of tomorrow"}]},
        )
        s2 = Slide(
            presentation_id=p.id,
            position=2,
            title="Offshore Wind Systems",
            content={
                "layout": "split_screen",
                "bullets": [{"text": "Deepwater turbines harness sustained oceanic winds"}],
                "image": {
                    "url": "https://images.unsplash.com/photo-1466611653911-95081537e5b7?w=800",
                    "alt": "Wind turbine",
                },
            },
        )
        db.session.add_all([s1, s2])
        db.session.commit()

        # PPTX Export
        pptx_bytes = exporter.export_pptx(p)
        assert len(pptx_bytes) > 2000
        assert pptx_bytes[:4] == b"PK\x03\x04"

        # PDF Export
        pdf_bytes = exporter.export_pdf(p)
        assert len(pdf_bytes) > 1000
        assert pdf_bytes[:4] == b"%PDF"


def test_default_asset_url_ttl_24h(app, monkeypatch):
    """Default build_secure_asset_url tokens verify at +23h and expire by +25h."""
    t0 = 1_700_000_000.0
    monkeypatch.setattr(storage.time, "time", lambda: t0)
    with app.app_context():
        url = storage.build_secure_asset_url("asset-ttl-1", "user-ttl-1")
        token = url.split("token=")[1]

        monkeypatch.setattr(storage.time, "time", lambda: t0 + 23 * 3600)
        assert storage.verify_signed_asset_token("asset-ttl-1", "user-ttl-1", token) is True

        monkeypatch.setattr(storage.time, "time", lambda: t0 + 25 * 3600)
        assert storage.verify_signed_asset_token("asset-ttl-1", "user-ttl-1", token) is False


def test_google_fetch_token_ttl_4h(app, monkeypatch):
    """Google-fetch asset URL tokens verify at +3h and expire by +5h."""
    t0 = 1_700_000_000.0
    monkeypatch.setattr(storage.time, "time", lambda: t0)
    with app.app_context():
        url = storage.build_secure_asset_url(
            "asset-g-1",
            "user-g-1",
            expires_in_seconds=storage.GOOGLE_FETCH_TOKEN_TTL_SECONDS,
        )
        token = url.split("token=")[1]

        monkeypatch.setattr(storage.time, "time", lambda: t0 + 3 * 3600)
        assert storage.verify_signed_asset_token("asset-g-1", "user-g-1", token) is True

        monkeypatch.setattr(storage.time, "time", lambda: t0 + 5 * 3600)
        assert storage.verify_signed_asset_token("asset-g-1", "user-g-1", token) is False


def test_preview_refreshes_expired_asset_token_without_mutating_db(app, client, monkeypatch):
    """Preview scene and detail response mint a fresh owner token without altering stored slide.content."""
    from urllib.parse import parse_qs, urlparse
    from models import Presentation, Slide
    from services.deck.adapter import build_scenes

    t0 = 1_700_000_000.0
    monkeypatch.setattr(storage.time, "time", lambda: t0)

    with app.app_context():
        owner = User(email="owner@example.com")
        db.session.add(owner)
        db.session.commit()
        owner_id = owner.id

        asset = VisualAsset(
            user_id=owner_id,
            filename="photo.png",
            original_filename="photo.png",
            file_type="png",
            mime_type="image/png",
            size_bytes=128,
            content_hash="abc123",
            storage_key="assets/owner/photo.png",
            storage_provider="local",
        )
        db.session.add(asset)
        db.session.commit()
        asset_id = asset.id

        expired_url = storage.build_secure_asset_url(asset_id, owner_id, expires_in_seconds=60)
        p = Presentation(title="Preview Deck", user_id=owner_id, settings={"theme": "swiss_minimal"})
        db.session.add(p)
        db.session.commit()
        pid = p.id

        s1 = Slide(
            presentation_id=pid,
            position=1,
            title="Hero",
            content={
                "layout": "composed",
                "image": {"url": expired_url, "alt": "Owner asset"},
                "spec": {
                    "kind": "content",
                    "visual_plan": "photo",
                    "image": {"url": expired_url, "alt": "Owner asset"},
                    "blocks": [
                        {"type": "bullets", "items": ["Key point"]},
                        {"type": "image", "src": {"url": expired_url, "alt": "Inline"}},
                    ],
                },
            },
        )
        db.session.add(s1)
        db.session.commit()

        # Advance time so stored token is expired
        monkeypatch.setattr(storage.time, "time", lambda: t0 + 30 * 3600)
        old_tok = parse_qs(urlparse(expired_url).query)["token"][0]
        assert storage.verify_signed_asset_token(asset_id, owner_id, old_tok) is False

        scenes = build_scenes(p)
        img_items = [it for it in scenes[0]["items"] if it["k"] == "image"]
        assert len(img_items) >= 1
        for it in img_items:
            refreshed = it["src"]["url"]
            assert refreshed.startswith(f"/api/assets/{asset_id}/view?token=")
            new_tok = parse_qs(urlparse(refreshed).query)["token"][0]
            assert new_tok != old_tok
            assert storage.verify_signed_asset_token(asset_id, owner_id, new_tok) is True

        # Stored DB content must remain untouched
        db.session.refresh(s1)
        assert s1.content["image"]["url"] == expired_url
        assert s1.content["spec"]["image"]["url"] == expired_url

    # Also verify HTTP presentation detail endpoint refreshes both content & scene
    login = client.post("/api/auth/dev-login", json={"email": "owner@example.com"}).get_json()["data"]
    resp = client.get(f"/api/presentation/{pid}", headers={"Authorization": f"Bearer {login['token']}"})
    assert resp.status_code == 200
    slide_payload = resp.get_json()["data"]["slides"][0]
    resp_url = slide_payload["content"]["image"]["url"]
    resp_tok = parse_qs(urlparse(resp_url).query)["token"][0]
    with app.app_context():
        assert storage.verify_signed_asset_token(asset_id, owner_id, resp_tok) is True


def test_preview_does_not_sign_foreign_owned_asset(app, monkeypatch):
    """An image URL pointing to another user's VisualAsset must NOT get signed for the deck owner."""
    from urllib.parse import parse_qs, urlparse
    from models import Presentation, Slide
    from services.deck.adapter import build_scenes, refresh_content_asset_urls

    t0 = 1_700_000_000.0
    monkeypatch.setattr(storage.time, "time", lambda: t0)

    with app.app_context():
        deck_owner = User(email="deck_owner@example.com")
        other_user = User(email="other_user@example.com")
        db.session.add_all([deck_owner, other_user])
        db.session.commit()

        foreign_asset = VisualAsset(
            user_id=other_user.id,
            filename="secret.png",
            original_filename="secret.png",
            file_type="png",
            mime_type="image/png",
            size_bytes=128,
            content_hash="def456",
            storage_key="assets/other/secret.png",
            storage_provider="local",
        )
        db.session.add(foreign_asset)
        db.session.commit()

        foreign_url = f"/api/assets/{foreign_asset.id}/view?token=stale-or-foreign"
        p = Presentation(title="Cross Owner Deck", user_id=deck_owner.id, settings={"theme": "swiss_minimal"})
        db.session.add(p)
        db.session.commit()

        slide = Slide(
            presentation_id=p.id,
            position=1,
            title="Foreign Asset",
            content={
                "layout": "composed",
                "image": {"url": foreign_url},
                "spec": {
                    "kind": "content",
                    "visual_plan": "photo",
                    "image": {"url": foreign_url},
                    "blocks": [{"type": "bullets", "items": ["Point"]}],
                },
            },
        )
        db.session.add(slide)
        db.session.commit()

        scenes = build_scenes(p)
        img_items = [it for it in scenes[0]["items"] if it["k"] == "image"]
        assert len(img_items) == 1
        out_url = img_items[0]["src"]["url"]
        tok = parse_qs(urlparse(out_url).query).get("token", [None])[0]
        assert not tok or not storage.verify_signed_asset_token(foreign_asset.id, deck_owner.id, tok)
        assert not tok or not storage.verify_signed_asset_token(foreign_asset.id, other_user.id, tok)

        refreshed_content = refresh_content_asset_urls(slide.content, deck_owner.id)
        content_url = refreshed_content["image"]["url"]
        content_tok = parse_qs(urlparse(content_url).query).get("token", [None])[0]
        assert not content_tok or not storage.verify_signed_asset_token(foreign_asset.id, deck_owner.id, content_tok)


def test_refresh_asset_url_respects_backend_url_and_preserves_absolute_host(app):
    """Relative URL + BACKEND_URL -> absolute; existing absolute keeps host; unset BACKEND_URL stays relative."""
    from services.deck.adapter import refresh_asset_url_for_preview

    with app.app_context():
        app.config["BACKEND_URL"] = "https://api.slidemind.onrender.com/"
        rel_out = refresh_asset_url_for_preview("/api/assets/a1/view?token=old", "u1")
        assert rel_out.startswith("https://api.slidemind.onrender.com/api/assets/a1/view?token=")

        abs_out = refresh_asset_url_for_preview("https://cdn.example.com/api/assets/a1/view?token=old", "u1")
        assert abs_out.startswith("https://cdn.example.com/api/assets/a1/view?token=")

        app.config["BACKEND_URL"] = ""
        unset_out = refresh_asset_url_for_preview("/api/assets/a1/view?token=old", "u1")
        assert unset_out.startswith("/api/assets/a1/view?token=")


def test_asset_list_returns_absolute_secure_url_when_backend_url_set(app, client):
    """GET /api/assets returns absolute secure_url when BACKEND_URL is configured."""
    token, user_id = _login(client, "abs_list@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    app.config["BACKEND_URL"] = "https://api.slidemind.example"

    up = client.post(
        "/api/assets/upload",
        headers=headers,
        data={"file": (io.BytesIO(_make_test_image()), "logo.png", "image/png")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    asset_id = up.get_json()["data"]["id"]

    lst = client.get("/api/assets", headers=headers)
    assert lst.status_code == 200
    items = lst.get_json()["data"]
    assert len(items) == 1
    assert items[0]["secure_url"].startswith(f"https://api.slidemind.example/api/assets/{asset_id}/view?token=")


def test_pptx_google_and_select_resolve_absolute_local_asset_url(app, client):
    """PPTX image_bytes, render_gslides, prompt_safety, and select_slide_visual resolve absolute local URLs."""
    from urllib.parse import parse_qs, urlparse
    from models import Presentation, Slide
    from services.deck import images, render_gslides
    from services.prompt_safety import extract_asset_id_from_url, is_safe_visual_url

    token, owner_id = _login(client, "abs_consumers@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    other_tok, other_id = _login(client, "abs_other@example.com")
    other_headers = {"Authorization": f"Bearer {other_tok}"}

    app.config["BACKEND_URL"] = "https://api.slidemind.test"

    raw_png = _make_test_image(120, 80, "purple")
    up = client.post(
        "/api/assets/upload",
        headers=headers,
        data={"file": (io.BytesIO(raw_png), "abs_photo.png", "image/png")},
        content_type="multipart/form-data",
    )
    assert up.status_code == 201
    asset_data = up.get_json()["data"]
    asset_id = asset_data["id"]
    abs_url = asset_data["secure_url"]
    assert abs_url.startswith(f"https://api.slidemind.test/api/assets/{asset_id}/view?token=")

    assert extract_asset_id_from_url(abs_url) == asset_id
    with app.app_context():
        assert is_safe_visual_url(abs_url) is True
        # PPTX/PDF exporter image resolver resolves bytes from local storage without HTTP
        fetched = images.image_bytes(abs_url, owner_user_id=owner_id)
        assert fetched == raw_png
        assert images.image_bytes(abs_url, owner_user_id=other_id) is None

        # select_slide_visual allows owner's absolute URL and blocks another user's
        p_owner = Presentation(title="Owner Deck", user_id=owner_id, settings={})
        p_other = Presentation(title="Other Deck", user_id=other_id, settings={})
        db.session.add_all([p_owner, p_other])
        db.session.flush()
        db.session.add_all([
            Slide(presentation_id=p_owner.id, position=1, title="S1", content={"layout": "split_screen", "bullets": []}),
            Slide(presentation_id=p_other.id, position=1, title="S1", content={"layout": "split_screen", "bullets": []}),
        ])
        db.session.commit()
        owner_pid, other_pid = p_owner.id, p_other.id

    sel_ok = client.post(
        f"/api/presentation/{owner_pid}/slide/1/visual/select",
        headers=headers,
        json={"image": {"url": abs_url}},
    )
    assert sel_ok.status_code == 200

    sel_idor = client.post(
        f"/api/presentation/{other_pid}/slide/1/visual/select",
        headers=other_headers,
        json={"image": {"url": abs_url}},
    )
    assert sel_idor.status_code == 404

    # Google Slides builder resolves absolute URL back to the right asset id and mints a fresh token
    resolved_gslides = render_gslides._resolve_image_url(
        {"url": abs_url},
        backend_url="https://api.slidemind.test",
        owner_user_id=owner_id,
    )
    assert resolved_gslides is not None
    assert resolved_gslides.startswith(f"https://api.slidemind.test/api/assets/{asset_id}/view?token=")
    g_tok = parse_qs(urlparse(resolved_gslides).query)["token"][0]
    with app.app_context():
        assert storage.verify_signed_asset_token(asset_id, owner_id, g_tok) is True


def test_asset_owner_lookup_exception_fails_closed_with_no_token(app, monkeypatch):
    """If VisualAsset lookup raises, _asset_owner_allows_refresh must fail closed (return False, no token)."""
    from urllib.parse import parse_qs, urlparse
    from services.deck import adapter

    class FailingQuery:
        def filter_by(self, **kwargs):
            raise RuntimeError("DB lookup failure")

    with app.app_context():
        monkeypatch.setattr(VisualAsset, "query", FailingQuery())
        assert adapter._asset_owner_allows_refresh("asset-err-1", "owner-1") is False

        out_url = adapter.refresh_asset_url_for_preview("/api/assets/asset-err-1/view?token=stale", "owner-1")
        parsed = urlparse(out_url)
        assert "token" not in parse_qs(parsed.query)
        assert parsed.path == "/api/assets/asset-err-1/view"


