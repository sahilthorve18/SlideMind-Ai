"""Deck history for chat: one saved version per chat turn, linked to the message that produced it.

The original deck is saved when it is generated, so the first edit never destroys it. Each later turn
that changes the deck ends with exactly one version (the tools' intermediate snapshots are collapsed),
which is what the chat shows under that message and what "restore" brings back.
"""
import json
from types import SimpleNamespace

from database import db
from models import Presentation, PresentationVersion


def _latest(pid: str):
    return (PresentationVersion.query.filter_by(presentation_id=pid)
            .order_by(PresentationVersion.version_number.desc()).first())


def _ref(v) -> dict | None:
    return {"id": v.id, "number": v.version_number} if v else None


def _state(p: Presentation) -> dict:
    return {"title": p.title, "settings": p.settings,
            "slides": [{"position": s.position, "title": s.title, "content": s.content, "notes": s.speaker_notes}
                       for s in sorted(p.slides, key=lambda s: s.position)]}


def same_as_live(p: Presentation, snapshot) -> bool:
    """True when a stored snapshot equals the deck as it stands (compared as JSON: storage turns tuples into lists)."""
    def norm(o):
        return json.dumps(o, sort_keys=True, default=str)
    return isinstance(snapshot, dict) and norm(snapshot) == norm(_state(p))


def _add(p: Presentation, number: int, reason: str):
    v = PresentationVersion(presentation_id=p.id, version_number=number, reason=(reason or "saved revision")[:255], snapshot=_state(p))
    db.session.add(v)
    db.session.flush()
    return v


def save_original(pid: str | None, reason: str = "Original deck", refresh: bool = False) -> dict | None:
    """Make sure the newest version is the deck as it stands. Returns {"id", "number"} of that version.

    refresh=True rewrites the newest version in place (used right after generation, whose own snapshot is
    taken before the final quality pass); otherwise a differing deck gets a new version.
    """
    p = db.session.get(Presentation, pid) if pid else None
    if not p or not p.slides:
        return None
    v = _latest(p.id)
    if not v:
        v = _add(p, 1, reason)
    elif not same_as_live(p, v.snapshot):
        if refresh:
            v.snapshot, v.reason = _state(p), reason[:255]
        else:
            v = _add(p, v.version_number + 1, reason)
    db.session.commit()
    return _ref(v)


def begin_turn(pid: str | None) -> int:
    """Call before a chat turn edits the deck. Returns the newest version number to compare against afterwards."""
    ref = save_original(pid, "Before chat edits")
    return ref["number"] if ref else 0


def end_turn(pid: str | None, since: int, reason: str) -> dict | None:
    """Call after a chat turn. If the deck changed, leaves ONE version for the turn and returns its reference."""
    p = db.session.get(Presentation, pid) if pid else None
    if not p or not p.slides:
        return None
    made = (PresentationVersion.query.filter(PresentationVersion.presentation_id == p.id,
                                             PresentationVersion.version_number > since).all())
    last = _latest(p.id)
    if not made and last and same_as_live(p, last.snapshot):
        return None        # nothing changed in this turn
    for v in made:
        db.session.delete(v)
    db.session.flush()
    v = _add(p, since + 1, reason)
    db.session.commit()
    return _ref(v)


def preview_objects(p: Presentation, snap: dict):
    """Stand-ins for a Presentation and its slides built from a snapshot, for rendering without touching the DB."""
    slides = [SimpleNamespace(position=i, title=str(sl.get("title") or f"Slide {i}"), content=sl.get("content") or {},
                              speaker_notes=sl.get("notes") if sl.get("notes") is not None else sl.get("speaker_notes"),
                              presentation=None)
              for i, sl in enumerate(sorted(snap.get("slides") or [], key=lambda x: x.get("position", 0)), start=1)]
    settings = snap.get("settings") if isinstance(snap.get("settings"), dict) else (p.settings or {})
    return SimpleNamespace(id=p.id, user_id=p.user_id, title=str(snap.get("title") or p.title), settings=settings, slides=slides)
