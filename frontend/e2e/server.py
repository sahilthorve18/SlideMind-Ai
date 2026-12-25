"""Backend for the browser tests: a throwaway database, no AI and no email. Never used by the real site."""
import os
import sys
import tempfile
from pathlib import Path

os.environ.update(SLIDEMIND_SKIP_AUTOAPP="1", FLASK_ENV="testing", GEMINI_API_KEY="", GROQ_API_KEY="", BREVO_API_KEY="e2e")
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "backend"))

from app import create_app  # noqa: E402
from database import db  # noqa: E402
from flask import g, jsonify  # noqa: E402
from models import Conversation, Message, Presentation, ShareLink, Slide  # noqa: E402
from rag import embed  # noqa: E402
from routes import conversations  # noqa: E402
from services import mailer  # noqa: E402
from utils.http import require_auth  # noqa: E402

folder = Path(tempfile.mkdtemp(prefix="slidemind-e2e-"))
app = create_app({"TESTING": True, "SECRET_KEY": "e2e", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{(folder / 'e2e.sqlite3').as_posix()}",
                  "RATELIMIT_ENABLED": False, "MAIL_FROM": "e2e@example.com", "GEMINI_API_KEY": "", "IS_PROD": False})
codes = {}
mailer.send_login_code = codes.__setitem__
embed.embed_texts = lambda texts, *_: [[1.0] + [0.0] * (embed.EMBED_DIM - 1) for _ in texts]
conversations.run_agent = lambda *_a, **_k: "I read your files."


@app.get("/api/e2e/code/<email>")
def code(email):
    return jsonify(codes.get(email))


@app.post("/api/e2e/deck")
@require_auth
def deck():
    """Gives the signed-in visitor a finished two-slide deck with a share link, and a chat that shows it."""
    p = Presentation(user_id=g.user.id, title="Why bees matter", settings={"theme": "swiss_minimal"}, status="draft")
    db.session.add(p)
    db.session.flush()
    specs = [{"kind": "title", "tagline": "A short tour", "blocks": []},
             {"kind": "content", "blocks": [{"type": "bullets", "items": ["Bees pollinate crops", "Colonies need wild flowers"]}]}]
    for i, (title, spec) in enumerate(zip(("Why bees matter", "Food depends on bees"), specs), 1):
        db.session.add(Slide(presentation_id=p.id, position=i, title=title, content={"layout": "composed", "spec": spec}))
    db.session.add(ShareLink(presentation_id=p.id, token=f"share-{p.id}"))
    chat = Conversation(user_id=g.user.id, title="Bees", active_presentation_id=p.id)
    chat.messages.append(Message(role="assistant", content="Your deck is ready.", meta={"presentation_id": p.id}))
    db.session.add(chat)
    db.session.commit()
    return jsonify({"id": p.id, "share": f"share-{p.id}", "chat": chat.id})


if __name__ == "__main__":
    app.run(port=5000, threaded=True)
