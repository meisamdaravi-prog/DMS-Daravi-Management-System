"""Safe default test settings: isolated in-memory SQLite."""
from .base import *

DEBUG = False
DMS_TEST_MODE = True
DMS_ENFORCE_ACCESS_CONTROL = False
SECRET_KEY = "dms-test-only-key-not-for-deployment"
ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
        "TEST": {"NAME": ":memory:"},
    }
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
SECURE_SSL_REDIRECT = False
