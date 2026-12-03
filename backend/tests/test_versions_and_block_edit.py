"""Tests for full PresentationVersion snapshots, version listing/restore API, and structured block editing."""
import pytest

from app import create_app
from database import db
from models import Presentation, PresentationVersion, Slide, User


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


def test_edit_composed_blocks_and_version_restore_flow(app):
    with app.test_client() as client:
        login = client.post("/api/auth/dev-login", json={"email": "versions@test.com"}).get_json()["data"]
        headers = {"Authorization": f"Bearer {login['token']}"}
        uid = login["user"]["id"]

        with app.app_context():
            p = Presentation(user_id=uid, title="Original Deck", settings={"theme": "swiss_minimal"})
            db.session.add(p)
            db.session.flush()
            db.session.add(
                Slide(
                    presentation_id=p.id,
                    position=1,
                    title="Strategy Overview",
                    content={
                        "layout": "composed",
                        "spec": {
                            "kind": "content",
                            "title": "Strategy Overview",
                            "blocks": [
                                {
                                    "type": "cards",
                                    "items": [
                                        {"title": "Phase A", "body": "Initial plan"},
                                        {"title": "Phase B", "body": "Scale out"},
                                    ],
                                }
                            ],
                        },
                        "bullets": [{"text": "Phase A: Initial plan", "source_ids": []}, {"text": "Phase B: Scale out", "source_ids": []}],
                    },
                    speaker_notes="Original notes",
                )
            )
            db.session.commit()
            from tools.draft import _snapshot
            _snapshot(p, "deck generated")
            db.session.commit()
            pid = p.id

        # 1. Edit composed blocks via /api/presentation/edit
        edit_res = client.post(
            "/api/presentation/edit",
            headers=headers,
            json={
                "presentation_id": pid,
                "action": "edit_slide",
                "slide_position": 1,
                "title": "Updated Strategy",
                "blocks": [
                    {
                        "type": "cards",
                        "items": [
                            {"title": "Phase A Updated", "body": "Faster rollout"},
                            {"title": "Phase B Updated", "body": "Global scale"},
                        ],
                    }
                ],
            },
        )
        assert edit_res.status_code == 200
        edited_slide = edit_res.get_json()["data"]["slides"][0]
        assert edited_slide["title"] == "Updated Strategy"
        assert edited_slide["content"]["spec"]["blocks"][0]["type"] == "cards"
        assert edited_slide["content"]["spec"]["blocks"][0]["items"][0]["title"] == "Phase A Updated"

        # 2. List versions -> baseline + edit snapshot are both restorable
        ver_res = client.get(f"/api/presentation/{pid}/versions", headers=headers)
        assert ver_res.status_code == 200
        versions = ver_res.get_json()["data"]["versions"]
        assert len(versions) >= 2
        assert all(v["restorable"] is True for v in versions)
        v1 = next(v for v in versions if v["version_number"] == 1)

        # 3. Restore to v1 -> brings back Original Title and Phase A
        rest_res = client.post(f"/api/presentation/{pid}/versions/{v1['id']}/restore", headers=headers)
        assert rest_res.status_code == 200
        restored_slide = rest_res.get_json()["data"]["slides"][0]
        assert restored_slide["title"] == "Strategy Overview"
        assert restored_slide["content"]["spec"]["blocks"][0]["items"][0]["title"] == "Phase A"

        # 4. Legacy metadata-only version cannot be restored cleanly (400)
        with app.app_context():
            meta_v = PresentationVersion(
                presentation_id=pid,
                version_number=99,
                reason="legacy",
                snapshot={"title": "Original Deck", "slides": 1},
            )
            db.session.add(meta_v)
            db.session.commit()
            meta_vid = meta_v.id

        bad_rest = client.post(f"/api/presentation/{pid}/versions/{meta_vid}/restore", headers=headers)
        assert bad_rest.status_code == 400
