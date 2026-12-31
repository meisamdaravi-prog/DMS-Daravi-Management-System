"""Production settings. Fail closed when required deployment configuration is absent."""
import os
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from .base import *

DEBUG = False

required = ("DMS_SECRET_KEY", "DMS_ALLOWED_HOSTS", "DMS_CSRF_TRUSTED_ORIGINS")
missing = [name for name in required if not os.environ.get(name, "").strip()]
if missing:
    raise ImproperlyConfigured("Missing required production settings: " + ", ".join(missing))

if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("DMS_SECRET_KEY must contain at least 50 characters.")

ALLOWED_HOSTS = env_list("DMS_ALLOWED_HOSTS")
CSRF_TRUSTED_ORIGINS = env_list("DMS_CSRF_TRUSTED_ORIGINS")
if not ALLOWED_HOSTS or not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured("Production hosts and CSRF trusted origins cannot be empty.")

database_url = os.environ.get("DMS_DATABASE_URL", "").strip()
if not database_url:
    raise ImproperlyConfigured("DMS_DATABASE_URL is required in production.")

uri = urlparse(database_url)
if uri.scheme not in {"postgres", "postgresql"} or not uri.hostname or not uri.path.strip("/"):
    raise ImproperlyConfigured("DMS_DATABASE_URL must be a valid PostgreSQL URL.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": unquote(uri.path.lstrip("/")),
        "USER": unquote(uri.username or ""),
        "PASSWORD": unquote(uri.password or ""),
        "HOST": uri.hostname,
        "PORT": uri.port or 5432,
        "CONN_MAX_AGE": int(os.environ.get("DMS_DB_CONN_MAX_AGE", "60")),
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": os.environ.get("DMS_DB_SSLMODE", "require")},
    }
}

# Production must be served over HTTPS behind a correctly configured TLS endpoint.
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = int(os.environ.get("DMS_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DMS_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DMS_HSTS_PRELOAD", False)
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

# Set DMS_TRUST_X_FORWARDED_PROTO=1 only when the app is behind a trusted proxy
# that overwrites (rather than forwards client-supplied) X-Forwarded-Proto.
if env_bool("DMS_TRUST_X_FORWARDED_PROTO", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
