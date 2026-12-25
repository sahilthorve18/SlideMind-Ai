"""Files attached to a chat message: saved with it, shown again, and used by the AI and the deck."""
import io
import os
import types

import pytest
from PIL import Image

os.environ["SLIDEMIND_SKIP_AUTOAPP"] = "1"

from agents.registry import ToolContext, execute
from app import create_app
from database import db
from models import BackgroundJob, Conversation, Document, DocumentChunk, Message, Presentation, Slide, User, VisualAsset
from rag import embed, store
from routes import conversations
from services import attachments, gemini, jobs
from services.deck import pipeline
from utils.http import issue_token


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:", "GEMINI_API_KEY": "test", "RATELIMIT_ENABLED": False,
                      "STORAGE_PROVIDER": "local", "STORAGE_LOCAL_DIR": str(tmp_path)})
    with app.app_context():
        db.create_all()
        yield app


@pytest.fixture
def user(app):
    return _user("a@example.com")


def _user(email):
    u = User(email=email)
    db.session.add(u)
    db.session.commit()
    return u


def _auth(u):
    return {"Authorization": f"Bearer {issue_token(u.id)}"}


def _doc(u, name="report.pdf", text="Bees pollinate a third of crops."):
    d = Document(user_id=u.id, filename=name, file_type="pdf", size_bytes=2048, content_hash=name, status="indexed")
    db.session.add(d)
    db.session.flush()
    db.session.add(DocumentChunk(document_id=d.id, user_id=u.id, chunk_index=0, text=text, embedding=[1.0] + [0.0] * (embed.EMBED_DIM - 1)))
    db.session.commit()
    return d


def _picture(app, u, name="orchard.png", colour="red"):
    buf = io.BytesIO()
    Image.new("RGBA", (1600, 900), colour).save(buf, "PNG")
    buf.seek(0)
    r = app.test_client().post("/api/assets/upload", headers=_auth(u), data={"file": (buf, name)}, content_type="multipart/form-data")
    assert r.status_code == 201, r.json
    return r.json["data"]["id"]


def _ref(fid, kind="document"):
    return {"id": fid, "kind": kind}


def _chat(app, u, message, files=(), **extra):
    return app.test_client().post("/api/chat", headers=_auth(u), json={"message": message, "attachments": list(files), **extra})


@pytest.fixture
def agent(monkeypatch):
    seen = {}

    def run(history, ctx, *_a, **_k):
        seen.update(history=history, ctx=ctx)
        return "ok"

    monkeypatch.setattr(conversations, "run_agent", run)
    return seen


@pytest.fixture
def started(monkeypatch):
    """The settings of each deck that chat starts."""
    seen = []

    def start(_app, _user_id, params, names, conversation_id=None):
        seen.append(params)
        return types.SimpleNamespace(id="job")

    monkeypatch.setattr(jobs, "start_generation", start)
    return seen


def test_files_stay_on_the_message_and_reach_the_ai(app, user, agent):
    d, pic = _doc(user), _picture(app, user)
    r = _chat(app, user, "What do these say?", [_ref(d.id), _ref(pic, "image"), _ref(d.id)])
    assert r.status_code == 200, r.json
    asked = agent["history"][-1]
    assert "What do these say?" in asked["content"] and d.id in asked["content"] and pic in asked["content"]
    assert Image.open(io.BytesIO(asked["images"][0])).size == (1024, 576)
    assert agent["ctx"].attached_document_ids == [d.id]
    parts = gemini.build_contents(agent["history"])[-1].parts
    assert parts[0].inline_data.mime_type == "image/jpeg" and "What do these say?" in parts[1].text

    chat_id = r.json["data"]["conversation_id"]
    client = app.test_client()
    first, reply = client.get(f"/api/conversations/{chat_id}", headers=_auth(user)).json["data"]["messages"]
    assert first["content"] == "What do these say?"  # the note for the AI is not part of the message
    assert [(a["name"], a["kind"], a["size"]) for a in first["attachments"]][0] == ("report.pdf", "document", 2048)
    assert reply["attachments"] == [] and len(first["attachments"]) == 2
    shown = client.get(first["attachments"][1]["url"].split("5000")[-1])
    assert shown.status_code == 200 and shown.mimetype == "image/png"

    client.delete(f"/api/assets/{pic}", headers=_auth(user))  # deleted later: the name stays, the picture is gone
    first = client.get(f"/api/conversations/{chat_id}", headers=_auth(user)).json["data"]["messages"][0]
    assert first["attachments"][1]["name"] == "orchard.png" and "url" not in first["attachments"][1]
    assert _chat(app, user, "And now?", conversation_id=chat_id).status_code == 200


def test_only_your_own_files_can_be_attached(app, user, agent):
    other = _user("b@example.com")
    d, pic = _doc(other), _picture(app, other)
    for bad in ([_ref(d.id)], [_ref(pic, "image")], [_ref(pic)], ["x"], [_ref(None)], "x", [_ref(d.id)] * 11):
        r = app.test_client().post("/api/chat", headers=_auth(user), json={"message": "hi", "attachments": bad})
        assert r.status_code == 400 and r.json["error"]["code"] == "invalid_attachment"
    assert Message.query.count() == 0 and Conversation.query.count() == 0 and not agent


def test_search_starts_with_the_attached_documents(app, user, monkeypatch):
    monkeypatch.setattr(embed, "embed_texts", lambda texts, *_: [[1.0] + [0.0] * (embed.EMBED_DIM - 1) for _ in texts])
    d, other = _doc(user), _doc(user, "old.pdf", "Something else.")
    ctx = ToolContext(user_id=user.id, attached_document_ids=[d.id])
    assert {x["filename"] for x in execute("search_knowledge_base", {"query": "bees"}, ctx)["results"]} == {"report.pdf"}
    named = execute("search_knowledge_base", {"query": "bees", "document_ids": [other.id]}, ctx)["results"]
    assert {x["filename"] for x in named} == {"old.pdf"}


def test_a_deck_is_made_from_the_attached_files(app, user, started, agent):
    d, pic = _doc(user, "Bee_population-2026.pdf"), _picture(app, user)
    both = [_ref(d.id), _ref(pic, "image")]
    assert _chat(app, user, "Turn this into a 7 slide presentation", both).status_code == 202
    assert started[-1]["document_ids"] == [d.id] and started[-1]["image_ids"] == [pic]
    assert (started[-1]["topic"], started[-1]["slide_count"], started[-1]["topic_from_images"]) == ("Bee population 2026", 7, False)

    _chat(app, user, "Make a presentation about honey prices using the attached file", both)
    assert started[-1]["topic"] == "honey prices"
    _chat(app, user, "make a ppt from this", [_ref(pic, "image")])
    assert started[-1]["topic_from_images"] is True
    # the sentence the live site answered with "no active presentation to edit"
    assert _chat(app, user, "make a 5 slide presentation from this", [_ref(d.id)]).status_code == 202
    assert (started[-1]["topic"], started[-1]["slide_count"], started[-1]["document_ids"]) == ("Bee population 2026", 5, [d.id])
    assert _chat(app, user, "make a 5 slide presentation from this pdf and photo", both).status_code == 202
    assert (started[-1]["slide_count"], started[-1]["image_ids"]) == (5, [pic])


def test_a_later_message_can_mean_the_earlier_file(app, user, started, agent):
    d = _doc(user)
    chat_id = _chat(app, user, "Summarise this", [_ref(d.id)]).json["data"]["conversation_id"]
    _chat(app, user, "Now make a presentation from it", conversation_id=chat_id)
    assert started[-1]["document_ids"] == [d.id] and started[-1]["topic"] == "report"
    _chat(app, user, "create a 4 slide deck using the attached file", conversation_id=chat_id)
    assert started[-1]["document_ids"] == [d.id] and started[-1]["slide_count"] == 4
    _chat(app, user, "Make a presentation about volcanoes", conversation_id=chat_id)
    assert started[-1]["document_ids"] == [] and started[-1]["topic"] == "volcanoes"


@pytest.mark.parametrize("text,wants", [
    ("turn this into a presentation", True), ("Convert it to 10 slides please", True), ("make this pdf into a short pitch deck", True),
    ("add this to the presentation", False), ("use it as background of my presentation", False), ("put this photo on slide 3", False),
    ("How do I turn this into a presentation?", False), ("summarise this", False),
    ("make a 5 slide presentation from this", True), ("Create a deck using the attached pdf", True), ("I need slides based on these notes", True),
    ("make the presentation shorter using this", False), ("make this deck look like the attached photo", False), ("make a summary of this", False),
])
def test_wants_deck(text, wants):
    assert attachments.wants_deck(text) is wants


@pytest.mark.parametrize("topic,expected", [
    ("from this", ("sales Q3", True)), ("solar energy", ("solar energy", False)), ("solar energy based on this report", ("solar energy", False)),
    ("Turn this report into a deck for investors", ("sales Q3 for investors", True)), ("the annual report of Tesla", ("the annual report of Tesla", False)),
])
def test_topic_for(topic, expected):
    assert attachments.topic_for(topic, [{"kind": "document", "name": "sales_Q3.pdf"}]) == expected


def _deck(u, titles):
    p = Presentation(user_id=u.id, title="Bees", settings={"theme": "swiss_minimal"}, status="content_ready")
    db.session.add(p)
    db.session.flush()
    for i, t in enumerate(titles, 1):
        spec = {"kind": "title" if i == 1 else "content", "tagline": "", "blocks": [] if i == 1 else [{"type": "bullets", "items": ["One point", "Another point"]}]}
        db.session.add(Slide(presentation_id=p.id, position=i, title=t, content={"layout": "composed", "spec": spec}))
    db.session.commit()
    return p


def _image_of(p, position):
    slide = Slide.query.filter_by(presentation_id=p.id, position=position).one()
    return ((slide.content or {}).get("original_image") or {}).get("url", "")


def test_attached_pictures_go_on_the_slides_they_fit(app, user, monkeypatch):
    orchard, hive = _picture(app, user, "IMG_1.png"), _picture(app, user, "IMG_2.png", "blue")
    monkeypatch.setattr(gemini, "generate_json", lambda *a, **k: {"images": [
        {"n": 1, "subject": "apple orchard", "description": "An orchard in bloom.", "text": ""},
        {"n": 2, "subject": "wooden hive", "description": "A hive.", "text": "Output 2025: 41 kg"}]})
    read = attachments.read_pictures(user.id, [orchard, hive])
    p = _deck(user, ["Why bees matter", "Inside the hive", "Every orchard needs them"])
    ctx = ToolContext(user_id=user.id)
    assert pipeline.place_pictures(ctx, p, [orchard, hive], read) == []
    assert orchard in _image_of(p, 3) and hive in _image_of(p, 2) and not _image_of(p, 1)

    passages = [{"id": "P1", "text": "x", "ref": 1, "source": "a.pdf"}]
    pipeline.add_picture_passages(ctx, passages, read)
    assert [x["id"] for x in passages] == ["P2", "P3", "P1"] and "41 kg" in passages[1]["text"]


def test_a_deck_from_pictures_gets_its_subject_and_keeps_it(app, user, monkeypatch):
    pic = _picture(app, user, "IMG_1.png")
    monkeypatch.setattr(attachments, "read_pictures", lambda *_: [{"id": pic, "name": "IMG_1.png", "subject": "bee hives", "description": "Hives.", "text": ""}])
    monkeypatch.setattr(pipeline, "gather_material", lambda ctx, params, progress: ([], ""))
    monkeypatch.setattr(pipeline, "build_fact_sheet", lambda params, passages, web, gaps=None: [{"id": "F1", "claim": params["topic"], "source": passages[0]["id"]}])
    monkeypatch.setattr(pipeline, "build_storyline", lambda params, facts: {"slides": []})
    plan = pipeline.plan_deck(ToolContext(user_id=user.id), {"topic": "IMG", "image_ids": [pic], "topic_from_images": True}, lambda *_: None)
    assert plan["topic"] == "bee hives" and plan["facts"][0]["claim"] == "bee hives" and plan["passages"][0]["source"] == "IMG_1.png"


def test_the_ai_can_put_an_attached_picture_on_a_slide(app, user):
    pic, theirs = _picture(app, user), _picture(app, _user("b@example.com"))
    p = _deck(user, ["Why bees matter", "Inside the hive"])
    ctx = ToolContext(user_id=user.id)
    out = execute("auto_populate_visuals", {"presentation_id": p.id, "slide_numbers": [2], "image_ids": [pic]}, ctx)
    assert out["enriched_slides"] == 1 and pic in _image_of(p, 2)
    again = execute("auto_populate_visuals", {"presentation_id": p.id, "slide_numbers": [1], "image_ids": [theirs]}, ctx)
    assert "enriched_slides" not in again and not _image_of(p, 1)


def test_an_edit_names_the_version_after_the_message_only(app, user, monkeypatch):
    app.config["JOBS_INLINE"] = True
    pic, p = _picture(app, user), _deck(user, ["Why bees matter", "Inside the hive"])
    c = Conversation(user_id=user.id, active_presentation_id=p.id)
    db.session.add(c)
    db.session.flush()
    db.session.add(Message(conversation_id=c.id, role="user", content="Put this on slide 2", meta={"attachments": [{**_ref(pic, "image"), "name": "a.png", "size": 1}]}))
    db.session.commit()
    seen = {}

    def run(history, ctx, *_a, **_k):
        seen.update(history=history)
        execute("auto_populate_visuals", {"presentation_id": p.id, "slide_numbers": [2], "image_ids": [pic]}, ctx)
        return "Done."

    from services import versions
    end = versions.end_turn
    monkeypatch.setattr(versions, "end_turn", lambda pid, since, label: (seen.update(label=label), end(pid, since, label))[1])
    job = jobs.start_edit(app, user.id, c.id, p.id, "Put this on slide 2", run_agent_fn=run)
    db.session.expire_all()  # the job ran in its own session
    assert db.session.get(BackgroundJob, job.id).status == "done"
    assert seen["label"] == "Put this on slide 2" and pic in seen["history"][-1]["content"] and seen["history"][-1]["images"]
