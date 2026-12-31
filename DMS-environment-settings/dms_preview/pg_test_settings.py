"""Explicit PostgreSQL test settings. Requires a dedicated test database URL."""
import os
import re
from urllib.parse import unquote, urlparse

from django.core.exceptions import ImproperlyConfigured
from .test import *

raw_url = os.environ.get("DMS_TEST_DATABASE_URL", "").strip()
if not raw_url:
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL is required for PostgreSQL tests.")

uri = urlparse(raw_url)
if uri.scheme not in {"postgres", "postgresql"} or not uri.hostname or not uri.path.strip("/"):
    raise ImproperlyConfigured("DMS_TEST_DATABASE_URL must be a valid PostgreSQL URL.")

database_name = unquote(uri.path.lstrip("/"))
if not (database_name.lower().startswith("test_") or database_name.lower().endswith("_test")):
    raise ImproperlyConfigured(
        "Refusing PostgreSQL test database name. It must start with 'test_' or end with '_test'."
    )

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": database_name,
        "USER": unquote(uri.username or ""),
        "PASSWORD": unquote(uri.password or ""),
        "HOST": uri.hostname,
        "PORT": uri.port or 5432,
        "CONN_MAX_AGE": 0,
        "OPTIONS": {"sslmode": os.environ.get("DMS_TEST_DB_SSLMODE", "prefer")},
        "TEST": {"NAME": database_name},
    }
}
