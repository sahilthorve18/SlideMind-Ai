"""Regression tests for real-worker job capacity, BaseException JobCancelled propagation, and mid-job cancellation."""
import threading
import time

import pytest

from app import create_app
from database import db
from models import BackgroundJob, Conversation, Message, Presentation, Slide, User
from services import jobs, visual_quality_checker
from services.deck import pipeline


def _wait_until(predicate, timeout=5.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture()
def inline_app():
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
        db.session.remove()
        db.drop_all()


def test_cancelled_worker_holds_capacity_slot_until_thread_exits(tmp_path, monkeypatch):
    db_file = str(tmp_path / "jobs_cap.sqlite3").replace("\\", "/")
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "GEMINI_API_KEY": "test-key",
        "JOBS_INLINE": False,
    })

    entered = {}
    releases = {}
    call_lock = threading.Lock()

    def fake_generate_deck(ctx, params, progress):
        topic = params["topic"]
        with call_lock:
            ev = threading.Event()
            rel = threading.Event()
            entered[topic] = ev
            releases[topic] = rel
        ev.set()
        rel.wait(timeout=10.0)
        progress("search_knowledge_base", "success")
        p = Presentation(user_id=ctx.user_id, title=topic, settings={})
        db.session.add(p)
        db.session.commit()
        ctx.presentation_id = p.id
        return p, []

    monkeypatch.setattr(pipeline, "generate_deck", fake_generate_deck)

    try:
        with app.app_context():
            u1 = User(email="cap1@test.com")
            u2 = User(email="cap2@test.com")
            u3 = User(email="cap3@test.com")
            db.session.add_all([u1, u2, u3])
            db.session.commit()
            uid1, uid2, uid3 = u1.id, u2.id, u3.id

            base_params = {
                "topic": "Job One",
                "slide_count": 5,
                "audience": "beginners",
                "language": "English",
                "citation_style": "none",
                "complexity": "basic",
                "theme": "swiss_minimal",
                "use_web_research": False,
                "publish": False,
                "document_ids": [],
            }

            j1 = jobs.start_generation(app, uid1, {**base_params, "topic": "Job One"}, [])
            assert _wait_until(lambda: "Job One" in entered and entered["Job One"].is_set())

            # Cancel j1 while its thread is still blocked on releases["Job One"]
            jobs.cancel_job(j1)
            assert jobs.is_cancelled(j1.id) is True

            # Cancelled job still holds slot 1 of 2, so Job Two takes slot 2...
            j2 = jobs.start_generation(app, uid2, {**base_params, "topic": "Job Two"}, [])
            assert _wait_until(lambda: "Job Two" in entered and entered["Job Two"].is_set())

            # ...and Job Three must exceed capacity while Job One's thread is still alive.
            with pytest.raises(jobs.JobCapacityExceeded):
                jobs.start_generation(app, uid3, {**base_params, "topic": "Job Three"}, [])

            # Release Job One's thread and wait until its worker slot is removed
            releases["Job One"].set()
            assert _wait_until(lambda: j1.id not in jobs._RUNNING_JOB_IDS)

            db.session.expire_all()
            j1_fresh = db.session.get(BackgroundJob, j1.id)
            assert j1_fresh.status == "cancelled"

            # Now the slot is freed and Job Three can start
            j3 = jobs.start_generation(app, uid3, {**base_params, "topic": "Job Three"}, [])
            assert _wait_until(lambda: "Job Three" in entered and entered["Job Three"].is_set())

            releases["Job Two"].set()
            releases["Job Three"].set()
            assert _wait_until(lambda: len(jobs._RUNNING_JOB_IDS) == 0)
    finally:
        for ev in releases.values():
            ev.set()
        _wait_until(lambda: len(jobs._RUNNING_JOB_IDS) == 0)
        with app.app_context():
            db.session.remove()
            db.drop_all()


def test_cancel_before_persist_creates_no_presentation(inline_app, monkeypatch):
    with inline_app.app_context():
        u = User(email="prepersist@test.com")
        db.session.add(u)
        db.session.commit()
        uid = u.id

        def fake_gather(ctx, params, progress):
            return [], ""

        def fake_facts(params, passages, web, gaps=None):
            return [{"id": "F1", "claim": "Solar grows.", "number": None, "source": "general", "kind": "fact"}]

        def fake_story(params, facts):
            # Cancel job before slide specs / persist runs
            j = BackgroundJob.query.filter_by(user_id=uid).first()
            jobs.cancel_job(j)
            return {"deck_title": "Solar", "tagline": "", "archetype": "explain", "slides": []}

        monkeypatch.setattr(pipeline, "gather_material", fake_gather)
        monkeypatch.setattr(pipeline, "build_fact_sheet", fake_facts)
        monkeypatch.setattr(pipeline, "build_storyline", fake_story)

        j = jobs.start_generation(
            inline_app,
            uid,
            {
                "topic": "Solar",
                "slide_count": 3,
                "audience": "beginners",
                "language": "English",
                "citation_style": "none",
                "complexity": "basic",
                "theme": "swiss_minimal",
                "use_web_research": False,
                "publish": False,
                "document_ids": [],
            },
            [],
        )
        db.session.expire_all()
        j_row = db.session.get(BackgroundJob, j.id)
        assert j_row.status == "cancelled"
        assert Presentation.query.count() == 0


def test_job_cancelled_from_visuals_and_critique_propagates_and_keeps_post_persist_deck(inline_app, monkeypatch):
    assert issubclass(jobs.JobCancelled, BaseException)
    assert not issubclass(jobs.JobCancelled, Exception)

    with inline_app.app_context():
        u = User(email="postpersist@test.com")
        db.session.add(u)
        db.session.commit()
        uid = u.id

        # 1. JobCancelled raised inside visuals progress callback after persist()
        def fake_generate_until_visuals(ctx, params, progress):
            p = Presentation(user_id=ctx.user_id, title="Persisted Deck", settings={})
            db.session.add(p)
            db.session.flush()
            db.session.add(Slide(presentation_id=p.id, position=1, title="Intro", content={"layout": "composed"}))
            db.session.commit()
            ctx.presentation_id = p.id
            progress("visuals", "running")
            return p, []

        orig_record = jobs._record

        def cancel_on_visuals(job_id, tool, status):
            if tool == "visuals":
                j = db.session.get(BackgroundJob, job_id)
                jobs.cancel_job(j)
            return orig_record(job_id, tool, status)

        monkeypatch.setattr(jobs, "_record", cancel_on_visuals)
        monkeypatch.setattr(pipeline, "generate_deck", fake_generate_until_visuals)

        params = {
            "topic": "Persisted Deck",
            "slide_count": 3,
            "audience": "beginners",
            "language": "English",
            "citation_style": "none",
            "complexity": "basic",
            "theme": "swiss_minimal",
            "use_web_research": False,
            "publish": False,
            "document_ids": [],
        }
        j_vis = jobs.start_generation(inline_app, uid, params, [])
        db.session.expire_all()
        j_vis_row = db.session.get(BackgroundJob, j_vis.id)
        assert j_vis_row.status == "cancelled"
        assert j_vis_row.result["cancelled"] is True
        assert j_vis_row.result["presentation_id"]
        assert db.session.get(Presentation, j_vis_row.result["presentation_id"]) is not None

        # _fail must never overwrite cancelled status
        jobs._fail(j_vis_row, "Late error")
        db.session.expire_all()
        assert db.session.get(BackgroundJob, j_vis.id).status == "cancelled"


def test_critique_cancel_and_edit_midway_cancel(inline_app, monkeypatch):
    with inline_app.app_context():
        u = User(email="critedit@test.com")
        db.session.add(u)
        db.session.commit()
        uid = u.id

        # Patch pipeline leaf steps so real pipeline.generate_deck executes broad except Exception blocks
        monkeypatch.setattr(pipeline, "gather_material", lambda ctx, params, progress: ([], ""))
        monkeypatch.setattr(
            pipeline,
            "build_fact_sheet",
            lambda params, passages, web, gaps=None: [{"id": "F1", "claim": "Wind energy scales.", "number": None, "source": "general", "kind": "fact"}],
        )
        monkeypatch.setattr(
            pipeline,
            "build_storyline",
            lambda params, facts: {
                "deck_title": "Wind",
                "tagline": "Clean grid",
                "archetype": "explain",
                "slides": [{"n": 1, "role": "title", "message": "Wind Energy", "fact_ids": ["F1"], "shape": "idea", "visual": "none"}],
            },
        )
        monkeypatch.setattr(
            pipeline,
            "build_specs",
            lambda params, facts, story, progress, check_cancel=None: (
                {1: {"n": 1, "kind": "title", "title": "Wind Energy", "tagline": "Clean grid", "blocks": [], "fact_ids": ["F1"], "visual_plan": "none"}},
                [],
            ),
        )
        monkeypatch.setattr(pipeline, "attach_images", lambda ctx, p_arg, topic, progress: [])

        def raise_cancel_in_critique(presentation, topic, max_repairs=2, cancel_check=None):
            raise jobs.JobCancelled("Stopped during critique")

        monkeypatch.setattr(visual_quality_checker, "run_render_and_critique_repair", raise_cancel_in_critique)

        j_crit = jobs.start_generation(
            inline_app,
            uid,
            {
                "topic": "Wind",
                "slide_count": 3,
                "audience": "beginners",
                "language": "English",
                "citation_style": "none",
                "complexity": "basic",
                "theme": "swiss_minimal",
                "use_web_research": False,
                "publish": False,
                "document_ids": [],
            },
            [],
        )
        db.session.expire_all()
        j_crit_row = db.session.get(BackgroundJob, j_crit.id)
        assert j_crit_row.status == "cancelled"
        assert j_crit_row.result["cancelled"] is True
        pid = j_crit_row.result["presentation_id"]

        # Now run a mid-way cancelled edit job on that presentation
        conv = Conversation(user_id=uid, title="Edit Thread", active_presentation_id=pid)
        db.session.add(conv)
        db.session.commit()
        cid = conv.id

        def fake_run_edit_agent(history, ctx, pres_id, **kwargs):
            # Tool 1 runs and persists an edit to slide 1
            slide = Slide.query.filter_by(presentation_id=pres_id, position=1).first()
            slide.title = "Updated Wind Title"
            db.session.commit()
            ctx.calls.append({"name": "edit_existing_slide", "status": "success", "duration_ms": 12})
            ctx.on_call("edit_existing_slide", "success")

            # Now user cancels the job before tool 2 completes
            cur_job = BackgroundJob.query.filter_by(user_id=uid, kind=jobs.KIND_EDIT).first()
            jobs.cancel_job(cur_job)
            ctx.on_call("respec_slide", "running")  # raises JobCancelled
            return "Should never complete"

        j_edit = jobs.start_edit(
            inline_app,
            uid,
            cid,
            pid,
            "Rename slide 1 and redesign",
            run_agent_fn=fake_run_edit_agent,
        )
        db.session.expire_all()
        j_edit_row = db.session.get(BackgroundJob, j_edit.id)
        assert j_edit_row.status == "cancelled"
        assert j_edit_row.result["cancelled"] is True
        assert j_edit_row.result["tool_calls"] == ["edit_existing_slide"]

        # Already-applied edit stays persisted and assistant reply states changes already made are kept
        updated_slide = Slide.query.filter_by(presentation_id=pid, position=1).first()
        assert updated_slide.title == "Updated Wind Title"

        last_msg = Message.query.filter_by(conversation_id=cid, role="assistant").order_by(Message.created_at.desc()).first()
        assert last_msg is not None
        assert "kept" in last_msg.content.lower()


def test_multichunk_six_slide_generation_runs_in_threadpool_with_app_context(tmp_path, monkeypatch):
    """Regression test: 6 slides splits build_specs into 2 ThreadPoolExecutor chunks;
    check_cancel() + current_app inside worker threads must push app_context cleanly."""
    from services import gemini
    from services.deck import visuals

    db_file = str(tmp_path / "gen_multichunk.sqlite3").replace("\\", "/")
    app = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file}",
        "DEV_LOGIN_ENABLED": True,
        "RATELIMIT_ENABLED": False,
        "GEMINI_API_KEY": "test-key",
        "JOBS_INLINE": True,
    })

    def fake_generate_json(prompt, system=None, temperature=0.4, model=None, images=None, list_key=None, schema=None):
        if images:
            return {"score": 90, "passed": True, "problems": [], "fix_instruction": ""}
        if '"facts"' in prompt:
            return {
                "facts": [
                    {"id": f"F{i}", "claim": f"Climate observation point number {i} explains measurable warming trends.", "number": None, "source": "general", "kind": "fact"}
                    for i in range(1, 7)
                ],
                "gaps": [],
            }
        if '"slides"' in prompt and '"deck_title"' in prompt:
            return {
                "deck_title": "Climate Change Overview",
                "tagline": "Science and clean solutions",
                "archetype": "explain",
                "slides": [
                    {"n": i, "role": "title" if i == 1 else ("closing" if i == 6 else "content"),
                     "message": f"Climate insight sentence number {i} shows key shift", "shape": "cards",
                     "fact_ids": [f"F{i}"], "visual": "none"}
                    for i in range(1, 7)
                ],
            }
        # Spec chunk or repair
        import re
        nums = [int(m) for m in re.findall(r"SLIDE\s+(\d+)\s+role=", prompt)]
        return {
            "slides": [
                {
                    "n": n,
                    "kind": "title" if n == 1 else "content",
                    "title": f"Climate insight sentence number {n} shows key shift",
                    "kicker": f"Part {n}",
                    "tagline": "Measured evidence",
                    "blocks": [] if n == 1 else [{"type": "callout", "text": f"Climate observation point number {n} explains measurable warming trends."}],
                    "visual_plan": "none",
                    "image_query": "",
                    "notes": "Spoken note.",
                }
                for n in nums
            ]
        }

    monkeypatch.setattr(gemini, "generate_json", fake_generate_json)
    monkeypatch.setattr(visuals, "pick_image", lambda *a, **k: None)

    try:
        with app.app_context():
            u = User(email="sixslides@test.com")
            db.session.add(u)
            db.session.commit()

            j = jobs.start_generation(
                app,
                u.id,
                {
                    "topic": "Climate Change",
                    "slide_count": 6,
                    "audience": "college_students",
                    "language": "English",
                    "citation_style": "APA",
                    "complexity": "intermediate",
                    "theme": "modern_light",
                    "use_web_research": False,
                    "publish": False,
                    "document_ids": [],
                },
                [],
            )
            db.session.expire_all()
            j_row = db.session.get(BackgroundJob, j.id)
            assert j_row.status == "done", f"Unexpected job error: {j_row.error}"
            assert j_row.result["slide_count"] == 6
    finally:
        with app.app_context():
            db.session.remove()
            db.drop_all()


def test_tool_error_surfaces_message_instead_of_generic_crash(inline_app, monkeypatch):
    monkeypatch.setattr(pipeline, "gather_material", lambda ctx, params, progress: ([], ""))
    monkeypatch.setattr(pipeline, "build_fact_sheet", lambda *a, **k: [])
    # pipeline.build_fact_sheet itself raises ToolError when facts are empty
    from agents.registry import ToolError

    def raise_no_facts(*a, **k):
        raise ToolError("Could not extract any facts for this topic. Add a document or more detail to the request.")

    monkeypatch.setattr(pipeline, "build_fact_sheet", raise_no_facts)

    with inline_app.app_context():
        u = User(email="toolerr@test.com")
        db.session.add(u)
        db.session.commit()

        j = jobs.start_generation(
            inline_app,
            u.id,
            {
                "topic": "X",
                "slide_count": 3,
                "audience": "beginners",
                "language": "English",
                "citation_style": "none",
                "complexity": "basic",
                "theme": "swiss_minimal",
                "use_web_research": False,
                "publish": False,
                "document_ids": [],
            },
            [],
        )
        db.session.expire_all()
        j_row = db.session.get(BackgroundJob, j.id)
        assert j_row.status == "failed"
        assert "Could not extract any facts" in j_row.error
