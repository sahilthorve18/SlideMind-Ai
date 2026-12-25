"""SlideMind AI Flask application factory."""
import logging
import os
import uuid

from flask import Flask, current_app, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.exceptions import HTTPException

from config import Config
from database import db

PRODUCTION_SITE = "https://slide-mind-ai-delta.vercel.app"


def visitor_address() -> str:
    """The visitor's own address, so request limits count people and not the proxy in front of the server."""
    header = current_app.config.get("CLIENT_IP_HEADER")
    return (request.headers.get(header) if header else None) or get_remote_address()


def create_app(overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config)
    env_name = os.getenv("FLASK_ENV", os.getenv("ENV", app.config.get("ENV", "development"))).lower()
    is_prod = env_name in ("production", "prod")
    app.config["ENV"] = env_name
    app.config["IS_PROD"] = is_prod
    default_dev_login = "false" if is_prod else ("true" if env_name == "development" else str(bool(app.config.get("DEV_LOGIN_ENABLED"))).lower())
    app.config["DEV_LOGIN_ENABLED"] = os.getenv("DEV_LOGIN_ENABLED", default_dev_login).lower() in ("true", "1")
    app.config["RATELIMIT_STORAGE_URI"] = os.getenv("REDIS_URL", os.getenv("RATELIMIT_STORAGE_URI", app.config.get("RATELIMIT_STORAGE_URI", "memory://")))
    if overrides:
        app.config.update(overrides)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if app.config.get("IS_PROD"):
        secret = app.config.get("SECRET_KEY") or ""
        if secret in ("", "dev-only-change-me"):
            raise RuntimeError("SECRET_KEY must be set to a unique value in production.")
        rate_store = app.config.get("RATELIMIT_STORAGE_URI") or ""
        if rate_store.startswith("memory"):
            logging.warning("RATELIMIT_STORAGE_URI using in-memory store. For multi-worker clusters, configure Redis.")

    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)  # the host name is never taken from a request header

    # Exact addresses only: a name pattern would also trust sites that strangers register
    configured = [app.config.get("FRONTEND_URL") or "", *app.config.get("FRONTEND_ORIGINS", []), PRODUCTION_SITE]
    if not app.config.get("IS_PROD"):
        configured += [f"http://{host}:{port}" for host in ("localhost", "127.0.0.1") for port in (3000, 5000, 5173)]
    if app.config.get("IS_PROD"):  # the live server never trusts a page served from someone's own computer
        configured = [o for o in configured if o.startswith("https://")]
    cors_origins = sorted({o.rstrip("/") for o in configured if o})

    CORS(
        app,
        resources={
            r"/api/*": {"origins": cors_origins},
            r"/healthz": {"origins": "*"},
        },
        allow_headers=["Content-Type", "Authorization", "X-Requested-With"],
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "PATCH"],
        expose_headers=["X-RateLimit-Remaining"],
    )
    db.init_app(app)
    limiter = Limiter(key_func=visitor_address, app=app, headers_enabled=True, default_limits=[app.config["RATELIMIT_DEFAULT"]])
    app.request_limiter = limiter  # the limited pages only hold a weak reference to it

    from routes import ALL_BLUEPRINTS
    for bp in ALL_BLUEPRINTS:
        app.register_blueprint(bp)

    from routes.auth import export_user_data, delete_user_account
    app.add_url_rule("/api/user/export-data", view_func=export_user_data, methods=["GET"])
    app.add_url_rule("/api/user/delete-account", view_func=delete_user_account, methods=["POST"])

    # Chat and uploads trigger limited Gemini calls or disk/DB writes: throttle harder than default.
    # limit() returns a new function, which has to replace the page's own function or nothing is limited.
    uploads = app.config.get("UPLOAD_RATE_LIMIT", "15 per minute")
    for endpoint, limit in {
        "conversations.chat": app.config.get("CHAT_RATE_LIMIT", "15 per minute"),
        "auth.guest_login": app.config.get("GUEST_RATE_LIMIT", "20 per hour"),
        "auth.send_email_code": "10 per hour",
        "auth.verify_email_code": "30 per hour",
        "documents.upload": uploads,
        "sharing.upload_template": uploads,
        "assets.upload_asset": uploads,
        "sharing.public_deck": "60 per minute",
        # these ask the AI service, whose free quota all visitors share
        "research.do_research": "10 per minute",
        "presentations.regenerate_slide": "20 per minute",
        "presentations.get_visual_candidates": "20 per minute",
        "presentations.switch_slide_to_diagram": "10 per minute",
        "presentations.fix_intelligence": "10 per minute",
        "presentations.create_presentation": "10 per minute",
        "rehearsal.practice_slide": "20 per minute",
        "rehearsal.practice_deck": "10 per minute",
    }.items():
        app.view_functions[endpoint] = limiter.limit(limit)(app.view_functions[endpoint])

    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if app.config.get("IS_PROD"):
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.get("/healthz")
    @app.get("/api/health")
    def health():
        # the uptime monitor calls this every few minutes, which makes it the clock for the daily clean-up
        try:
            from services import accounts
            accounts.daily_cleanup()
        except Exception:  # noqa: BLE001 - the health check must answer whatever happens
            db.session.rollback()
            app.logger.exception("Daily clean-up failed")
        return jsonify({"ok": True, "data": {"status": "healthy"}})

    @app.errorhandler(HTTPException)
    def http_error(e):
        if e.code == 429:
            return jsonify({"ok": False, "error": {"code": "too_many_requests", "message": "That was a lot of requests. Wait a little and try again."}}), 429
        return jsonify({"ok": False, "error": {"code": e.name.lower().replace(" ", "_"), "message": e.description}}), e.code

    @app.errorhandler(Exception)
    def unhandled(e):
        # The same short ID goes to the visitor and the server log, so a report can be matched to its cause
        error_id = uuid.uuid4().hex[:8]
        app.logger.exception("Unhandled error %s on %s %s", error_id, request.method, request.path)
        return jsonify({"ok": False, "error": {"code": "internal_error", "details": {"error_id": error_id},
                                               "message": f"Something went wrong on our side. If you report it, mention error {error_id}."}}), 500

    with app.app_context():
        import models  # noqa: F401  (register tables)
        if db.engine.dialect.name == "sqlite":
            from sqlalchemy import text
            with db.engine.begin() as conn:
                conn.execute(text("PRAGMA journal_mode=WAL"))
                conn.execute(text("PRAGMA busy_timeout=60000"))
        if db.engine.dialect.name == "postgresql":
            from sqlalchemy import text
            with db.engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        db.create_all()
        from database.schema_guard import add_missing_columns
        add_missing_columns()

    return app


app = create_app() if os.getenv("SLIDEMIND_SKIP_AUTOAPP") != "1" else None

if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=os.getenv("FLASK_ENV") == "development", port=5000)
