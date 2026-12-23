"""Tests for shared visuals.attach_image helper, auto_populate_visuals tool, solver image placement, and agent prompt rules."""
import pytest

from agents import agent, registry
from agents.registry import ToolContext
from app import create_app
from database import db
from models import Presentation, Slide, User
from services.deck import adapter, visuals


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


def _composed_slide(pid, pos, title, blocks=None, img=None):
    spec = {
        "kind": "title" if pos == 1 else "content",
        "title": title,
        "blocks": blocks if blocks is not None else [{"type": "bullets", "items": ["Fact one", "Fact two"]}],
        "visual_plan": "photo" if img else "none",
    }
    if img:
        spec["image"] = img
    content = {"layout": "composed", "spec": spec}
    if img:
        content["image"] = img
    return Slide(presentation_id=pid, position=pos, title=title, content=content)


def test_auto_populate_visuals_params_scene_and_reporting(app, monkeypatch):
    monkeypatch.delenv("UNSPLASH_ACCESS_KEY", raising=False)
    monkeypatch.delenv("PEXELS_API_KEY", raising=False)

    with app.app_context():
        u = User(email="vis_tool@test.com")
        db.session.add(u)
        db.session.flush()
        p = Presentation(user_id=u.id, title="Renewable Energy", settings={"theme": "swiss_minimal"})
        db.session.add(p)
        db.session.flush()

        existing_img = {"url": "https://cdn.example.com/existing.jpg", "source": "Unsplash", "artist": "Alice"}
        s1 = _composed_slide(p.id, 1, "Renewable Energy Title", blocks=[])
        s2 = _composed_slide(p.id, 2, "Solar Farms", img=existing_img)
        s3 = _composed_slide(
            p.id,
            3,
            "Grid Capacity Chart",
            blocks=[
                {
                    "type": "chart",
                    "kind": "bar",
                    "title": "GW Installed",
                    "labels": ["2024", "2025"],
                    "series": [{"name": "Solar", "values": [120, 180]}],
                    "unit": "GW",
                    "source": "IEA",
                }
            ],
        )
        s4 = _composed_slide(p.id, 4, "Obscure Topic Without Photo")
        db.session.add_all([s1, s2, s3, s4])
        db.session.commit()

        queries_seen = []
        subjects_seen = []

        def fake_pick(message, query, topic, used_urls, user_id, subject="", diag=None):
            subjects_seen.append(subject)
            queries_seen.append((message, query, set(used_urls)))
            if "Obscure" in message:
                return None
            idx = len(queries_seen)
            return {
                "url": f"https://cdn.example.com/photo_{idx}.jpg",
                "source": "Wikimedia",
                "artist": "Bob Photographer",
                "title": query,
            }

        monkeypatch.setattr(visuals, "pick_image", fake_pick)
        ctx = ToolContext(user_id=u.id)

        # 1. Default targets every slide without an image (cover included); slide 2 keeps its image silently;
        #    slide 3 gets chart+photo; slide 4 returns no_relevant_image_found
        res1 = registry.execute("auto_populate_visuals", {"presentation_id": p.id, "query": "utility solar array"}, ctx)
        assert res1["ok"] is True
        assert res1["enriched_slides"] == 2
        assert "Image search is limited: add UNSPLASH_ACCESS_KEY and PEXELS_API_KEY" in res1.get("warning", "")
        by_pos1 = {row["slide_number"]: row for row in res1["slides"]}
        assert by_pos1[1]["status"] == "added"
        assert 2 not in by_pos1  # untouched: it already had an image and no replace was asked for
        assert subjects_seen and all(sj == "utility solar array" for sj in subjects_seen)
        assert by_pos1[3]["status"] == "added"
        assert by_pos1[3]["source"] == "Wikimedia"
        assert by_pos1[3]["credit"] == "Bob Photographer"
        assert by_pos1[4]["status"] == "no_relevant_image_found"

        # Query override passed to pick_image and existing URL never reused
        assert all(q == "utility solar array" for _, q, _ in queries_seen)
        assert "https://cdn.example.com/existing.jpg" in queries_seen[0][2]

        # Scene built for composed chart slide 3 contains an image item AND a chart item
        db.session.expire_all()
        p_fresh = db.session.get(Presentation, p.id)
        scenes = adapter.build_scenes(p_fresh)
        s3_items = scenes[2]["items"]
        assert any(it["k"] == "image" for it in s3_items)
        assert any(it["k"] == "chart" for it in s3_items)
        s4_row = Slide.query.filter_by(presentation_id=p.id, position=4).first()
        assert not (s4_row.content or {}).get("image")

        # 2. slide_numbers limits scope and replace_existing=True replaces slide 2's image
        res2 = registry.execute(
            "auto_populate_visuals",
            {"presentation_id": p.id, "slide_numbers": [2], "replace_existing": True},
            ctx,
        )
        by_pos2 = {row["slide_number"]: row for row in res2["slides"]}
        assert list(by_pos2.keys()) == [2]
        assert by_pos2[2]["status"] == "added"
        s2_fresh = Slide.query.filter_by(presentation_id=p.id, position=2).first()
        assert s2_fresh.content["image"]["url"] != existing_img["url"]
        assert s2_fresh.content["spec"]["image"]["url"] == s2_fresh.content["image"]["url"]
        assert s2_fresh.content["spec"]["visual_plan"] == "photo"


def test_select_slide_visual_route_and_agent_prompt_rules(app):
    # Tool schema declaration builds without error
    decls = registry.declarations()
    auto_decl = next(d for d in decls if d.name == "auto_populate_visuals")
    assert auto_decl is not None

    with app.test_client() as client:
        login = client.post("/api/auth/dev-login", json={"email": "route_vis@test.com"}).get_json()["data"]
        headers = {"Authorization": f"Bearer {login['token']}"}
        uid = login["user"]["id"]

        with app.app_context():
            p = Presentation(user_id=uid, title="Select Route Deck", settings={"theme": "linear_dark"})
            db.session.add(p)
            db.session.flush()
            db.session.add(_composed_slide(p.id, 1, "Cover", blocks=[]))
            db.session.add(_composed_slide(p.id, 2, "Market Growth"))
            db.session.commit()
            pid = p.id

            prompt = agent.build_system_prompt(uid, pid)
            assert "auto_populate_visuals" in prompt
            assert "generate_chart" in prompt
            assert "generate_diagram" in prompt
            assert "source_ref" in prompt
            assert "no_relevant_image_found" in prompt

        sel = client.post(
            f"/api/presentation/{pid}/slide/2/visual/select",
            headers=headers,
            json={"image": {"url": "https://images.unsplash.com/photo-1?w=800", "alt": "Market"}},
        )
        assert sel.status_code == 200
        body = sel.get_json()["data"]
        assert body["content"]["layout"] == "composed"
        assert body["content"]["image"]["url"] == "https://images.unsplash.com/photo-1?w=800"
        assert body["content"]["spec"]["image"]["url"] == "https://images.unsplash.com/photo-1?w=800"
        assert body["content"]["spec"]["visual_plan"] == "photo"
        assert any(it["k"] == "image" for it in body["scene"]["items"])
