"""Regression tests for prompt-based presentation editing, composed slide sync, and job cancellation."""
import os

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

import pytest

from agents import agent, registry
from agents.registry import ToolContext
from app import create_app
from database import db
from models import BackgroundJob, Conversation, Message, Presentation, Slide, User
from services import gemini, jobs
from services.deck.adapter import build_scenes
from services.intent_classifier import INTENT_AMBIGUOUS, INTENT_EDIT_PRESENTATION, classify_chat_intent
from tests.test_phase6 import login


@pytest.fixture()
def app():
    a = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "GEMINI_API_KEY": "test-key",
        "JOBS_INLINE": True,
    })
    yield a
    with a.app_context():
        db.drop_all()


def _make_composed_deck(user_id: str) -> Presentation:
    p = Presentation(
        user_id=user_id,
        title="AI Strategy Deck",
        settings={"theme": "swiss_minimal", "pipeline": "composed-v1", "audience": "business_executives", "language": "English", "facts": []},
        status="content_ready",
    )
    db.session.add(p)
    db.session.flush()
    s1 = Slide(
        presentation_id=p.id,
        position=1,
        title="AI Strategy Deck",
        content={"layout": "composed", "spec": {"kind": "title", "tagline": "Q4 Plan", "blocks": [], "visual_plan": "none"}, "bullets": []},
        speaker_notes="Welcome.",
    )
    s2 = Slide(
        presentation_id=p.id,
        position=2,
        title="Three pillars drive operational efficiency",
        content={
            "layout": "composed",
            "spec": {
                "kind": "content",
                "kicker": "Pillars",
                "blocks": [{
                    "type": "cards",
                    "items": [
                        {"title": "Old Card One", "body": "Initial card body one."},
                        {"title": "Old Card Two", "body": "Initial card body two."},
                    ],
                }],
                "visual_plan": "cards",
            },
            "bullets": [{"text": "Old Card One: Initial card body one.", "source_ids": []}],
        },
        speaker_notes="Original notes.",
    )
    db.session.add_all([s1, s2])
    db.session.commit()
    return p


def _scene_texts(scene: dict) -> str:
    return " ".join(it.get("text", "") for it in (scene or {}).get("items", []) if it.get("k") == "text")


def test_get_presentation_tool_returns_composed_blocks(app):
    with app.app_context():
        u = User(email="reader@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        ctx = ToolContext(user_id=u.id, presentation_id=p.id)
        res = registry.execute("get_presentation", {}, ctx)
        assert res["ok"] is True
        assert res["slide_count"] == 2
        assert res["slides"][1]["blocks"][0]["type"] == "cards"
        assert res["slides"][1]["blocks"][0]["items"][0]["title"] == "Old Card One"


def test_edit_existing_slide_replaces_stale_cards_in_scene(app):
    with app.app_context():
        u = User(email="editor@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        ctx = ToolContext(user_id=u.id, presentation_id=p.id)

        res = registry.execute(
            "edit_existing_slide",
            {
                "presentation_id": p.id,
                "slide_number": 2,
                "title": "Updated revenue focus",
                "bullets": ["Enterprise sales grew quickly", "Self-serve onboarding cut churn"],
            },
            ctx,
        )
        assert res["ok"] is True
        db.session.refresh(p)
        scenes = build_scenes(p)
        txt = _scene_texts(scenes[1])
        assert "Updated revenue focus" in txt
        assert "Enterprise sales grew quickly" in txt
        assert "Old Card One" not in txt


def test_respec_slide_tool_accepts_user_numbers_and_updates_scene(app, monkeypatch):
    def fake_json(prompt, system=None, temperature=0.4, model=None, images=None, list_key=None, schema=None):
        return {
            "slides": [{
                "n": 2,
                "kind": "content",
                "title": "Three pricing tiers cover every buyer segment",
                "kicker": "Pricing",
                "visual_plan": "cards",
                "image_query": "",
                "notes": "Walk through Starter, Pro, and Enterprise pricing.",
                "blocks": [{
                    "type": "stat_row",
                    "items": [
                        {"value": "$19", "label": "Starter tier", "note": "Per user monthly"},
                        {"value": "$49", "label": "Pro tier", "note": "Team analytics"},
                        {"value": "$199", "label": "Enterprise tier", "note": "Dedicated SSO"},
                    ],
                }],
            }]
        }

    monkeypatch.setattr(gemini, "generate_json", fake_json)
    with app.app_context():
        u = User(email="respec@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        ctx = ToolContext(user_id=u.id, presentation_id=p.id)

        res = registry.execute(
            "respec_slide",
            {
                "presentation_id": p.id,
                "slide_number": 2,
                "instructions": "Change slide 2 to pricing tiers: Starter $19, Pro $49, Enterprise $199.",
            },
            ctx,
        )
        assert res["ok"] is True
        db.session.refresh(p)
        scenes = build_scenes(p)
        txt = _scene_texts(scenes[1])
        assert "$19" in txt and "$49" in txt and "$199" in txt
        assert "Old Card One" not in txt


def test_add_and_reorder_composed_slides(app):
    with app.app_context():
        u = User(email="reorder@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        ctx = ToolContext(user_id=u.id, presentation_id=p.id)

        add_res = registry.execute(
            "add_slide",
            {
                "presentation_id": p.id,
                "title": "Next steps and launch timeline",
                "blocks": [{"type": "steps", "items": [{"title": "Approve scope", "body": "Sign off budget"}, {"title": "Ship pilot", "body": "Launch to 10 teams"}]}],
            },
            ctx,
        )
        assert add_res["ok"] is True and add_res["slide_count"] == 3
        db.session.refresh(p)
        assert p.slides[2].content["layout"] == "composed"
        assert p.slides[2].content["spec"]["blocks"][0]["type"] == "steps"

        re_res = registry.execute("reorder_slides", {"presentation_id": p.id, "from_position": 3, "to_position": 2}, ctx)
        assert re_res["ok"] is True
        db.session.refresh(p)
        assert [s.title for s in sorted(p.slides, key=lambda x: x.position)] == [
            "AI Strategy Deck",
            "Next steps and launch timeline",
            "Three pillars drive operational efficiency",
        ]


def test_intent_classifier_handles_natural_whole_deck_edits():
    prompts = [
        "Make it shorter and more executive",
        "Rewrite the slides for investors",
        "Add a slide about pricing",
        "Change the tone to be more persuasive",
        "Polish the presentation",
        "Slide 3 is too wordy, shorten it",
    ]
    for msg in prompts:
        res = classify_chat_intent(msg, has_active_presentation=True, active_title="AI Strategy Deck")
        assert res.intent == INTENT_EDIT_PRESENTATION, f"Expected edit for '{msg}', got {res.intent}"

    amb = classify_chat_intent("Slide 3 is too crowded and wordy.", has_active_presentation=True, active_title="AI Strategy Deck")
    assert amb.intent == INTENT_AMBIGUOUS


def test_chat_confirmation_after_ambiguous_critique_triggers_edit(app, monkeypatch):
    with app.test_client() as c:
        h = login(c, "confirm@test.com")
        with app.app_context():
            u = User.query.filter_by(email="confirm@test.com").first()
            p = _make_composed_deck(u.id)
            pid = p.id

        r1 = c.post("/api/chat", json={"message": "The presentation is too technical.", "presentation_id": pid}, headers=h)
        assert r1.status_code == 200
        d1 = r1.get_json()["data"]
        cid = d1["conversation_id"]
        assert "explain" in d1["reply"].lower() or "update" in d1["reply"].lower()

        monkeypatch.setattr("routes.conversations.run_agent", lambda *a, **kw: "Updated slides to be simpler.")
        r2 = c.post("/api/chat", json={"conversation_id": cid, "message": "yes, update it", "presentation_id": pid}, headers=h)
        assert r2.status_code == 200
        d2 = r2.get_json()["data"]
        assert d2.get("kind") == "edit_presentation"


def test_cancel_job_endpoint_and_gemini_fallbacks(app):
    with app.app_context():
        models = gemini.get_model_candidates()
        assert len(models) > 0
        retired_models = {"gemini-" + "2.0-flash", "gemini-" + "2.5-flash-lite", "gemini-" + "2.5-flash"}
        assert not (retired_models & set(models))
        expected_first = app.config.get("GEMINI_MODEL") or "gemini-3.5-flash-lite"
        assert models[0] == expected_first
        assert gemini.FALLBACK_MODELS == [
            "gemini-3.5-flash-lite",
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.1-flash-lite",
        ]

    with app.test_client() as c:
        h = login(c, "cancel@test.com")
        with app.app_context():
            u = User.query.filter_by(email="cancel@test.com").first()
            j = BackgroundJob(user_id=u.id, kind="edit_presentation", status="running", progress=30, payload={})
            db.session.add(j)
            db.session.commit()
            jid = j.id

        r = c.post("/api/presentation/cancel", json={"job_id": jid}, headers=h)
        assert r.status_code == 200
        assert r.get_json()["data"]["status"] == "cancelled"
        with app.app_context():
            assert jobs.is_cancelled(jid) is True
            with pytest.raises(jobs.JobCancelled):
                jobs._record(jid, "respec_slide", "running")


def test_visual_routes_update_composed_spec_and_scene(app):
    with app.test_client() as c:
        h = login(c, "vis@test.com")
        with app.app_context():
            u = User.query.filter_by(email="vis@test.com").first()
            p = _make_composed_deck(u.id)
            pid = p.id

        r_sel = c.post(
            f"/api/presentation/{pid}/slide/2/visual/select",
            json={"image": {"url": "https://images.unsplash.com/photo-12345"}},
            headers=h,
        )
        assert r_sel.status_code == 200
        d_sel = r_sel.get_json()["data"]
        assert d_sel["content"]["spec"]["visual_plan"] == "photo"
        assert d_sel["scene"] is not None

        r_diag = c.post(f"/api/presentation/{pid}/slide/2/visual/switch-diagram", headers=h)
        assert r_diag.status_code == 200
        d_diag = r_diag.get_json()["data"]
        assert d_diag["content"]["spec"]["visual_plan"] == "diagram"
        assert "image" not in d_diag["content"]["spec"]


def test_agent_system_prompt_includes_active_slide_outline_and_invalidates_on_update(app):
    with app.app_context():
        u = User(email="prompt@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        s1 = agent.build_system_prompt(u.id, p.id)
        assert "Three pillars drive operational efficiency" in s1

        p.slides[1].title = "Brand new slide two title"
        from datetime import datetime, timezone
        p.updated_at = datetime.now(timezone.utc)
        db.session.commit()
        s2 = agent.build_system_prompt(u.id, p.id)
        assert "Brand new slide two title" in s2


def test_all_models_404_logs_full_details_and_raises_safe_error(app, monkeypatch, caplog):
    import logging
    from types import SimpleNamespace
    from google.genai import errors

    class Always404Models:
        def __init__(self):
            self.called = []

        def generate_content(self, model, contents, config=None):
            self.called.append(model)
            raise errors.ClientError(
                404,
                {"error": {"code": 404, "message": f"models/{model} is not found for API version v1beta", "status": "NOT_FOUND"}},
            )

    fake_models = Always404Models()
    monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=fake_models))

    with app.app_context():
        with caplog.at_level(logging.WARNING, logger="services.gemini"):
            with pytest.raises(gemini.GeminiError) as exc_info:
                gemini.generate_json("Return JSON")

    msg = str(exc_info.value)
    assert "404" not in msg
    assert "NOT_FOUND" not in msg
    assert "models/" not in msg
    assert len(fake_models.called) == len(gemini.FALLBACK_MODELS)

    full_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert "NOT_FOUND" in full_logs
    assert "models/" in full_logs
    error_logs = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert any(all(m in line for m in fake_models.called) for line in error_logs), error_logs


def test_model_fallback_returns_second_model_result_when_first_fails(app, monkeypatch):
    from types import SimpleNamespace
    from google.genai import errors

    class SecondWinsModels:
        def __init__(self):
            self.called = []

        def generate_content(self, model, contents, config=None):
            self.called.append(model)
            if len(self.called) == 1:
                raise errors.ClientError(
                    404,
                    {"error": {"code": 404, "message": f"models/{model} is not found", "status": "NOT_FOUND"}},
                )
            return SimpleNamespace(text='{"status": "ok", "source": "second"}')

    fake_models = SecondWinsModels()
    monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=fake_models))

    with app.app_context():
        res = gemini.generate_json("Return JSON")

    assert res == {"status": "ok", "source": "second"}
    assert len(fake_models.called) == 2


def test_is_not_found_error_requires_404_or_not_found_status():
    from google.genai import errors

    loose_text_err = errors.ClientError(
        400,
        {"error": {"code": 400, "message": "item 404 was not found in prompt", "status": "INVALID_ARGUMENT"}},
    )
    assert gemini._is_not_found_error(loose_text_err) is False

    status_code_err = errors.ClientError(404, {"error": {"code": 404, "message": "gone", "status": "FAILED_PRECONDITION"}})
    assert gemini._is_not_found_error(status_code_err) is True

    api_status_err = errors.ClientError(400, {"error": {"code": 400, "message": "missing", "status": "NOT_FOUND"}})
    assert gemini._is_not_found_error(api_status_err) is True


def test_auth_error_logs_credential_guidance_without_exposing_key(app, monkeypatch, caplog):
    import logging
    from types import SimpleNamespace
    from google.genai import errors

    class RejectedKeyModels:
        def generate_content(self, model, contents, config=None):
            raise errors.ClientError(
                403,
                {"error": {"code": 403, "message": "API_KEY_INVALID: request blocked", "status": "PERMISSION_DENIED"}},
            )

    monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=RejectedKeyModels()))

    with app.app_context():
        app.config["GEMINI_API_KEY"] = "secret-key-should-never-be-logged"
        with caplog.at_level(logging.WARNING, logger="services.gemini"):
            with pytest.raises(gemini.GeminiError) as exc_info:
                gemini.generate_json("Return JSON")

    assert str(exc_info.value) == gemini.SAFE_UNAVAILABLE_MSG
    error_logs = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert error_logs == [
        "Gemini rejected the credentials: check GEMINI_API_KEY and that the Generative Language API is enabled"
    ]
    full_logs = "\n".join(r.getMessage() for r in caplog.records)
    assert "secret-key-should-never-be-logged" not in full_logs


def test_run_agent_enforces_edit_action_and_prefers_planner_model(app, monkeypatch):
    from types import SimpleNamespace

    with app.app_context():
        u = User(email="enforcer@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        pid = p.id
        ctx = ToolContext(user_id=u.id, presentation_id=pid)

        recorded_calls = []

        class EnforcedEditModels:
            def generate_content(self, model, contents, config=None):
                recorded_calls.append({"model": model, "config": config})
                step_idx = len(recorded_calls)
                if step_idx == 1:
                    # First reads the deck
                    return SimpleNamespace(
                        function_calls=[SimpleNamespace(name="get_presentation", args={"presentation_id": pid})],
                        candidates=[SimpleNamespace(content={"role": "model", "parts": ["call_get"]})],
                        text="",
                    )
                if step_idx == 2:
                    # Regression case: replies with text only and applies nothing yet -> agent must nudge
                    return SimpleNamespace(
                        function_calls=[],
                        candidates=[SimpleNamespace(content={"role": "model", "parts": ["I have updated slide 2!"]})],
                        text="I have updated slide 2!",
                    )
                if step_idx == 3:
                    # Forced ANY mode after nudge -> invokes edit_existing_slide
                    return SimpleNamespace(
                        function_calls=[
                            SimpleNamespace(
                                name="edit_existing_slide",
                                args={
                                    "presentation_id": pid,
                                    "slide_number": 2,
                                    "title": "Updated operational pillars for scale",
                                },
                            )
                        ],
                        candidates=[SimpleNamespace(content={"role": "model", "parts": ["call_edit"]})],
                        text="",
                    )
                return SimpleNamespace(
                    function_calls=[],
                    candidates=[SimpleNamespace(content={"role": "model", "parts": ["Updated slide 2 title."]})],
                    text="Updated slide 2 title.",
                )

        monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=EnforcedEditModels()))
        reply = agent.run_agent(
            [{"role": "user", "content": "Change slide 2 title"}],
            ctx,
            active_presentation_id=pid,
            require_edit_action=True,
        )

        assert reply == "Updated slide 2 title."
        assert len(recorded_calls) == 4
        assert recorded_calls[0]["model"] == app.config["PLANNER_MODEL"]
        # Step 0 and post-nudge Step 2 both force FunctionCallingConfig(mode="ANY")
        tc0 = getattr(recorded_calls[0]["config"], "tool_config", None)
        assert str(tc0.function_calling_config.mode).endswith("ANY")
        tc2 = getattr(recorded_calls[2]["config"], "tool_config", None)
        assert str(tc2.function_calling_config.mode).endswith("ANY")
        assert any(c["name"] == "edit_existing_slide" and c["status"] == "success" for c in ctx.calls)

        refreshed = Slide.query.filter_by(presentation_id=pid, position=2).first()
        assert refreshed.title == "Updated operational pillars for scale"
        assert refreshed.content["spec"]["title"] == "Updated operational pillars for scale"


def test_respec_slide_preserves_existing_slide_numbers_and_syncs_spec_title(app, monkeypatch):
    from services.deck import pipeline

    with app.app_context():
        u = User(email="respec_num@test.com")
        db.session.add(u)
        db.session.commit()
        p = _make_composed_deck(u.id)
        s2 = Slide.query.filter_by(presentation_id=p.id, position=2).first()
        s2.content = {
            **s2.content,
            "spec": {
                **s2.content["spec"],
                "blocks": [{"type": "stat_row", "items": [{"value": "42%", "label": "Adoption"}]}],
            },
        }
        db.session.commit()

        monkeypatch.setattr(
            pipeline,
            "_json",
            lambda *a, **k: {
                "slides": [{
                    "kind": "content",
                    "title": "Adoption reached strong enterprise momentum",
                    "tagline": "Measured across core teams",
                    "kicker": "Impact",
                    "blocks": [{"type": "stat_row", "items": [{"value": "42%", "label": "Team adoption"}]}],
                    "visual_plan": "none",
                }]
            },
        )
        ok_res, errs = pipeline.respec_slide(p, s2, "Rename the slide and tighten the stat label")
        assert ok_res is True, errs
        assert errs == []
        assert s2.title == "Adoption reached strong enterprise momentum"
        assert s2.content["spec"]["title"] == "Adoption reached strong enterprise momentum"


def test_chat_edit_end_to_end_persists_changes(app, monkeypatch):
    from types import SimpleNamespace

    client = app.test_client()
    h = login(client, "chateditor@test.com")
    with app.app_context():
        u = User.query.filter_by(email="chateditor@test.com").first()
        p = _make_composed_deck(u.id)
        pid = p.id

    class ChatEditModels:
        def __init__(self):
            self.step = 0

        def generate_content(self, model, contents, config=None):
            self.step += 1
            if self.step == 1:
                return SimpleNamespace(
                    function_calls=[
                        SimpleNamespace(
                            name="edit_existing_slide",
                            args={
                                "presentation_id": pid,
                                "slide_number": 2,
                                "title": "Focused automation lifts throughput",
                                "bullets": ["Automate repetitive intake workflows", "Track cycle time weekly"],
                            },
                        )
                    ],
                    candidates=[SimpleNamespace(content={"role": "model", "parts": ["call_edit"]})],
                    text="",
                )
            return SimpleNamespace(
                function_calls=[],
                candidates=[SimpleNamespace(content={"role": "model", "parts": ["Updated slide 2 with cleaner focus."]})],
                text="Updated slide 2 with cleaner focus.",
            )

    monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=ChatEditModels()))

    resp = client.post(
        "/api/chat",
        json={"message": "redo slide 2 with cleaner focus", "presentation_id": pid},
        headers=h,
    )
    assert resp.status_code == 200
    body = resp.get_json()["data"]
    assert body["kind"] == "edit_presentation"
    job_id = body["job_id"]

    jresp = client.get(f"/api/presentation/status/{job_id}", headers=h)
    assert jresp.status_code == 200
    jbody = jresp.get_json()["data"]
    assert jbody["status"] == "done"
    assert any(c["name"] == "edit_existing_slide" and c["status"] == "success" for c in jbody["result"]["tool_calls"])

    with app.app_context():
        s2 = Slide.query.filter_by(presentation_id=pid, position=2).first()
        assert s2.title == "Focused automation lifts throughput"
        assert s2.content["spec"]["title"] == "Focused automation lifts throughput"


def test_generate_json_extracts_embedded_object_from_prose(app, monkeypatch):
    from types import SimpleNamespace

    class ProseWrappedModels:
        def generate_content(self, model, contents, config=None):
            return SimpleNamespace(
                text='Sure, here is the JSON:\n{"title": "Clean Extraction", "ok": true}\nLet me know if you need more!'
            )

    monkeypatch.setattr(gemini, "_client", lambda: SimpleNamespace(models=ProseWrappedModels()))
    with app.app_context():
        res = gemini.generate_json("Return JSON")
    assert res == {"title": "Clean Extraction", "ok": True}


def test_pipeline_tolerates_null_fact_ids_and_resolves_display_theme(app, monkeypatch):
    from services.deck import pipeline
    from services.design_systems import resolve_theme_id

    assert resolve_theme_id("Futuristic AI Neon") == "futuristic_ai"
    assert resolve_theme_id("Swiss Minimal / Bauhaus") == "swiss_bauhaus"
    assert resolve_theme_id("Linear Precision") == "linear_dark"
    assert resolve_theme_id("neon") is None

    def fake_json(prompt, system=None, temperature=0.4, model=None, images=None, list_key=None, schema=None):
        if "Extract the atomic facts" in prompt:
            return {"facts": [{"id": "F1", "claim": "Solar power capacity grew steadily.", "number": None, "source": "general", "kind": "fact"}], "gaps": []}
        if "Return JSON: {\"deck_title\"" in prompt:
            return {
                "deck_title": "Clean Solar Future",
                "tagline": "Solar growth momentum",
                "archetype": "explain",
                "slides": [
                    {"n": 1, "role": "title", "message": "Clean Solar Future", "shape": "idea", "fact_ids": None, "visual": "none"},
                    {"n": 2, "role": "content", "message": "Solar capacity continues steady multi-region growth", "shape": "cards", "fact_ids": ["F1"], "visual": "none"},
                    {"n": 3, "role": "closing", "message": "Solar adoption accelerates across regional grids", "shape": "idea", "fact_ids": None, "visual": "none"},
                ],
            }
        return {
            "slides": [
                {"n": 1, "kind": "title", "title": "Clean Solar Future", "kicker": "Energy", "tagline": "Solar growth", "blocks": [], "visual_plan": "none", "image_query": "", "notes": "Intro."},
                {"n": 2, "kind": "content", "title": "Solar capacity continues steady multi-region growth", "kicker": "Growth", "tagline": "", "blocks": [{"type": "callout", "text": "Solar power capacity grew steadily."}], "visual_plan": "none", "image_query": "", "notes": "Details."},
                {"n": 3, "kind": "content", "title": "Solar adoption accelerates across regional grids", "kicker": "Next", "tagline": "", "blocks": [{"type": "callout", "text": "Grid integration enables clean scaling."}], "visual_plan": "none", "image_query": "", "notes": "Closing."},
            ]
        }

    monkeypatch.setattr(gemini, "generate_json", fake_json)
    monkeypatch.setattr("services.deck.visuals.pick_image", lambda *a, **k: None)
    monkeypatch.setattr("services.visual_quality_checker.run_render_and_critique_repair", lambda *a, **k: [])

    with app.app_context():
        u = User(email="nullfids@test.com")
        db.session.add(u)
        db.session.commit()
        ctx = ToolContext(user_id=u.id)
        p, _ = pipeline.generate_deck(
            ctx,
            {
                "topic": "Solar energy growth",
                "slide_count": 3,
                "audience": "business_executives",
                "language": "English",
                "theme": "linear_dark",
                "citation_style": "APA",
                "complexity": "intermediate",
                "use_web_research": False,
                "publish": False,
                "document_ids": [],
            },
            lambda *_: None,
        )
        assert p.title == "Clean Solar Future"
        assert len(p.slides) == 3

        # Display theme names work in apply_design_theme while unknown names still fail
        res_ok = registry.execute("apply_design_theme", {"presentation_id": p.id, "theme": "Linear Precision"}, ctx)
        assert res_ok["ok"] is True and res_ok["theme"] == "linear_dark"
        res_bad = registry.execute("apply_design_theme", {"presentation_id": p.id, "theme": "neon"}, ctx)
        assert res_bad["ok"] is False

        # Uncommitted ORM changes stay intact when checking job cancellation
        j = BackgroundJob(user_id=u.id, kind="generate_presentation", status="running", progress=10, payload={})
        db.session.add(j)
        db.session.commit()
        s2 = Slide.query.filter_by(presentation_id=p.id, position=2).first()
        s2.title = "Uncommitted In-Memory Edit"
        assert jobs.is_cancelled(j.id) is False
        assert s2.title == "Uncommitted In-Memory Edit"
