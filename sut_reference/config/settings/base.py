from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "rest_framework",
    "apps.accounts.apps.AccountsConfig",
    "apps.outbox.apps.OutboxConfig",
    "apps.testcontrol.apps.TestControlConfig",
    "apps.projections.apps.ProjectionsConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "primary.sqlite3",
    },
    "cache_db": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "cache.sqlite3",
    },
    "search_db": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "search.sqlite3",
    },
}
DATABASE_ROUTERS = ["config.db_router.ReferenceDatabaseRouter"]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
LOCAL_TEST_MODE = False
SUT_REFERENCE_TEST_TOKEN = ""
SUT_REFERENCE_PORT = "8001"
