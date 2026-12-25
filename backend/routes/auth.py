import re

from flask import Blueprint, current_app, g, redirect, request
from sqlalchemy.exc import IntegrityError

from database import db
from models import User
from services import accounts, counters, google_auth, human_check, login_codes, mailer
from services.google_auth import GoogleAuthError, GoogleNotConfigured
from utils.http import fail, issue_token, json_body, ok, renewed_token, require_auth, user_from_token

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _user_dict(u: User):
    return {"id": u.id, "email": u.email, "name": u.name, "avatar_url": u.avatar_url,
            "google_connected": google_auth.is_connected(u), "is_guest": getattr(u, "is_guest", False)}


@bp.post("/google")
def google_start():
    """Returns the Google consent URL. The browser stores `state` and compares it when it comes back."""
    data = request.get_json(silent=True) or {}
    return_to = data.get("return_to") or request.headers.get("Origin") or request.headers.get("Referer")
    try:
        url, state = google_auth.authorization_url(return_to=return_to)
    except GoogleNotConfigured:
        return fail("google_not_configured", "Google sign-in is not configured on this server.", 503)
    return ok({"auth_url": url, "state": state})


@bp.get("/google/callback")
def google_callback():
    """Google redirects the browser here. We exchange the code server-side, keep Google's tokens
    (encrypted), and send the browser back with our session token in the URL fragment."""
    state, code = request.args.get("state", ""), request.args.get("code", "")
    return_to = google_auth.get_state_return_to(state)

    if request.args.get("error"):
        error_type = request.args.get("error")
        current_app.logger.warning("Google OAuth error from provider: %s", error_type)
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="google_denied"))

    if not code or not google_auth.verify_state(state):
        current_app.logger.warning("Google OAuth callback rejected: missing code or invalid state")
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="invalid_state"))
    code_verifier = google_auth.get_state_code_verifier(state)
    try:
        info = google_auth.exchange_code(code, code_verifier=code_verifier)
    except GoogleNotConfigured:
        current_app.logger.warning("Google OAuth code exchange attempted while unconfigured")
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="google_not_configured"))
    except GoogleAuthError as e:
        current_app.logger.warning("Google OAuth exchange failed: %s", e)
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="google_failed"))
    except Exception as e:
        current_app.logger.exception("Unexpected error exchanging Google OAuth code: %s", e)
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="google_failed"))

    if not info.get("email") or not info.get("email_verified"):
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="email_unverified"))

    try:
        user_by_sub = User.query.filter_by(google_sub=info["sub"]).first() if info.get("sub") else None
        user_by_email = User.query.filter_by(email=info["email"]).first() if info.get("email") else None

        if user_by_sub and user_by_email and user_by_sub.id != user_by_email.id:
            # Reassign google_sub to primary email account to avoid unique constraint collision
            user_by_sub.google_sub = None
            db.session.flush()
            user = user_by_email
        elif user_by_sub:
            user = user_by_sub
        elif user_by_email:
            user = user_by_email
        else:
            user = User(email=info["email"])
            db.session.add(user)

        user.email = info["email"]
        user.google_sub = info["sub"]
        if not user.name and info.get("name"):
            user.name = str(info["name"])[:255]
        if not user.avatar_url and info.get("picture"):
            user.avatar_url = str(info["picture"])[:512]
        accounts.owner_proven(user)
        google_auth.store_grant(user, info.get("refresh_token"), info.get("scopes", []))
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Database error persisting Google OAuth user: %s", e)
        return redirect(google_auth.frontend_redirect(return_to=return_to, error="google_failed"))

    return redirect(google_auth.frontend_redirect(return_to=return_to, token=issue_token(user.id), state=state))


@bp.post("/google/disconnect")
@require_auth
def google_disconnect():
    google_auth.disconnect(g.user)
    return ok(_user_dict(g.user))


@bp.post("/dev-login")
def dev_login():
    """Development-only login. Disabled outside FLASK_ENV=development."""
    if not current_app.config.get("DEV_LOGIN_ENABLED"):
        return fail("not_found", "Not found.", 404)
    data, err = json_body({"email": str})
    if err:
        return err
    email = data["email"].strip().lower()[:255]
    if "@" not in email:
        return fail("invalid_request", "A valid email is required.")
    user = User.query.filter_by(email=email).first()
    if not user:
        name_part = email.split("@")[0].replace(".", " ").replace("_", " ").title()
        user = User(email=email, name=name_part)
        db.session.add(user)
        db.session.commit()
    return ok({"token": issue_token(user.id), "user": _user_dict(user)})


@bp.get("/options")
def sign_in_options():
    """Which ways of signing in this server can offer."""
    c = current_app.config
    return ok({"email": mailer.is_configured(), "google": bool(c.get("GOOGLE_CLIENT_ID") and c.get("GOOGLE_CLIENT_SECRET")),
               "human_check": human_check.site_key()})


def _not_human():
    from app import visitor_address
    if human_check.passed(visitor_address()):
        return None
    return fail("human_check_failed", "We could not confirm you are a person. Reload the page and try again.", 403)


def _email_from(data) -> str | None:
    email = data["email"].strip().lower()
    if len(email) > 254 or not re.fullmatch(r"[^@\s<>,;\"]+@[^@\s<>,;\"]+\.[^@\s<>,;\"]+", email):
        return None
    return None if User(email=email).is_guest else email


@bp.post("/email/send-code")
def send_email_code():
    """Email a six-digit code. The answer is the same whether or not the email has an account."""
    if not mailer.is_configured():
        return fail("email_not_configured", "Email sign-in is not available. Continue with Google or as a guest.", 503)
    data, err = json_body({"email": str})
    if err:
        return err
    email = _email_from(data)
    if not email:
        return fail("invalid_request", "Enter a valid email address.")
    err = _not_human()
    if err:
        return err
    try:
        code = login_codes.create(email)
    except login_codes.TooManyCodes as e:
        return fail("too_many_codes", str(e), 429)
    if not counters.take("emails", current_app.config.get("EMAIL_DAILY_CAP", 250)):
        current_app.logger.error("The daily limit for sign-in emails is reached")
        return fail("email_busy", "Too many sign-in emails were sent today. Continue with Google or as a guest, or try again tomorrow.", 429)
    try:
        mailer.send_login_code(email, code)
    except mailer.MailError as e:
        current_app.logger.error("Sign-in code could not be sent: %s", e)
        return fail("email_failed", "The code could not be sent. Try again in a minute, or continue with Google.", 502)
    return ok({"sent": True})


@bp.post("/email/verify-code")
def verify_email_code():
    data, err = json_body({"email": str, "code": str})
    if err:
        return err
    email, code = _email_from(data), "".join(data["code"].split())
    if not email or not re.fullmatch(r"[0-9]{6}", code) or not login_codes.check(email, code):
        return fail("wrong_code", "That code is wrong or has expired. Check it, or ask for a new one.", 403)
    user = User.query.filter_by(email=email).first()
    if not user:
        user = User(email=email, name=email.split("@")[0].replace(".", " ").replace("_", " ").title()[:255])
        db.session.add(user)
    accounts.owner_proven(user)
    try:
        db.session.commit()
    except IntegrityError:  # the account was created by another request a moment ago
        db.session.rollback()
        user = User.query.filter_by(email=email).one()
        accounts.owner_proven(user)
        db.session.commit()
    return ok({"token": issue_token(user.id), "user": _user_dict(user)})


@bp.post("/claim-guest")
@require_auth
def claim_guest():
    """After signing in from a guest session: bring the guest's work along. Needs the guest's own token."""
    data, err = json_body({"guest_token": str})
    if err:
        return err
    owner = g.user
    guest, _ = user_from_token(data["guest_token"])
    if owner.is_guest or not guest or not guest.is_guest:
        return fail("invalid_request", "There is no guest work to move.")
    try:
        accounts.move_guest_work(guest, owner)
    except accounts.GuestBusy:
        return fail("job_in_progress", "Your guest deck is still being made. It moves here when it is ready.", 409)
    return ok({"moved": True})


@bp.post("/logout-everywhere")
@require_auth
def logout_everywhere():
    if g.user.is_guest:
        return fail("invalid_request", "A guest session exists only in this browser.")
    accounts.sign_out_everywhere(g.user)
    db.session.commit()
    return ok({"signed_out": True})


@bp.post("/guest-login")
def guest_login():
    """1-Click instant guest pass so anyone can try SlideMind AI immediately."""
    import uuid

    err = _not_human()
    if err:
        return err
    if not counters.take("guests", current_app.config.get("GUEST_DAILY_CAP", 300)):
        return fail("guests_full", "Too many guest sessions were started today. Sign in with Google or email instead, or come back tomorrow.", 429)
    guest_id = uuid.uuid4().hex[:12]
    email = f"guest_{guest_id}@slidemind.ai"
    user = User(email=email, name=f"Guest Explorer #{guest_id[:6]}")
    db.session.add(user)
    db.session.commit()
    return ok({"token": issue_token(user.id), "user": _user_dict(user)})


@bp.get("/me")
@require_auth
def me():
    token = renewed_token(g.user, g.token_age)
    return ok({**_user_dict(g.user), **({"token": token} if token else {})})


@bp.get("/export-data")
@require_auth
def export_user_data():
    """GDPR Article 20: Right to data portability. Exports all user data as JSON."""
    from datetime import datetime, timezone
    from models import BrandTemplate, Conversation, Document, Presentation

    presentations = [
        {
            "id": p.id,
            "title": p.title,
            "settings": p.settings,
            "slides": [
                {
                    "position": s.position,
                    "title": s.title,
                    "content": s.content,
                    "speaker_notes": s.speaker_notes,
                }
                for s in p.slides
            ],
            "created_at": p.created_at.isoformat() if p.created_at else None,
            "updated_at": p.updated_at.isoformat() if p.updated_at else None,
        }
        for p in Presentation.query.filter_by(user_id=g.user.id).all()
    ]
    conversations = [
        {
            "id": c.id,
            "title": c.title,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "messages": [
                {"role": m.role, "content": m.content, "created_at": m.created_at.isoformat() if m.created_at else None}
                for m in c.messages
            ]
        }
        for c in Conversation.query.filter_by(user_id=g.user.id).all()
    ]
    docs = [
        {"id": d.id, "filename": d.filename, "file_type": d.file_type, "page_count": d.page_count}
        for d in Document.query.filter_by(user_id=g.user.id).all()
    ]
    return ok({
        "user": _user_dict(g.user),
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "presentations": presentations,
        "conversations": conversations,
        "documents": docs,
        "templates": [{"id": t.id, "name": t.name, **t.data} for t in BrandTemplate.query.filter_by(user_id=g.user.id).all()],
    })


@bp.post("/delete-account")
@require_auth
def delete_user_account():
    """GDPR Article 17: Right to erasure. Permanently deletes account and cascades all associated data."""
    accounts.delete(g.user)
    return ok({"deleted": True, "message": "Account and all associated data have been permanently deleted."})
