import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Windows: let psycopg use libpq.dll from the local PostgreSQL install
# (needed when Windows Application Control blocks psycopg's bundled DLL).
if os.name == "nt" and os.path.isdir(os.environ.get("POSTGRES_BIN", "")):
    os.environ["PATH"] = os.environ["POSTGRES_BIN"] + os.pathsep + os.environ.get("PATH", "")


def env_bool(name, default=False):
    return os.environ.get(name, str(int(default))).lower() in ("1", "true", "yes", "on")


def env_list(name, default=""):
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


TESTING = "test" in sys.argv
IN_DOCKER = os.path.exists("/.dockerenv")

SECRET_KEY = os.environ["SECRET_KEY"]
DEBUG = env_bool("DEBUG", False)
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000").rstrip("/")
# Email links (verify / reset password) open your frontend app, which POSTs uid + token to the API.
FRONTEND_URL = os.environ.get("FRONTEND_URL", "http://localhost:3000").rstrip("/")
FRONTEND_VERIFY_EMAIL_PATH = os.environ.get("FRONTEND_VERIFY_EMAIL_PATH", "/verify-email/{uid}/{token}")
FRONTEND_RESET_PASSWORD_PATH = os.environ.get("FRONTEND_RESET_PASSWORD_PATH", "/reset-password/{uid}/{token}")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third party
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "django_filters",
    "drf_spectacular",
    "corsheaders",
    # our apps (all live in apps/)
    "apps.common",
    "apps.accounts",
    "apps.documents",
    "apps.inbox",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "docorganizer.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],  # no project templates; Django admin brings its own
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

WSGI_APPLICATION = "docorganizer.wsgi.application"

# Inside Docker: host POSTGRES_DOCKER_HOST, port POSTGRES_PORT.
# On your machine (manage.py outside Docker): localhost, port POSTGRES_PORT_HOST (the port Docker publishes).
# Optional: POSTGRES_HOST overrides the host.
DATABASES = {
    "default": {
        "ENGINE": os.environ.get("DB_ENGINE", "django.db.backends.postgresql"),
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST")
        or (os.environ.get("POSTGRES_DOCKER_HOST", "postgres") if IN_DOCKER else "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432")
        if IN_DOCKER
        else os.environ.get("POSTGRES_PORT_HOST", os.environ.get("POSTGRES_PORT", "5432")),
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]
REQUIRE_EMAIL_VERIFICATION = env_bool("REQUIRE_EMAIL_VERIFICATION", True)
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24  # reset + verification links valid 24h
# Google Sign-In: OAuth client ID(s) from Google Cloud Console, comma-separated (web, Android, iOS…)
GOOGLE_CLIENT_IDS = env_list("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# SMTP when EMAIL_HOST_USER is set (e.g. Gmail + App Password), otherwise emails are printed in the terminal.
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST_USER else "django.core.mail.backends.console.EmailBackend",
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 25))
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", False)
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "DocOrganizer <no-reply@docorganizer.local>")

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "Asia/Dhaka")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
        if not DEBUG
        else "django.contrib.staticfiles.storage.StaticFilesStorage"
    },
}
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.environ.get("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

REDIS_URL = os.environ.get("REDIS_URL", "")
DJANGO_CACHE_URL = os.environ.get("DJANGO_CACHE_URL", REDIS_URL)
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": DJANGO_CACHE_URL}
    if DJANGO_CACHE_URL and not TESTING
    else {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
}

REST_FRAMEWORK = {
    # JWT only: send "Authorization: Bearer <access>" on every request
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    # Pagination: ?page=2  ->  {count, next, previous, results}
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": int(os.environ.get("PAGE_SIZE", 20)),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_RATES": {"auth": os.environ.get("AUTH_THROTTLE_RATE", "20/min")},
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(os.environ.get("ACCESS_TOKEN_LIFETIME_MINUTES", 30))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(os.environ.get("REFRESH_TOKEN_LIFETIME_DAYS", 7))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "DocOrganizer API",
    "DESCRIPTION": (
        "AI document automation: auth, documents, sections, email folders.\n\n"
        "**How to authorize:** call `POST /api/v1/auth/login/`, copy `access`, click **Authorize** "
        "and paste it (no `Bearer ` prefix needed)."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",  # endpoints are grouped by the part after this (auth, documents, emails…)
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,  # keep the JWT after a page reload
        "displayRequestDuration": True,
        "filter": True,  # search box for endpoints
        "docExpansion": "none",  # start with groups collapsed
    },
    "ENUM_NAME_OVERRIDES": {
        "CategoryEnum": "apps.documents.models.CATEGORY_CHOICES",
        "DocumentStatusEnum": "apps.documents.models.Document.STATUS_CHOICES",
        "JobStatusEnum": "apps.documents.models.Job.STATUS_CHOICES",
    },
}

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", FRONTEND_URL)  # defaults to your frontend

# No broker set -> tasks run immediately in-process (easy local dev, no Redis needed).
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "")
CELERY_RESULT_BACKEND = os.environ.get("CELERY_RESULT_BACKEND", REDIS_URL or None)
# Tests always run tasks immediately (no Redis needed)
CELERY_TASK_ALWAYS_EAGER = TESTING or env_bool("CELERY_TASK_ALWAYS_EAGER", not CELERY_BROKER_URL)
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_TASK_ACKS_LATE = True
CELERY_WORKER_PREFETCH_MULTIPLIER = 1
CELERY_TASK_TIME_LIMIT = 300
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "sync-all-mailboxes": {
        "task": "apps.inbox.tasks.sync_all_mailboxes",
        "schedule": int(os.environ.get("EMAIL_SYNC_SECONDS", 900)),  # every 15 min
    },
}

ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
AI_MODEL = os.environ.get("AI_MODEL", "claude-sonnet-5-5")

STRIPE_SECRET_KEY = os.environ.get("STRIPE_SECRET_KEY", "")
STRIPE_WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET", "")
STRIPE_CONNECT_CLIENT_ID = os.environ.get("STRIPE_CONNECT_CLIENT_ID", "")
STRIPE_CONNECT_REDIRECT_URI = os.environ.get("STRIPE_CONNECT_REDIRECT_URI", "")
STRIPE_CONNECT_WEBHOOK_SECRET = os.environ.get("STRIPE_CONNECT_WEBHOOK_SECRET", "")
STRIPE_TOKEN_ENCRYPTION_KEY = os.environ.get("STRIPE_TOKEN_ENCRYPTION_KEY", "")
STRIPE_TRIAL_PERIOD = os.environ.get("STRIPE_TRIAL_PERIOD", "")
STRIPE_BILLING_INTERVAL = os.environ.get("STRIPE_BILLING_INTERVAL", "month")
FRONTEND_PAYMENT_SUCCESS_URL = os.environ.get("FRONTEND_PAYMENT_SUCCESS_URL", f"{FRONTEND_URL}/payment/success")
FRONTEND_PAYMENT_CANCEL_URL = os.environ.get("FRONTEND_PAYMENT_CANCEL_URL", f"{FRONTEND_URL}/payment/cancel")

AFFONSO_URL = os.environ.get("AFFONSO_URL", "https://api.affonso.io/v1")
AFFONSO_API_KEY = os.environ.get("AFFONSO_API_KEY", "")

PLANS = {
    "free": {"name": "Free", "price": 0, "monthly_runs": 20},
    "pro": {"name": "Pro", "price": 19, "monthly_runs": 500},
    "business": {"name": "Business", "price": 79, "monthly_runs": 5000},
}

if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get("SECURE_HSTS_SECONDS", 0))
    SECURE_CONTENT_TYPE_NOSNIFF = True

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
