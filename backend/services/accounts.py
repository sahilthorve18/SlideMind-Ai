"""Account rules shared by every way of signing in."""
import logging
from datetime import datetime, timedelta, timezone

from flask import current_app

from database import db
from models import (BackgroundJob, BrandTemplate, Conversation, Document, DocumentChunk, LoginCode, Presentation, StoredFile,
                    ToolExecutionLog, User, VisualAsset)
from services import counters, google_auth, jobs, storage


class GuestBusy(Exception):
    pass


def owner_proven(user: User) -> None:
    """Google or an emailed code just proved who owns this address.

    The first time, every older session is ended: before codes existed, anyone could open an account
    under someone else's email, and that person must not stay signed in next to the real owner.
    """
    if user.session_version is None:
        user.session_version = 1


def sign_out_everywhere(user: User) -> None:
    user.session_version = (user.session_version or 0) + 1


def move_guest_work(guest: User, owner: User) -> None:
    """Give a guest's decks, chats and files to the account they signed in to, then remove the guest."""
    if jobs.active_job_for(guest.id):
        raise GuestBusy()
    have = {h for (h,) in db.session.query(Document.content_hash).filter_by(user_id=owner.id)}
    for d in Document.query.filter_by(user_id=guest.id).all():
        if d.content_hash in have:
            db.session.delete(d)  # the account already holds this exact file
        else:
            d.user_id = owner.id
    db.session.flush()
    for model in (Presentation, Conversation, BrandTemplate, BackgroundJob, VisualAsset, DocumentChunk, ToolExecutionLog):
        model.query.filter_by(user_id=guest.id).update({"user_id": owner.id}, synchronize_session=False)
    db.session.expire_all()
    User.query.filter_by(id=guest.id).delete(synchronize_session=False)
    db.session.commit()


def delete(user: User) -> None:
    """Remove the account and everything that belongs to it, stored files included."""
    google_auth.disconnect(user)
    uid, email = user.id, user.email
    for asset in VisualAsset.query.filter_by(user_id=uid).all():
        storage.delete_asset_file(asset.storage_key, asset.storage_provider)
        db.session.delete(asset)
    # files are saved under "<user id>/", which also catches any whose record is already gone
    StoredFile.query.filter(StoredFile.storage_key.startswith(f"{uid}/", autoescape=True)).delete(synchronize_session=False)
    BrandTemplate.query.filter_by(user_id=uid).delete(synchronize_session=False)
    ToolExecutionLog.query.filter_by(user_id=uid).delete(synchronize_session=False)
    LoginCode.query.filter_by(email=email).delete(synchronize_session=False)
    for model in (Presentation, Conversation, Document, BackgroundJob):
        for row in model.query.filter_by(user_id=uid).all():
            db.session.delete(row)
    db.session.delete(user)
    db.session.commit()


def seen(user: User) -> None:
    """Notes, at most once a day, that a guest is still using their session; unused guest sessions are deleted."""
    now = datetime.now(timezone.utc)
    last = user.updated_at if user.updated_at.tzinfo else user.updated_at.replace(tzinfo=timezone.utc)
    if user.is_guest and now - last > timedelta(days=1):
        user.updated_at = now
        db.session.commit()


def remove_idle_guests(batch: int = 25) -> int:
    """Deletes guest sessions nobody used for GUEST_IDLE_DAYS, with their decks and files. Their sign-in has expired by
    then (a session lasts 30 days), so nobody can reach that work any more."""
    days = current_app.config.get("GUEST_IDLE_DAYS", 30)
    now = datetime.now(timezone.utc)
    # visits are only noted since this clean-up exists: wait one full period, so nobody active before it is taken for idle
    started = datetime.strptime(counters.first_day("guest-cleanup"), "%Y-%m-%d").replace(tzinfo=timezone.utc)
    if days < 30 or now - started < timedelta(days=days):
        return 0
    idle = (User.query.filter(User.email.like("guest\\_%@slidemind.ai", escape="\\"), User.updated_at < now - timedelta(days=days))
            .order_by(User.updated_at).limit(batch).all())
    removed = 0
    for guest in idle:
        if guest.is_guest and not jobs.active_job_for(guest.id):
            delete(guest)
            removed += 1
    return removed


def daily_cleanup() -> None:
    if not counters.take("cleanup", 1):
        return
    counters.clear_old()
    removed = remove_idle_guests()
    if removed:
        logging.getLogger(__name__).info("Removed %d guest sessions that were not used any more", removed)
