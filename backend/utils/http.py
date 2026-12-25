"""Structured responses, validation helpers and auth."""
import time
from functools import wraps

from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from database import db
from models import User

DAY = 60 * 60 * 24
TOKEN_MAX_AGE = DAY * 30
UNPROVEN_MAX_AGE = DAY * 7
RENEW_AFTER = DAY


def ok(data=None, status=200):
    return jsonify({"ok": True, "data": data}), status


def fail(code: str, message: str, status=400, details=None):
    body = {"ok": False, "error": {"code": code, "message": message}}
    if details:
        body["error"]["details"] = details
    return jsonify(body), status


def not_implemented(feature: str, phase: int):
    return fail("not_implemented", f"{feature} is not available yet (planned for Phase {phase}).", 501)


def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="slidemind-auth")


def issue_token(user_id: str) -> str:
    user = db.session.get(User, user_id)
    return _serializer().dumps({"uid": user_id, "v": (user.session_version or 0) if user else 0})


def user_from_token(token: str) -> tuple[User | None, float]:
    """(user, age of the token in seconds), or (None, 0) when the session is not valid any more."""
    try:
        payload, issued = _serializer().loads(token or "", max_age=TOKEN_MAX_AGE, return_timestamp=True)
    except (BadSignature, SignatureExpired):
        return None, 0
    if not isinstance(payload, dict) or not payload.get("uid"):
        return None, 0
    age = time.time() - issued.timestamp()
    db.session.expire_all()
    user = db.session.get(User, payload["uid"])
    if not user or payload.get("v", 0) != (user.session_version or 0):
        return None, 0
    # Accounts whose email was never proven keep the old one-week limit and are not renewed
    if age > UNPROVEN_MAX_AGE and not (user.is_guest or user.session_version):
        return None, 0
    return user, age


def renewed_token(user: User, age: float) -> str | None:
    """A fresh token when the current one is more than a day old, so people who keep visiting stay signed in."""
    if age > RENEW_AFTER and (user.is_guest or user.session_version):
        return issue_token(user.id)
    return None


def require_auth(fn):
    """Only the Authorization header counts. A cookie would be sent by the browser from any website."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        if not header.startswith("Bearer "):
            return fail("unauthorized", "Missing credentials.", 401)
        user, age = user_from_token(header[7:].strip())
        if not user:
            return fail("unauthorized", "Invalid or expired session.", 401)
        g.user, g.token_age = user, age
        if user.is_guest:
            from services import accounts
            accounts.seen(user)
        return fn(*args, **kwargs)

    return wrapper


def json_body(required: dict):
    """Validate a JSON body. `required` maps field -> expected type (or tuple of types).
    Returns (data, error_response)."""
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, fail("invalid_request", "Expected a JSON object body.")
    for field, typ in required.items():
        if field not in data or not isinstance(data[field], typ):
            return None, fail("invalid_request", f"Field '{field}' is missing or invalid.")
    return data, None


def clean_text(value: str, max_len: int = 8000) -> str:
    """Strip control characters and cap length. Rendering escapes happen on the client."""
    value = "".join(ch for ch in value if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    return value.strip()[:max_len]
