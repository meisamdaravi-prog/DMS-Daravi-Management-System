"""Local development settings; never use this module in production."""
import os
from .base import *

DEBUG = True
SECRET_KEY = os.environ.get(
    "DMS_SECRET_KEY",
    "dms-development-only-insecure-key-do-not-use-in-production",
).strip()
ALLOWED_HOSTS = env_list("DMS_ALLOWED_HOSTS", "127.0.0.1,localhost,testserver")

# SQLite is deliberately local-only. Set DMS_DEV_DATABASE_URL only if a local
# PostgreSQL development database is intentionally required (not configured here).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("DMS_DEV_SQLITE_PATH", str(BASE_DIR / "development.sqlite3")),
    }
}

SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
