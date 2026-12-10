SECRET_KEY = "datajourney-tests-only"
DEBUG = False
USE_TZ = True

INSTALLED_APPS = ["django.contrib.contenttypes", "rest_framework"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    },
}
