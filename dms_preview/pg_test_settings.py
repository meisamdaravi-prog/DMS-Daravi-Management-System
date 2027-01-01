"""PostgreSQL test settings with explicit destructive-test opt-in."""
import os
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from .test import *

raw_url = os.environ.get("DMS_TEST_DATABASE_URL", "").strip()
if not raw_url:
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL is required for PostgreSQL tests.")

try:
    uri = urlparse(raw_url)
    database_name = unquote(uri.path.lstrip("/"))
    database_port = uri.port or 5432
except ValueError as exc:
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL contains an invalid port or URL.") from exc

if uri.scheme not in {"postgres", "postgresql"} or not uri.hostname or not database_name:
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL must be a valid PostgreSQL URL.")

if not (database_name.lower().startswith("test_") or database_name.lower().endswith("_test")):
    raise ImproperlyConfigured(
        "Refusing PostgreSQL test database name. It must start with 'test_' or end with '_test'."
    )

# Django may drop/recreate TEST.NAME. Require a second, deliberate opt-in.
if os.environ.get("DMS_TEST_DB_ALLOW_CREATE", "").strip() != "1":
    raise ImproperlyConfigured(
        "PostgreSQL tests can create/drop their test database. Set DMS_TEST_DB_ALLOW_CREATE=1 "
        "only after verifying this is a disposable test database."
    )

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database_name,
        "USER": unquote(uri.username or ""),
        "PASSWORD": unquote(uri.password or ""),
        "HOST": uri.hostname,
        "PORT": database_port,
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"sslmode": os.environ.get("DMS_TEST_DB_SSLMODE", "prefer")},
        "TEST": {"NAME": os.environ.get("DMS_TEST_DATABASE_NAME", "test_dms_ci")},
    }
}
