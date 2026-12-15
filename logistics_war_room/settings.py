"""
Django settings for the Logistics War Room project.

A multi-agent procurement and disruption-recovery system with a mandatory
adversarial review gate and an append-only, hash-chained decision log.

The design targets Django 5.2 LTS on Python 3.12, with SQLite for development
and evaluation and PostgreSQL for deployment (every query goes through the ORM,
so switching engines requires no code change).
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-key-change-me-in-production",
)

DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

ALLOWED_HOSTS = [
    h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Project apps (one per area of the system).
    "common",
    "accounts",
    "audit",
    "procurement",
    "scoring",
    "gate",
    "recovery",
    "contracts",
    "delivery",
    "payments",
    "evaluation",
    "agents",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Idle-session enforcement (SRS 4.1, REQ-6).
    "accounts.middleware.IdleTimeoutMiddleware",
]

ROOT_URLCONF = "logistics_war_room.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "common.context_processors.site_context",
            ],
        },
    },
]

WSGI_APPLICATION = "logistics_war_room.wsgi.application"
ASGI_APPLICATION = "logistics_war_room.asgi.application"

# ---------------------------------------------------------------------------
# Database. SQLite for development/evaluation, PostgreSQL for deployment (set
# DATABASE_URL). Every query goes through the ORM, so the swap is a settings
# change, not a code change.
# ---------------------------------------------------------------------------
if os.environ.get("DATABASE_URL"):
    DATABASES = {
        "default": dj_database_url.config(
            conn_max_age=600,
            ssl_require=os.environ.get("DATABASE_SSL", "0") == "1",
        )
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "Africa/Nairobi"  # East Africa Time (UTC+3), per SDS 5.2.
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Custom user model: a role field, not a separate table (SDS 5.1).
AUTH_USER_MODEL = "accounts.User"

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard"
LOGOUT_REDIRECT_URL = "accounts:login"

# ---------------------------------------------------------------------------
# System thresholds (SDS "common settings and thresholds"). Every value has a
# safe default and can be overridden through the environment.
# ---------------------------------------------------------------------------
# Disruption detection (P4): a slip or anchor wait at/above these raises an
# incident. Defaults match the design (24 h ETA slip, 48 h anchor wait).
ETA_SLIP_THRESHOLD_HOURS = float(os.environ.get("ETA_SLIP_THRESHOLD_HOURS", "24"))
ANCHOR_WAIT_THRESHOLD_HOURS = float(os.environ.get("ANCHOR_WAIT_THRESHOLD_HOURS", "48"))

# Alerts (P8): delivery/expiry within this many days triggers a notice.
ALERT_DAYS = int(os.environ.get("ALERT_DAYS", "7"))

# Supplier documents (IN-03): 10 MB cap, allowed types checked by content.
MAX_UPLOAD_SIZE_BYTES = int(os.environ.get("MAX_UPLOAD_SIZE_BYTES", str(10 * 1024 * 1024)))

# Accounts (P1): lockout and idle-timeout.
LOGIN_LOCKOUT_ATTEMPTS = int(os.environ.get("LOGIN_LOCKOUT_ATTEMPTS", "5"))
LOGIN_LOCKOUT_MINUTES = int(os.environ.get("LOGIN_LOCKOUT_MINUTES", "15"))
SESSION_IDLE_MINUTES = int(os.environ.get("SESSION_IDLE_MINUTES", "30"))

# Scoring (P3): benchmark price-flag and the evaluator gap rule.
PRICE_ANOMALY_THRESHOLD = float(os.environ.get("PRICE_ANOMALY_THRESHOLD", "0.20"))
SCORE_GAP_THRESHOLD = float(os.environ.get("SCORE_GAP_THRESHOLD", "20"))

# Model client (common): the language-model endpoint used by the agent layer.
# The key lives in the environment and never in code or the browser (SDS 3.4).
# When no key is set the client runs in a clearly-labelled offline mode so the
# system remains demonstrable end to end without external services.
MODEL_API_KEY = os.environ.get("MODEL_API_KEY", "")
MODEL_BASE_URL = os.environ.get("MODEL_BASE_URL", "https://api.openai.com/v1")
MODEL_NAME = os.environ.get("MODEL_NAME", "gpt-4o-mini")
MODEL_TIMEOUT_SECONDS = float(os.environ.get("MODEL_TIMEOUT_SECONDS", "30"))

# Directories for version-controlled reference data (SDS: "version-controlled
# files", read-only once an evaluation run starts).
REFERENCE_DATA_DIR = BASE_DIR / "data"
TARIFF_FILE = REFERENCE_DATA_DIR / "reference" / "tariff.json"
SCENARIO_DIR = REFERENCE_DATA_DIR / "scenarios"
REFERENCE_PRICE_FILE = REFERENCE_DATA_DIR / "reference" / "reference_prices.json"
CASE_DIR = REFERENCE_DATA_DIR / "cases"
PROMPT_DIR = BASE_DIR / "agents" / "prompts"

# Uploaded files live outside the web root and are served by permission only.
MEDIA_ROOT = BASE_DIR / "media"
MEDIA_URL = "/media/"

# ---------------------------------------------------------------------------
# Background tasks (Celery). Redis is used as the broker and result backend.
# The broker URL falls back to REDIS_URL for convenience.
# ---------------------------------------------------------------------------
CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL", os.environ.get("REDIS_URL", "redis://localhost:6379/0")
)
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", CELERY_BROKER_URL)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TASK_TIME_LIMIT = int(os.environ.get("CELERY_TASK_TIME_LIMIT", "600"))
CELERY_TIMEZONE = TIME_ZONE
