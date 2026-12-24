"""Keeps research and picture search results for a week, so a second deck on the same topic starts faster and asks the free
services less. On Postgres it is stored in the database (the free server forgets its memory whenever it sleeps); on SQLite,
where a second writer would block a running job, it stays in memory. Only public material goes in, under a hashed key."""
import hashlib
import logging
import threading
from datetime import datetime, timedelta, timezone

from database import db

log = logging.getLogger(__name__)
DAYS = 7
_memory: dict[str, tuple[datetime, object]] = {}
_lock = threading.Lock()


def _stored() -> bool:
    return db.engine.dialect.name != "sqlite"


def _key(kind: str, parts) -> str:
    text = "\x1f".join([kind, *(" ".join(str(p).lower().split()) for p in parts)])
    return hashlib.sha256(text.encode()).hexdigest()


def clear() -> None:
    with _lock:
        _memory.clear()


def remember(kind: str, parts, make):
    """The saved result for these parts, else make() saved for next time. Empty results are not saved: they are often a hiccup."""
    from flask import current_app
    if not current_app or current_app.config.get("TESTING") and not current_app.config.get("TOPIC_CACHE"):
        return make()
    key, now = _key(kind, parts), datetime.now(timezone.utc)
    hit = _read(key, now)
    if hit is not None:
        return hit
    value = make()
    if value:
        _write(key, value, now)
    return value


def _read(key, now):
    with _lock:
        hit = _memory.get(key)
    if hit and hit[0] > now:
        return hit[1]
    try:
        if _stored():
            from models import TopicCache
            t = TopicCache.__table__
            with db.engine.connect() as c:  # its own connection: never part of the job's transaction
                return c.execute(t.select().with_only_columns(t.c.value).where(t.c.key == key, t.c.expires_at > now)).scalar()
    except Exception as e:  # noqa: BLE001 - a cache must never stop a deck
        log.warning("Topic cache read failed: %s", e)
    return None


def _write(key, value, now):
    until = now + timedelta(days=DAYS)
    with _lock:
        if len(_memory) > 300:
            _memory.clear()
        _memory[key] = (until, value)
    try:
        if _stored():
            from models import TopicCache
            t = TopicCache.__table__
            with db.engine.begin() as c:
                c.execute(t.delete().where((t.c.key == key) | (t.c.expires_at < now)))
                c.execute(t.insert().values(key=key, value=value, expires_at=until))
    except Exception as e:  # noqa: BLE001
        log.warning("Topic cache write failed: %s", e)
