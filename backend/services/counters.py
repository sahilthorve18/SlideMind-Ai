"""Small daily counters kept in the database, so limits hold across restarts and for the whole site."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError

from database import db
from models import DailyCount

KEPT = "keep:"  # keys that are not cleared after their day


def today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def take(key: str, limit: int, day: str | None = None) -> bool:
    """Count one use of `key` today. False, and nothing counted, when the limit is already reached."""
    day = day or today()
    if limit <= 0:
        return False
    for _ in range(2):
        counted = DailyCount.query.filter(DailyCount.day == day, DailyCount.key == key, DailyCount.count < limit).update(
            {"count": DailyCount.count + 1}, synchronize_session=False)
        db.session.commit()
        if counted:
            return True
        if db.session.get(DailyCount, (day, key)):
            return False
        try:
            db.session.add(DailyCount(day=day, key=key, count=1))
            db.session.commit()
            return True
        except IntegrityError:  # another request made the row a moment ago: count on it
            db.session.rollback()
    return False


def used(key: str) -> int:
    row = db.session.get(DailyCount, (today(), key))
    return row.count if row else 0


def first_day(key: str) -> str:
    """The day this was first asked, remembered for good."""
    row = DailyCount.query.filter_by(key=KEPT + key).first()
    if row:
        return row.day
    try:
        db.session.add(DailyCount(day=today(), key=KEPT + key, count=0))
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
    return DailyCount.query.filter_by(key=KEPT + key).first().day


def clear_old() -> None:
    cutoff = (datetime.now(timezone.utc) - timedelta(days=2)).strftime("%Y-%m-%d")
    DailyCount.query.filter(DailyCount.day < cutoff, ~DailyCount.key.startswith(KEPT, autoescape=True)).delete(synchronize_session=False)
    db.session.commit()
