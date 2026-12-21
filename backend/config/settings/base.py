"""Settings shared by every environment. Secrets and hosts come from env variables."""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from celery.schedules import crontab

BASE_DIR = Path(__file__).resolve().parents[2]


def env(name: str, default: str | None = None) -> str | None:
    return os.environ.get(name, default)


def env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "apps.accounts",
    "apps.league",
    "apps.maps",
    "apps.results",
    "apps.ingest",
    "apps.rotations",
    "apps.coach",
    "apps.analytics",
    "apps.protection",
    "apps.predictions",
    "apps.scrims",
    "apps.shop",
    "apps.tournaments",
    "apps.socials",
    "apps.monthly",
    "apps.dc",
    "apps.partners",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": dj_database_url.parse(
        env("DATABASE_URL", "postgres://tdl:tdl@localhost:5432/tdl"), conn_max_age=60
    )
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# English by default; more languages are added to LANGUAGES later.
LANGUAGE_CODE = "en"
LANGUAGES = [("en", "English")]
TIME_ZONE = env("TIME_ZONE", "UTC")
# Observer PCs write local times without a zone; this is the zone they are read in.
LOG_TIME_ZONE = env("LOG_TIME_ZONE", TIME_ZONE)
# Visitor analytics: days and hours are counted in the league's own time.
ANALYTICS_TIME_ZONE = env("ANALYTICS_TIME_ZONE", "Africa/Lagos")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "media/"
MEDIA_ROOT = Path(env("MEDIA_ROOT", str(BASE_DIR / "media")))

# File storage: S3 when USE_S3 is on, the local disk otherwise.
USE_S3 = env_bool("USE_S3", False)
if USE_S3:
    AWS_STORAGE_BUCKET_NAME = env("AWS_STORAGE_BUCKET_NAME")
    AWS_S3_REGION_NAME = env("AWS_S3_REGION_NAME")
    AWS_DEFAULT_ACL = None
    AWS_QUERYSTRING_AUTH = True
    AWS_S3_FILE_OVERWRITE = False
    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
else:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

# Largest single file accepted by the upload API (debugger logs are 50 MB+).
UPLOAD_MAX_FILE_BYTES = int(env("UPLOAD_MAX_FILE_BYTES", str(300 * 1024 * 1024)))
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Open the league pages, replays and rotations to visitors without an account. Staff
# pages, team areas and coach reports still need a sign-in. Set to false to lock it again.
PUBLIC_SITE = env_bool("PUBLIC_SITE", True)
# Anyone can make an account at /auth/signup (otherwise accounts come from staff and invites).
PUBLIC_SIGNUP = env_bool("PUBLIC_SIGNUP", False)
# "Continue with Google": the OAuth client ID from Google Cloud (it is public, not a secret).
# Empty hides the Google button.
GOOGLE_CLIENT_ID = env("GOOGLE_CLIENT_ID", "") or ""

# Connect Instagram / TikTok (monthly tournament reach). Empty = the buttons say "not set up".
INSTAGRAM_APP_ID = env("INSTAGRAM_APP_ID", "") or ""
INSTAGRAM_APP_SECRET = env("INSTAGRAM_APP_SECRET", "") or ""
TIKTOK_CLIENT_KEY = env("TIKTOK_CLIENT_KEY", "") or ""
TIKTOK_CLIENT_SECRET = env("TIKTOK_CLIENT_SECRET", "") or ""
# Virtual-coin predictions: play money only, no buying or cashing out. Off until switched on.
PREDICTIONS_ENABLED = env_bool("PREDICTIONS_ENABLED", False)
PREDICTIONS_INITIAL_COINS = int(env("PREDICTIONS_INITIAL_COINS", "1000"))
PREDICTIONS_MIN_STAKE = int(env("PREDICTIONS_MIN_STAKE", "10"))
# The most one prediction can take. 0 means no limit: people can stake as much DC as they
# have (Habeeb, 2026-11-19).
PREDICTIONS_MAX_STAKE = int(env("PREDICTIONS_MAX_STAKE", "0"))
# DC given on the first wallet visit of each Lagos day (0 turns the bonus off).
PREDICTIONS_DAILY_BONUS = int(env("PREDICTIONS_DAILY_BONUS", "200"))
# Multiples: how many picks, and the most one can pay (coins). 0 means no cap (Habeeb,
# 2026-11-19); a multiple still stops at 1,000,000,000 DC so the number fits the database.
PREDICTIONS_MAX_PICKS = int(env("PREDICTIONS_MAX_PICKS", "8"))
PREDICTIONS_MAX_RETURN = int(env("PREDICTIONS_MAX_RETURN", "0"))
# Suggested odds keep this share back (0.08 = 8%) so coins don't inflate over time.
PREDICTIONS_ODDS_MARGIN = float(env("PREDICTIONS_ODDS_MARGIN", "0.08"))

# AI Coach writer: rewrites report tasks and counter plays in plain English. Every claim
# is checked against our facts; anything that fails (or the writer being off, over its
# limits or down) falls back to the template text. "off" or "gemini".
COACH_WRITER = env("COACH_WRITER", "off")
GEMINI_API_KEY = env("GEMINI_API_KEY", "")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")
# Stay inside the free tier: at most this many requests a day and per minute.
COACH_AI_DAILY_REQUESTS = int(env("COACH_AI_DAILY_REQUESTS", "200"))
COACH_AI_PER_MINUTE = int(env("COACH_AI_PER_MINUTE", "8"))
# Questions one team can ask the coach a day (Ask the coach), AI or not.
COACH_ASK_PER_TEAM_DAILY = int(env("COACH_ASK_PER_TEAM_DAILY", "30"))
# Monthly spending cap in US dollars for paid models; 0 means only free models are used.
COACH_AI_MONTHLY_CAP_USD = float(env("COACH_AI_MONTHLY_CAP_USD", "0"))

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "common.authentication.CookieJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "common.pagination.DefaultPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_THROTTLE_RATES": {
        "login": env("THROTTLE_LOGIN", "10/min"),
        "password_reset": env("THROTTLE_PASSWORD_RESET", "5/hour"),
        "invite_accept": env("THROTTLE_INVITE_ACCEPT", "20/hour"),
        "analytics_hit": env("THROTTLE_ANALYTICS_HIT", "60/min"),
        "analytics_event": env("THROTTLE_ANALYTICS_EVENT", "240/min"),
        "signup": env("THROTTLE_SIGNUP", "5/hour"),
    },
}

# Partner API (apps.partners): calls per key per hour (heavy calls cost more), response cache.
PARTNER_API_CALLS_PER_HOUR = int(env("PARTNER_API_CALLS_PER_HOUR", "1000"))
PARTNER_API_CACHE_SECONDS = int(env("PARTNER_API_CACHE_SECONDS", "60"))

# Sign-in: short-lived access token + rotating refresh token, both in httpOnly cookies.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("JWT_ACCESS_MINUTES", "15"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("JWT_REFRESH_DAYS", "14"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "SIGNING_KEY": env("JWT_SIGNING_KEY") or SECRET_KEY,
}
AUTH_COOKIE_ACCESS = "tdl_access"
AUTH_COOKIE_REFRESH = "tdl_refresh"
AUTH_COOKIE_SECURE = env_bool("AUTH_COOKIE_SECURE", True)
AUTH_COOKIE_SAMESITE = env("AUTH_COOKIE_SAMESITE", "Lax")
AUTH_COOKIE_DOMAIN = env("AUTH_COOKIE_DOMAIN") or None
CSRF_COOKIE_SAMESITE = AUTH_COOKIE_SAMESITE
CSRF_COOKIE_DOMAIN = AUTH_COOKIE_DOMAIN

# Links in emails (invites, password reset) point at the website.
FRONTEND_URL = env("FRONTEND_URL", "http://localhost:3000").rstrip("/")
EMAIL_BACKEND = env("EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", "localhost")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
# Seconds before a stuck mail server gives up (emails are sent during the request).
EMAIL_TIMEOUT = int(env("EMAIL_TIMEOUT", "15"))
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", "The Development League <no-reply@localhost>")

REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", REDIS_URL)
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", False)
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 30 * 60
# Run inside the worker (started with -B). Hours are UTC: 5 is 6 am in Lagos.
# Pay DC for kills, Booyahs, MVP and playing after each upload (rates in Staff > DC settings).
DC_MATCH_REWARDS = env("DC_MATCH_REWARDS", "true").lower() in ("1", "true", "yes")

CELERY_BEAT_SCHEDULE = {
    "coach-weekly-reports": {
        "task": "apps.coach.tasks.weekly_reports_task",
        "schedule": crontab(minute=0, hour=int(env("COACH_REPORT_HOUR", "5")), day_of_week="mon"),
    },
    # Monday 04:45, after the nightly reviews, so trades and time alive are in.
    "player-cards-weekly": {
        "task": "apps.results.tasks.weekly_cards_task",
        # Midnight in Lagos as Friday ends (23:00 UTC Friday): the week that just ended.
        "schedule": crontab(minute=0, hour=23, day_of_week="fri"),
    },
    "partners-purge-old-calls": {
        "task": "apps.partners.tasks.purge_old_calls_task",
        "schedule": crontab(minute=20, hour=3),
    },
    "analytics-purge-old-views": {
        "task": "apps.analytics.tasks.purge_old_views_task",
        "schedule": crontab(minute=10, hour=3),
    },
    "predictions-close-due-markets": {
        "task": "apps.predictions.tasks.close_due_markets_task",
        "schedule": crontab(),  # every minute
    },
    # Every 5 minutes, so markets follow scrim sign-up closing quickly; it acts from 10:00 Lagos
    # time on scrim days and only fills in what's missing.
    # Scrim sign-up closing: drop unconfirmed invites, fill from the waitlist, refund the rest.
    # Tournament registration opening: invite (and freeze) the top teams into the final.
    "tournaments-open": {
        "task": "apps.tournaments.tasks.open_registrations_task",
        "schedule": crontab(minute="*/5"),
    },
    "scrims-wrap": {
        "task": "apps.scrims.tasks.wrap_scrims_task",
        "schedule": crontab(minute="*/5"),
    },
    # Each match's map, drawn as a night's sign-up opens (8pm the day before).
    "scrims-draw-maps": {
        "task": "apps.scrims.tasks.draw_maps_task",
        "schedule": crontab(minute="*/5"),
    },
    "predictions-auto-markets": {
        "task": "apps.predictions.tasks.auto_markets_task",
        "schedule": crontab(minute="*/5"),
    },
    # Link uploaded matches to predictions and settle what they decide (also runs on upload).
    "predictions-auto-settle": {
        "task": "apps.predictions.tasks.auto_settle_task",
        "schedule": crontab(minute="2-59/5"),
    },
    "predictions-check-wallets": {
        "task": "apps.predictions.tasks.check_wallets_task",
        "schedule": crontab(minute=50, hour=3),
    },
    # DC earned by playing: recent matches (MVP can move once ratings are in) + waiting DC.
    "dc-rewards-sweep": {
        "task": "apps.dc.tasks.sweep_task",
        "schedule": crontab(minute="4-59/5"),
    },
    # The 1st (and every day after, if it was missed): last month's DC King.
    "dc-crown-month": {
        "task": "apps.dc.tasks.crown_task",
        "schedule": crontab(minute=20, hour=0),
    },
    # Connected accounts: new TDL posts and every post's numbers, once a day (06:00 Lagos).
    "socials-sync": {
        "task": "apps.socials.tasks.sync_task",
        "schedule": crontab(minute=0, hour=5),
    },
    # Approved TikTok posts that were deleted since stop counting.
    "socials-recheck-tiktok": {
        "task": "apps.socials.tasks.recheck_tiktok_task",
        "schedule": crontab(minute=40, hour=2),
    },
    "coach-catch-up-reviews": {
        "task": "apps.coach.tasks.catch_up_reviews_task",
        "schedule": crontab(minute=30, hour=4),
    },
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": env("LOG_LEVEL", "INFO")},
}
