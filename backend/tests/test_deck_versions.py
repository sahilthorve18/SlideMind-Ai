"""Deck history in chat: the original deck and one version per chat turn, viewable and restorable."""
from agents import registry
from database import db
from models import Conversation, Message, Presentation, PresentationVersion
from services import jobs, versions
from tests.test_deck_engine import run_job, scripted  # noqa: F401  (fixtures)
from tests.test_phase6 import app, login  # noqa: F401


def _edit(app, pid, user_id, conv_id, message, edits):
    """Run a chat edit job whose 'agent' performs the given tool calls."""
    def fake_agent(history, ctx, pres_id, **kw):
        for name, args in edits:
            res = registry.execute(name, {"presentation_id": pid, **args}, ctx)
            assert res.get("ok"), res
        return "Done."
    db.session.add(Message(conversation_id=conv_id, role="user", content=message))
    db.session.commit()
    job = jobs.start_edit(app, user_id, conv_id, pid, message, run_agent_fn=fake_agent)
    db.session.expire_all()
    return db.session.get(type(job), job.id)


def _numbers(pid):
    return [v.version_number for v in PresentationVersion.query.filter_by(presentation_id=pid).order_by(PresentationVersion.version_number)]


def test_original_deck_survives_edits_and_each_turn_gets_one_version(app, scripted):
    app.config["JOBS_INLINE"] = True
    with app.test_client() as c:
        h = login(c)
        st = run_job(app, c, h)
        pid = st["result"]["presentation_id"]
        assert st["result"]["version"]["number"] == 1                       # saved the moment it is generated

        with app.app_context():
            p = db.session.get(Presentation, pid)
            original_title = sorted(p.slides, key=lambda s: s.position)[2].title
            conv = Conversation(user_id=p.user_id, title="t", active_presentation_id=pid)
            db.session.add(conv)
            db.session.commit()
            uid, cid = p.user_id, conv.id

            # one request that makes two tool calls is still ONE version
            job = _edit(app, pid, uid, cid, "retitle slide 3 and slide 4",
                        [("edit_existing_slide", {"slide_number": 3, "title": "Roles are split three ways"}),
                         ("edit_existing_slide", {"slide_number": 4, "title": "Staff sign-off closes the ticket"})])
            assert job.status == "done", job.error
            assert job.result["version"]["number"] == 2 and _numbers(pid) == [1, 2]
            msg = Message.query.filter_by(conversation_id=cid, role="assistant").order_by(Message.created_at.desc()).first()
            assert msg.meta["version"] == job.result["version"]
            v2 = db.session.get(PresentationVersion, job.result["version"]["id"])
            assert v2.reason == "retitle slide 3 and slide 4"

            # a turn that changes nothing adds no version
            job = _edit(app, pid, uid, cid, "thanks", [])
            assert job.result["version"] is None and _numbers(pid) == [1, 2]

        # the conversation carries each message's version; the old deck can be viewed exactly as it was
        conv_data = c.get(f"/api/conversations/{cid}", headers=h).get_json()["data"]
        assert [m.get("version", {}) and m["version"]["number"] for m in conv_data["messages"] if m["role"] == "assistant"] == [2, None]
        lst = c.get(f"/api/presentation/{pid}/versions", headers=h).get_json()["data"]["versions"]
        assert [(v["version_number"], v["is_latest"]) for v in lst] == [(2, True), (1, False)]
        v1 = next(v for v in lst if v["version_number"] == 1)
        old = c.get(f"/api/presentation/{pid}/versions/{v1['id']}", headers=h).get_json()["data"]
        assert old["version"] == {**old["version"], "number": 1, "is_latest": False}
        assert old["slides"][2]["title"] == original_title
        assert all(s["scene"] and s["scene"]["items"] for s in old["slides"])
        live = c.get(f"/api/presentation/{pid}", headers=h).get_json()["data"]
        assert live["slides"][2]["title"] == "Roles are split three ways"   # viewing changed nothing

        # restoring brings the original back, and the newest version is then the deck as it stands
        r = c.post(f"/api/presentation/{pid}/versions/{v1['id']}/restore", headers=h)
        assert r.status_code == 200
        live = c.get(f"/api/presentation/{pid}", headers=h).get_json()["data"]
        assert live["slides"][2]["title"] == original_title
        lst = c.get(f"/api/presentation/{pid}/versions", headers=h).get_json()["data"]["versions"]
        assert [v["version_number"] for v in lst] == [3, 2, 1] and lst[0]["reason"] == "Restored version 1"
        newest = c.get(f"/api/presentation/{pid}/versions/{lst[0]['id']}", headers=h).get_json()["data"]
        assert newest["slides"][2]["title"] == original_title


def test_old_deck_without_history_keeps_its_state_before_the_first_edit(app, scripted):
    app.config["JOBS_INLINE"] = True
    with app.test_client() as c:
        h = login(c)
        pid = run_job(app, c, h)["result"]["presentation_id"]
        with app.app_context():
            PresentationVersion.query.filter_by(presentation_id=pid).delete()      # a deck made before history existed
            db.session.commit()
            p = db.session.get(Presentation, pid)
            before = sorted(p.slides, key=lambda s: s.position)[2].title
            conv = Conversation(user_id=p.user_id, title="t", active_presentation_id=pid)
            db.session.add(conv)
            db.session.commit()
            job = _edit(app, pid, p.user_id, conv.id, "retitle slide 3", [("edit_existing_slide", {"slide_number": 3, "title": "Roles are split three ways"})])
            assert job.result["version"]["number"] == 2
            first = PresentationVersion.query.filter_by(presentation_id=pid, version_number=1).one()
            assert first.reason == "Before chat edits" and first.snapshot["slides"][2]["title"] == before


def test_version_endpoints_are_private_to_the_owner(app, scripted):
    with app.test_client() as c:
        h = login(c)
        pid = run_job(app, c, h)["result"]["presentation_id"]
        vid = c.get(f"/api/presentation/{pid}/versions", headers=h).get_json()["data"]["versions"][0]["id"]
    with app.test_client() as other:
        h2 = login(other, "other@example.com")
        assert other.get(f"/api/presentation/{pid}/versions/{vid}", headers=h2).status_code == 404
        assert other.post(f"/api/presentation/{pid}/versions/{vid}/restore", headers=h2).status_code == 404


def test_end_turn_returns_none_when_nothing_changed(app, scripted):
    with app.test_client() as c:
        h = login(c)
        pid = run_job(app, c, h)["result"]["presentation_id"]
        with app.app_context():
            since = versions.begin_turn(pid)
            assert since == 1 and versions.end_turn(pid, since, "x") is None
