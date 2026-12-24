"""Six-digit sign-in codes. Only a keyed hash is stored, and each email has its own limits."""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy.exc import IntegrityError

from database import db
from models import LoginCode

LIFETIME = timedelta(minutes=10)
RESEND_AFTER = timedelta(seconds=45)
WINDOW = timedelta(days=1)
MAX_TRIES = 5
MAX_SENDS_PER_DAY = 10


class TooManyCodes(Exception):
    pass


def _now():
    return datetime.now(timezone.utc)


def _utc(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _hash(email: str, code: str) -> str:
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, f"login-code:{email}:{code}".encode(), hashlib.sha256).hexdigest()


def create(email: str) -> str:
    """Replaces any earlier code for this email and returns the new one."""
    now = _now()
    LoginCode.query.filter(LoginCode.window_start < now - WINDOW).delete(synchronize_session=False)
    row = db.session.get(LoginCode, email, with_for_update=True)
    if row is None:
        row = LoginCode(email=email, window_start=now, sends=0)
        db.session.add(row)
    elif now - _utc(row.sent_at) < RESEND_AFTER:
        db.session.rollback()
        raise TooManyCodes("A code was just sent. Check your inbox, or wait a minute and ask again.")
    elif row.sends >= MAX_SENDS_PER_DAY:
        db.session.rollback()
        raise TooManyCodes("Too many codes were sent to this email today. Try again tomorrow, or continue with Google.")
    code = f"{secrets.randbelow(1_000_000):06d}"
    row.code_hash, row.expires_at, row.sent_at = _hash(email, code), now + LIFETIME, now
    row.tries, row.sends = 0, row.sends + 1
    try:
        db.session.commit()
    except IntegrityError:  # two first requests at the same moment
        db.session.rollback()
        raise TooManyCodes("A code was just sent. Check your inbox, or wait a minute and ask again.")
    return code


def check(email: str, code: str) -> bool:
    """True once for the right code. The try is counted before comparing, so parallel guesses cannot exceed the limit."""
    counted = LoginCode.query.filter(
        LoginCode.email == email, LoginCode.tries < MAX_TRIES, LoginCode.expires_at > _now()
    ).update({"tries": LoginCode.tries + 1}, synchronize_session=False)
    db.session.commit()
    if not counted:
        return False
    # Using the code up is one statement, so the same code cannot sign in twice
    used = LoginCode.query.filter_by(email=email, code_hash=_hash(email, code)).update(
        {"code_hash": "", "tries": MAX_TRIES}, synchronize_session=False)
    db.session.commit()
    return bool(used)
