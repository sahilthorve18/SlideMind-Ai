"""Cloudflare Turnstile: an "are you human" check before a guest session or a sign-in email.

Off until both TURNSTILE_SITE_KEY and TURNSTILE_SECRET_KEY are set. The browser gets a one-time token from
Cloudflare and sends it along; only Cloudflare can say whether it is real.
"""
import logging

import requests
from flask import current_app, request

VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
log = logging.getLogger(__name__)


def site_key() -> str | None:
    """The public key for the browser, or None while the check is off."""
    c = current_app.config
    return c.get("TURNSTILE_SITE_KEY") if c.get("TURNSTILE_SITE_KEY") and c.get("TURNSTILE_SECRET_KEY") else None


def passed(address: str | None = None) -> bool:
    """True when the check is off, or the request carries a token Cloudflare confirms."""
    if not site_key():
        return True
    token = (request.get_json(silent=True) or {}).get("human_token")
    if not isinstance(token, str) or not token or len(token) > 2048:
        return False
    try:
        r = requests.post(VERIFY_URL, timeout=8, data={"secret": current_app.config["TURNSTILE_SECRET_KEY"], "response": token,
                                                        **({"remoteip": address} if address else {})})
        answer = r.json() if r.status_code == 200 else None
    except (requests.RequestException, ValueError) as e:
        answer = None
        log.warning("Human check could not reach Cloudflare: %s", type(e).__name__)
    if not isinstance(answer, dict):
        # Cloudflare itself is down: the daily caps still hold, so visitors are let in instead of locking everyone out
        return True
    if not answer.get("success"):
        log.info("Human check refused: %s", answer.get("error-codes"))
    return bool(answer.get("success"))
