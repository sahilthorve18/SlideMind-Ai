"""How many decks one account may make."""
from datetime import datetime, timedelta, timezone

from flask import current_app

from models import BackgroundJob, Presentation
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
