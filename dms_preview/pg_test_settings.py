"""PostgreSQL test settings with explicit destructive-test opt-in."""
import os
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

from .test import *


_raw_url = os.environ.get("DMS_TEST_DATABASE_URL", "").strip()
if not _raw_url:
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL is required for PostgreSQL tests.")

try:
    _uri = urlparse(_raw_url)
    _database_name = unquote(_uri.path.lstrip("/"))
    _database_port = _uri.port or 5432
    _query = parse_qs(_uri.query, keep_blank_values=True)
except ValueError as exc:
    raise ImproperlyConfigured(
        "DMS_TEST_DATABASE_URL contains an invalid port or URL."
    ) from exc

if (
    _uri.scheme not in {"postgres", "postgresql"}
    or not _uri.hostname
    or not _database_name
    or "/" in _database_name
    or not _uri.username
    or not _uri.password
    or _uri.fragment
):
    raise ImproperlyConfigured(
        "DMS_TEST_DATABASE_URL must be a PostgreSQL URL with database, username, and password."
    )
if set(_query) - {"sslmode"} or any(len(values) != 1 for values in _query.values()):
    raise ImproperlyConfigured(
        "DMS_TEST_DATABASE_URL supports only one optional sslmode query parameter."
    )

if not (
    _database_name.lower().startswith("test_")
    or _database_name.lower().endswith("_test")
):
    raise ImproperlyConfigured(
        "Refusing PostgreSQL test database name. It must start with 'test_' or end with '_test'."
    )

# Django uses TEST.NAME directly and may DROP/CREATE that database.
# This explicit opt-in is required in addition to the test-name guard.
if os.environ.get("DMS_TEST_DB_ALLOW_CREATE", "").strip() != "1":
    raise ImproperlyConfigured(
        "PostgreSQL tests can DROP/CREATE the database named in DMS_TEST_DATABASE_URL. "
        "Set DMS_TEST_DB_ALLOW_CREATE=1 only for a disposable database after verifying "
        "its name, host, and contents."
    )

_sslmode = os.environ.get(
    "DMS_TEST_DB_SSLMODE", (_query.get("sslmode") or ["prefer"])[0]
).strip().lower()
if _sslmode not in {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}:
    raise ImproperlyConfigured("DMS_TEST_DB_SSLMODE is not a supported PostgreSQL SSL mode.")

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": _database_name,
        "USER": unquote(_uri.username),
        "PASSWORD": unquote(_uri.password),
        "HOST": _uri.hostname,
        "PORT": _database_port,
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"sslmode": _sslmode},
        "TEST": {"NAME": _database_name},
    }
}
