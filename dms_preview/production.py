"""Production settings. Fail closed when required configuration is absent."""
import os
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from .base import *

DEBUG = False

required = ("DMS_SECRET_KEY", "DMS_ALLOWED_HOSTS", "DMS_CSRF_TRUSTED_ORIGINS", "DMS_DATABASE_URL")
missing = [name for name in required if not os.environ.get(name, "").strip()]
if missing:
    raise ImproperlyConfigured("Missing required production settings: " + ", ".join(missing))

SECRET_KEY = os.environ["DMS_SECRET_KEY"].strip()
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("DMS_SECRET_KEY must contain at least 50 characters.")

ALLOWED_HOSTS = env_list("DMS_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("DMS_CSRF_TRUSTED_ORIGINS")
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured("DMS_ALLOWED_HOSTS must contain explicit hostnames; wildcard is not allowed.")
if not CSRF_TRUSTED_ORIGINS or any(not origin.startswith("https://") for origin in CSRF_TRUSTED_ORIGINS):
    raise ImproperlyConfigured("DMS_CSRF_TRUSTED_ORIGINS must contain explicit HTTPS origins.")

database_url = os.environ["DMS_DATABASE_URL"].strip()
try:
    uri = urlparse(database_url)
    database_name = unquote(uri.path.lstrip("/"))
    database_port = uri.port or 5432
except ValueError as exc:
    raise ImproperlyConfigured("DMS_DATABASE_URL contains an invalid port or URL.") from exc

if uri.scheme not in {"postgres", "postgresql"} or not uri.hostname or not database_name:
    raise ImproperlyConfigured("DMS_DATABASE_URL must be a valid PostgreSQL URL.")

try:
    conn_max_age = int(os.environ.get("DMS_DB_CONN_MAX_AGE", "60"))
except ValueError as exc:
    raise ImproperlyConfigured("DMS_DB_CONN_MAX_AGE must be an integer.") from exc
if conn_max_age < 0:
    raise ImproperlyConfigured("DMS_DB_CONN_MAX_AGE cannot be negative.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database_name,
        "USER": unquote(uri.username or ""),
        "PASSWORD": unquote(uri.password or ""),
        "HOST": uri.hostname,
        "PORT": database_port,
        "CONN_MAX_AGE": conn_max_age,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": os.environ.get("DMS_DB_SSLMODE", "require")},
    }
}

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = int(os.environ.get("DMS_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DMS_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DMS_HSTS_PRELOAD", False)
