"""Outline review, one-click slide actions, language detection and the progress list."""
import pytest

from models import BackgroundJob, Presentation, db
from services import jobs, language
from services.deck import outline, pipeline
from services.intent_classifier import INTENT_CREATE_PRESENTATION, classify_by_rules
from tests.test_deck_engine import FACTS, TOPIC, app, login, run_job, scripted  # noqa: F401


@pytest.mark.parametrize("text,lang,topic", [
    ("जल संरक्षण पर 5 स्लाइड की प्रस्तुति बनाओ", "Hindi", "जल संरक्षण"),
    ("Create a 6 slide presentation on saving water in Hindi", "Hindi", "saving water"),
    ("Create a presentation in Tamil about the monsoon", "Tamil", "the monsoon"),
    ("पाणी बचत वर सादरीकरण तयार करा", "Marathi", "पाणी बचत"),
    ("climate change par ppt banao", "English", "climate change"),
    ("Create a presentation on tourism in Italian cities", "English", "tourism in Italian cities"),
])
def test_language_and_topic_come_from_the_request(text, lang, topic):
    r = classify_by_rules(text)
    assert r.intent == INTENT_CREATE_PRESENTATION
    assert language.detect(text) == lang and language.without_language(r.topic) == topic


def _story():
    return {"deck_title": "Lab faults", "tagline": "", "archetype": "explain", "slides": [
        {"n": i, "role": r, "message": m, "shape": "steps", "fact_ids": ["F1"], "visual": "none"}
        for i, (r, m) in enumerate([("title", "Lab faults"), ("content", "A fault opens a ticket"), ("content", "Roles share the work"), ("closing", "Verify first")], 1)]}


def test_outline_edits_are_applied():
    story, typed = outline.apply(_story(), FACTS, {"deck_title": "Fixing labs", "slides": [
        {"key": 3, "message": "Roles share the work"}, {"key": 1, "message": "Lab faults"},
        {"key": None, "message": "Technician repairs the equipment first"}, {"key": 4, "message": "Verify first"}]})
    s = story["slides"]
    assert [x["role"] for x in s] == ["title", "content", "content", "closing"] and [x["n"] for x in s] == [1, 2, 3, 4]
    assert s[0]["shape"] == "steps" and s[2]["shape"] == "any" and "F3" in s[2]["fact_ids"]
    assert story["deck_title"] == "Fixing labs" and "Technician repairs" in typed and "Verify first" not in typed
    for bad in ([], [{"key": 1, "message": "x"}] * 2, "text", [{"key": 1, "message": "  "}] * 5):
        with pytest.raises(ValueError):
            outline.apply(_story(), FACTS, {"slides": bad})


def _start_review(app, c, h):  # noqa: F811
    with app.app_context():
        from models import User
        uid = User.query.first().id
        params = {"topic": TOPIC, "slide_count": 4, "duration_minutes": None, "audience": "college_students", "theme": "swiss_minimal", "citation_style": "APA",
                  "complexity": "intermediate", "language": "English", "use_web_research": False, "publish": False, "document_ids": [], "review_outline": True}
        app.config["JOBS_INLINE"] = True
        return jobs.start_generation(app, uid, params, []).id


def test_job_waits_for_the_outline_then_builds_it(app, scripted):  # noqa: F811
    with app.test_client() as c:
        h = login(c)
        jid = _start_review(app, c, h)
        st = c.get(f"/api/presentation/status?job_id={jid}", headers=h).get_json()["data"]
        assert st["status"] == "review" and len(st["result"]["outline"]["slides"]) == 4
        with app.app_context():
            assert Presentation.query.count() == 0 and jobs.active_worker_count() == 0
        assert c.post(f"/api/presentation/outline/{jid}", json={"slides": []}, headers=h).status_code == 400
        rows = st["result"]["outline"]["slides"]
        other = login(c, "other@example.com")
        assert c.post(f"/api/presentation/outline/{jid}", json={"slides": rows}, headers=other).status_code == 404
        r = c.post(f"/api/presentation/outline/{jid}", json={"deck_title": "My labs", "slides": rows}, headers=h)
        assert r.status_code == 202 and r.get_json()["data"]["status"] == "done"
        assert c.post(f"/api/presentation/outline/{jid}", json={"slides": rows}, headers=h).status_code == 409
        with app.app_context():
            assert Presentation.query.one().title == "My labs"


def test_waiting_outline_can_be_discarded(app, scripted):  # noqa: F811
    with app.test_client() as c:
        h = login(c)
        jid = _start_review(app, c, h)
        assert c.post("/api/presentation/cancel", json={"job_id": jid}, headers=h).get_json()["data"]["status"] == "cancelled"
        assert c.post(f"/api/presentation/outline/{jid}", json={"slides": [{"message": "a"}] * 3}, headers=h).status_code == 409


def test_slide_actions(app, scripted, monkeypatch):  # noqa: F811
    seen = {}

    def respec(p, slide, instructions, more_facts=None):
        seen.update(text=instructions, facts=more_facts)
        return True, []

    with app.test_client() as c:
        h = login(c)
        pid = run_job(app, c, h)["result"]["presentation_id"]
        monkeypatch.setattr(pipeline, "respec_slide", respec)
        url = f"/api/presentation/{pid}/slide/2/regenerate"
        assert c.post(url, json={"action": "shorter"}, headers=h).status_code == 200 and "half" in seen["text"] and seen["facts"] is None
        assert c.post(url, json={"action": "data"}, headers=h).status_code == 200 and seen["facts"] == ["F5"]
        assert c.post(url, json={"action": "explode"}, headers=h).status_code == 400
        with app.app_context():
            p = db.session.get(Presentation, pid)
            p.settings = {**p.settings, "facts": []}
            db.session.commit()
        assert c.post(url, json={"action": "data"}, headers=h).status_code == 422


def test_progress_list_shows_each_step_once(app):  # noqa: F811
    with app.app_context():
        j = BackgroundJob(user_id="u", kind=jobs.KIND, status="running", progress=5, payload={"log": []})
        db.session.add(j)
        db.session.commit()
        for tool, status in [("web_research", "running"), ("web_research", "error"), ("web_research", "success"), ("slide_specs", "running"),
                             ("slide_specs", "repair"), ("visuals", "running")]:
            jobs._record(j.id, tool, status)
        assert [(e["tool"], e["status"]) for e in db.session.get(BackgroundJob, j.id).payload["log"]] == [
            ("web_research", "success"), ("slide_specs", "repair"), ("visuals", "running")]
