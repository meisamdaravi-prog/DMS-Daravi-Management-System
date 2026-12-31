"""Production settings. Fail closed when required configuration is absent."""
import os
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

from .base import *


DEBUG = False

_REQUIRED = (
    "DMS_SECRET_KEY",
    "DMS_ALLOWED_HOSTS",
    "DMS_CSRF_TRUSTED_ORIGINS",
    "DMS_DATABASE_URL",
)
_missing = [name for name in _REQUIRED if not os.environ.get(name, "").strip()]
if _missing:
    raise ImproperlyConfigured(
        "Missing required production settings: " + ", ".join(_missing)
    )

SECRET_KEY = os.environ["DMS_SECRET_KEY"].strip()
if len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("DMS_SECRET_KEY must contain at least 50 characters.")

ALLOWED_HOSTS = env_list("DMS_ALLOWED_HOSTS")
if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "DMS_ALLOWED_HOSTS must contain explicit hostnames; wildcard is not allowed."
    )
if any(
    not host
    or host != host.strip()
    or "://" in host
    or "/" in host
    or any(char.isspace() for char in host)
    for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured(
        "DMS_ALLOWED_HOSTS must contain hostnames only, without schemes or paths."
    )

CSRF_TRUSTED_ORIGINS = env_list("DMS_CSRF_TRUSTED_ORIGINS")
if not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured("DMS_CSRF_TRUSTED_ORIGINS cannot be empty.")
for origin in CSRF_TRUSTED_ORIGINS:
    parsed_origin = urlparse(origin)
    if (
        parsed_origin.scheme != "https"
        or not parsed_origin.netloc
        or parsed_origin.path not in ("", "/")
        or parsed_origin.query
        or parsed_origin.fragment
        or any(char.isspace() for char in origin)
    ):
        raise ImproperlyConfigured(
            "Every DMS_CSRF_TRUSTED_ORIGINS entry must be an HTTPS origin "
            "without a path, query, or fragment."
        )

_database_url = os.environ["DMS_DATABASE_URL"].strip()
try:
    _db_uri = urlparse(_database_url)
    _db_name = unquote(_db_uri.path.lstrip("/"))
    _db_port = _db_uri.port or 5432
    _db_query = parse_qs(_db_uri.query, keep_blank_values=True)
except ValueError as exc:
    raise ImproperlyConfigured(
        "DMS_DATABASE_URL contains an invalid port or URL."
    ) from exc

if (
    _db_uri.scheme not in {"postgres", "postgresql"}
    or not _db_uri.hostname
    or not _db_name
    or "/" in _db_name
    or not _db_uri.username
    or not _db_uri.password
    or _db_uri.fragment
):
    raise ImproperlyConfigured(
        "DMS_DATABASE_URL must be a PostgreSQL URL with database, username, and password."
    )
if set(_db_query) - {"sslmode"} or any(len(values) != 1 for values in _db_query.values()):
    raise ImproperlyConfigured(
        "DMS_DATABASE_URL supports only one optional sslmode query parameter."
    )

try:
    _conn_max_age = int(os.environ.get("DMS_DB_CONN_MAX_AGE", "60"))
    _hsts_seconds = int(os.environ.get("DMS_HSTS_SECONDS", "0"))
except ValueError as exc:
    raise ImproperlyConfigured(
        "DMS_DB_CONN_MAX_AGE and DMS_HSTS_SECONDS must be integers."
    ) from exc
if _conn_max_age < 0:
    raise ImproperlyConfigured("DMS_DB_CONN_MAX_AGE cannot be negative.")
if not 0 <= _hsts_seconds <= 63072000:
    raise ImproperlyConfigured(
        "DMS_HSTS_SECONDS must be between 0 and 63072000."
    )

_sslmode = os.environ.get(
    "DMS_DB_SSLMODE", (_db_query.get("sslmode") or ["require"])[0]
).strip().lower()
if _sslmode not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
    raise ImproperlyConfigured("DMS_DB_SSLMODE is not a supported PostgreSQL SSL mode.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _db_name,
        "USER": unquote(_db_uri.username),
        "PASSWORD": unquote(_db_uri.password),
        "HOST": _db_uri.hostname,
        "PORT": _db_port,
        "CONN_MAX_AGE": _conn_max_age,
        "CONN_HEALTH_CHECKS": True,
        "OPTIONS": {"sslmode": _sslmode},
    }
}

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = _hsts_seconds
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DMS_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DMS_HSTS_PRELOAD", False)
