"""Environment-driven configuration. No secrets are hardcoded."""
import os

from dotenv import load_dotenv

basedir = os.path.abspath(os.path.dirname(__file__))
load_dotenv(os.path.join(basedir, ".env"))
load_dotenv()  # also load root or ambient .env if present


def _db_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        return "sqlite:///slidemind_dev.sqlite3"
    # Render/Heroku style URLs use the legacy scheme.
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    return url


class Config:
    ENV = os.getenv("FLASK_ENV", os.getenv("ENV", "development")).lower()
    IS_PROD = ENV in ("production", "prod")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me" if not IS_PROD else "")
    if IS_PROD and (not SECRET_KEY or SECRET_KEY == "dev-only-change-me"):
        raise RuntimeError("CRITICAL SECURITY CONFIGURATION: SECRET_KEY environment variable must be set in production.")

    SQLALCHEMY_DATABASE_URI = _db_url()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    _is_sqlite = _db_url().startswith("sqlite")
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        **({"connect_args": {"timeout": 60}} if _is_sqlite else {"pool_recycle": 280})
    }
    FRONTEND_ORIGINS = [
        o.strip() for o in os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,https://slide-mind-ai-delta.vercel.app").split(",") if o.strip()
    ]
    MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "15"))
    MAX_CONTENT_LENGTH = MAX_UPLOAD_MB * 1024 * 1024
    RATELIMIT_DEFAULT = os.getenv("RATELIMIT_DEFAULT", "120 per minute")
    GUEST_RATE_LIMIT = os.getenv("GUEST_RATE_LIMIT", "20 per hour")
    UPLOAD_RATE_LIMIT = os.getenv("UPLOAD_RATE_LIMIT", "15 per minute")
    RATELIMIT_STORAGE_URI = os.getenv("REDIS_URL", os.getenv("RATELIMIT_STORAGE_URI", "memory://"))
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    PLANNER_MODEL = os.getenv("PLANNER_MODEL", "gemini-3.8-flash")  # stronger model for storyline + slide specs
    GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")  # optional free backup for text steps when Gemini is out of quota
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    CHAT_HISTORY_LIMIT = int(os.getenv("CHAT_HISTORY_LIMIT", "20"))
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    BACKEND_URL = os.getenv("BACKEND_URL", os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
    # Fernet key for encrypting Google refresh tokens at rest. REQUIRED in production.
    TOKEN_ENCRYPTION_KEY = os.getenv("TOKEN_ENCRYPTION_KEY", "")
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "")
    DEV_LOGIN_ENABLED = os.getenv("DEV_LOGIN_ENABLED", "false" if IS_PROD else "true").lower() in ("true", "1")
    GUEST_MAX_PRESENTATIONS = int(os.getenv("GUEST_MAX_PRESENTATIONS", "3"))
    # Limits that keep one visitor from using up what everyone shares: the free AI quota, the free database, the free emails
    DAILY_AI_LIMIT = int(os.getenv("DAILY_AI_LIMIT", "200"))              # AI requests per account a day
    GUEST_DAILY_AI_LIMIT = int(os.getenv("GUEST_DAILY_AI_LIMIT", "40"))
    ASSET_QUOTA_MB = int(os.getenv("ASSET_QUOTA_MB", "100"))              # pictures stored per account
    GUEST_ASSET_QUOTA_MB = int(os.getenv("GUEST_ASSET_QUOTA_MB", "20"))
    DATABASE_LIMIT_MB = int(os.getenv("DATABASE_LIMIT_MB", "450"))        # uploads stop here; Neon's free plan holds 512
    GUEST_DAILY_CAP = int(os.getenv("GUEST_DAILY_CAP", "300"))            # new guest sessions a day, whole site
    GUEST_IDLE_DAYS = int(os.getenv("GUEST_IDLE_DAYS", "30"))             # an unused guest session is deleted after this
    EMAIL_DAILY_CAP = int(os.getenv("EMAIL_DAILY_CAP", "250"))            # sign-in emails a day; Brevo's free plan sends 300
    # "Are you human" check (Cloudflare Turnstile) for guest sessions and sign-in emails. Off until both are set.
    TURNSTILE_SITE_KEY = os.getenv("TURNSTILE_SITE_KEY", "").strip()
    TURNSTILE_SECRET_KEY = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
    DAILY_DECK_LIMIT = int(os.getenv("DAILY_DECK_LIMIT", "10"))  # per account, protects the shared free AI quota
    # Sign-in codes by email (Brevo). Without both, email sign-in is hidden.
    BREVO_API_KEY = os.getenv("BREVO_API_KEY", "").strip()
    MAIL_FROM = os.getenv("MAIL_FROM", "").strip()
    # Render puts Cloudflare in front of every service; it writes the visitor's address into this header.
    CLIENT_IP_HEADER = os.getenv("CLIENT_IP_HEADER", "CF-Connecting-IP" if os.getenv("RENDER") else "")

    # Production secure cookie configuration
    SESSION_COOKIE_SECURE = IS_PROD
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "None" if IS_PROD else "Lax"
    # Persistent storage configuration (local filesystem / S3 / GCS)
    STORAGE_PROVIDER = os.getenv("STORAGE_PROVIDER", "local")
    STORAGE_LOCAL_DIR = os.getenv("STORAGE_LOCAL_DIR", os.path.join(basedir, "persistent_storage"))
    S3_BUCKET = os.getenv("S3_BUCKET", "")
    S3_REGION = os.getenv("S3_REGION", "us-east-1")
    S3_ENDPOINT_URL = os.getenv("S3_ENDPOINT_URL", "")
    S3_ACCESS_KEY_ID = os.getenv("S3_ACCESS_KEY_ID", "")
    S3_SECRET_ACCESS_KEY = os.getenv("S3_SECRET_ACCESS_KEY", "")
    GCS_BUCKET = os.getenv("GCS_BUCKET", "")
