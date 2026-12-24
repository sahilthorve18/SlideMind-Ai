"""Sends the sign-in code by email through Brevo's web API (free: 300 emails a day).

A web API is used because Render's free plan blocks the normal mail ports.
"""
import requests
from flask import current_app

API_URL = "https://api.brevo.com/v3/smtp/email"


class MailError(Exception):
    pass


def _to_console() -> bool:
    """Local development without a key: the code is written to the server log instead of being emailed."""
    c = current_app.config
    return bool(c.get("DEV_LOGIN_ENABLED")) and not c.get("IS_PROD") and not c.get("BREVO_API_KEY")


def is_configured() -> bool:
    c = current_app.config
    return bool(c.get("BREVO_API_KEY") and c.get("MAIL_FROM")) or _to_console()


def send_login_code(email: str, code: str) -> None:
    if _to_console():
        current_app.logger.info("Sign-in code for local testing: %s", code)
        return
    c = current_app.config
    text = (f"Your SlideMind sign-in code is {code}\n\nIt works once and expires in 10 minutes. "
            "If you did not ask for it, you can ignore this email.")
    body = {
        "sender": {"name": "SlideMind", "email": c["MAIL_FROM"]},
        "to": [{"email": email}],
        "subject": f"{code} is your SlideMind code",
        "textContent": text,
        "htmlContent": (
            '<div style="font-family:Arial,sans-serif;max-width:420px;margin:0 auto;padding:24px;color:#17191e">'
            '<p style="font-size:15px">Your SlideMind sign-in code is</p>'
            f'<p style="font-size:32px;font-weight:700;letter-spacing:6px;margin:12px 0">{code}</p>'
            '<p style="font-size:13px;color:#5b5d66">It works once and expires in 10 minutes. '
            "If you did not ask for it, you can ignore this email.</p></div>"
        ),
    }
    try:
        r = requests.post(API_URL, json=body, headers={"api-key": c["BREVO_API_KEY"], "accept": "application/json"}, timeout=10)
    except requests.RequestException as e:
        raise MailError(type(e).__name__) from e
    if r.status_code >= 300:
        raise MailError(f"status {r.status_code}: {r.text[:200]}")
