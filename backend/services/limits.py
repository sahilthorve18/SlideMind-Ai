"""How many decks one account may make."""
import time
from datetime import datetime, timedelta, timezone
from functools import wraps

from flask import current_app, g

from database import db

from models import BackgroundJob, Presentation
from services import counters
from services.jobs import KIND
from utils.http import fail


def guest_limit_error(user, **details):
    if not user.is_guest:
        return None
    limit = current_app.config.get("GUEST_MAX_PRESENTATIONS", 3)
    count = Presentation.query.filter_by(user_id=user.id).count()
    if count < limit:
        return None
    return fail("guest_limit_reached",
                f"Guest accounts are limited to {limit} presentations. Sign in to make more; your decks come with you.",
                403, {"limit": limit, "count": count, **details})


def deck_limit_error(user, **details):
    """The guest limit, then the daily limit every account has. Failed tries are not counted."""
    err = guest_limit_error(user, **details)
    if err:
        return err
    limit = current_app.config.get("DAILY_DECK_LIMIT", 10)
    since = datetime.now(timezone.utc) - timedelta(days=1)
    count = BackgroundJob.query.filter(BackgroundJob.user_id == user.id, BackgroundJob.kind == KIND,
                                       BackgroundJob.status != "failed", BackgroundJob.created_at > since).count()
    if count < limit:
        return None
    return fail("daily_limit_reached",
                f"You have made {limit} presentations in the last 24 hours, which is the limit while SlideMind is free. "
                "You can still edit and export your decks.", 429, {"limit": limit, "count": count, **details})


def uses_ai(fn):
    """For pages that call the AI service: each account has a daily allowance, so one cannot use up the quota all share.
    Goes below @require_auth."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        c = current_app.config
        limit = c.get("GUEST_DAILY_AI_LIMIT", 40) if g.user.is_guest else c.get("DAILY_AI_LIMIT", 200)
        if not counters.take(f"ai:{g.user.id}", limit):
            return fail("daily_limit_reached",
                        f"You have used today's {limit} AI requests, the limit while SlideMind is free. It resets at midnight UTC."
                        + (" Signing in gives you more." if g.user.is_guest else "") + " You can still view and export your decks.",
                        429, {"limit": limit})
        return fn(*args, **kwargs)

    return wrapper


_db_size = {"at": 0.0, "mb": 0.0}


def storage_full_error():
    """Refuses uploads shortly before the database is full: a full database stops the whole site."""
    if db.engine.dialect.name != "postgresql":
        return None
    if time.monotonic() - _db_size["at"] > 60:
        size = db.session.execute(db.text("SELECT pg_database_size(current_database())")).scalar() or 0
        _db_size.update(at=time.monotonic(), mb=size / 1024 / 1024)
    if _db_size["mb"] < current_app.config.get("DATABASE_LIMIT_MB", 450):
        return None
    current_app.logger.error("Uploads are refused: the database holds %d MB", _db_size["mb"])
    return fail("storage_full", "SlideMind's storage is full at the moment, so new files cannot be saved. Please try again later.", 507)


def asset_quota_error(user, new_bytes: int):
    from routes.assets import user_asset_quota_bytes
    c = current_app.config
    mb = c.get("GUEST_ASSET_QUOTA_MB", 20) if user.is_guest else c.get("ASSET_QUOTA_MB", 100)
    if user_asset_quota_bytes(user.id) + new_bytes <= mb * 1024 * 1024:
        return None
    return fail("quota_exceeded", f"Your pictures would take more than the {mb} MB each account can store. Delete some in My resources"
                + (", or sign in for more room." if user.is_guest else "."), 413, {"limit_mb": mb})
