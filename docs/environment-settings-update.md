# DMS Phase 1 — Environment settings update

This package is an overlay for the repository root. Copy each path into the
same path in the project; do not keep the files under a nested
`DMS-environment-settings/` directory.

## Settings modules

| Purpose | Module | Database |
|---|---|---|
| Local development | `dms_preview.development` | Local SQLite |
| Default automated tests | `dms_preview.test` | In-memory SQLite |
| PostgreSQL tests | `dms_preview.pg_test_settings` | Explicit disposable PostgreSQL test DB |
| Production | `dms_preview.production` | PostgreSQL only |

`manage.py` defaults to development. `dms_preview.settings` remains a
backward-compatible alias for development. WSGI and ASGI entry points default
to production; set `DJANGO_SETTINGS_MODULE` explicitly for any non-production
server process.

## Commands

Development:
```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Default isolated tests:
```bash
DJANGO_SETTINGS_MODULE=dms_preview.test python manage.py test
```

PostgreSQL tests are potentially destructive: Django may drop and recreate the
database configured as `TEST.NAME`. The database name must begin with `test_`
or end with `_test`, and a second explicit opt-in is required:
```bash
export DJANGO_SETTINGS_MODULE=dms_preview.pg_test_settings
export DMS_TEST_DATABASE_URL='postgresql://TEST_USER:TEST_PASSWORD@127.0.0.1:5432/test_dms'
export DMS_TEST_DB_ALLOW_CREATE=1
python manage.py test
```
Only use a disposable test database after independently verifying its host,
name, and contents. Never use a production or user-data database.

## Production environment

Set `DJANGO_SETTINGS_MODULE=dms_preview.production` and configure
`DMS_SECRET_KEY` (50+ characters), `DMS_ALLOWED_HOSTS`, HTTPS
`DMS_CSRF_TRUSTED_ORIGINS`, and a PostgreSQL `DMS_DATABASE_URL` through the
deployment secret manager. Production fails closed if required values are
missing; it does not fall back to SQLite. Secure cookies and HTTPS redirect
are enabled. Enable proxy-header trust only behind a proxy that overwrites
`X-Forwarded-Proto`.

Run `python manage.py collectstatic --noinput` during a controlled release.
Configure the web server to serve `STATIC_ROOT`. Media requires a persistent,
secured storage and backup policy.

## Git and database safety

The root `.gitignore` file in this package is an additive snippet, not a full
replacement. Append these rules to the existing root `.gitignore`; preserve
all existing project-specific exclusions. `.env.example` contains placeholders
only. Never commit `.env`, credentials, database dumps, or user media.

Ignoring `preview.sqlite3` does not untrack a file already committed. If the
zero-byte `preview.sqlite3` is still tracked, remove it from Git tracking in a
separate reviewed commit with `git rm --cached preview.sqlite3`. Do not delete
any local database file as part of this settings change.

## Scope and validation

No dependency changes are proposed. The repository currently documents Python
3.12 and Django 5.2; validate using the project's supported Python version
before considering newer runtimes. This package has passed source-level
syntax compilation only; it has not yet passed the project's Django test suite
or a live PostgreSQL test. Do not deploy or run production migrations based
solely on this settings change.
