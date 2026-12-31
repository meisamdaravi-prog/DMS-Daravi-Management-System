# DMS Phase 1 — Environment configuration

## Settings modules

| Purpose | Django settings module | Database |
|---|---|---|
| Local development | `dms_preview.development` | Local SQLite |
| Automated tests | `dms_preview.test` | In-memory SQLite |
| PostgreSQL tests | `dms_preview.pg_test_settings` | Explicit disposable PostgreSQL database |
| Production | `dms_preview.production` | PostgreSQL only |

`manage.py` defaults to `dms_preview.development`. The legacy `dms_preview.settings` module remains a compatibility alias for development. Deployment must explicitly select `dms_preview.production`.

The WSGI and ASGI entry points default to production settings. Local commands and tests should select their settings module explicitly when needed.

## Local development

```bash
python -m pip install -r requirements.txt
export DJANGO_SETTINGS_MODULE=dms_preview.development
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

## Automated tests (SQLite)

```bash
export DJANGO_SETTINGS_MODULE=dms_preview.test
python manage.py check
python manage.py test
```

The test settings use an in-memory SQLite database and a test-only secret. The demo seed command is not invoked automatically.

## PostgreSQL tests — destructive operation

The PostgreSQL test runner is allowed to DROP and CREATE the database configured as `TEST.NAME`. The configured test database name is used directly; Django may destroy and recreate that exact database. Therefore:

1. Create a dedicated, disposable PostgreSQL database. Its name must start with `test_` or end with `_test`.
2. Verify the hostname, database name, database contents, and database user's privileges.
3. Never point this setting at Production, Staging, or any database containing data that must be retained.
4. Only then set the explicit opt-in variable.

```bash
export DJANGO_SETTINGS_MODULE=dms_preview.pg_test_settings
export DMS_TEST_DATABASE_URL='postgresql://TEST_USER:TEST_PASSWORD@127.0.0.1:5432/test_dms'
export DMS_TEST_DB_ALLOW_CREATE=1
python manage.py check
python manage.py test
```

Do not set `DMS_TEST_DB_ALLOW_CREATE=1` in a general shell profile, service environment, or production environment. Use it only for the individual disposable-test run. The settings validate the URL scheme, database name, credentials, and optional `sslmode`; the opt-in is a second guard, not a substitute for checking the target database yourself.

## Production configuration

Set `DJANGO_SETTINGS_MODULE=dms_preview.production` and provide these values through the deployment secret manager or service environment:

- `DMS_SECRET_KEY`: unique secret of at least 50 characters.
- `DMS_ALLOWED_HOSTS`: comma-separated hostnames, without URL schemes or paths; wildcard is rejected.
- `DMS_CSRF_TRUSTED_ORIGINS`: comma-separated HTTPS origins, without paths, queries, or fragments.
- `DMS_DATABASE_URL`: PostgreSQL URL with database name, username, and password.

Optional variables:

- `DMS_DB_SSLMODE`: PostgreSQL SSL mode; defaults to `require`.
- `DMS_DB_CONN_MAX_AGE`: non-negative integer; defaults to `60`.
- `DMS_HSTS_SECONDS`: integer from `0` to `63072000`; defaults to `0`.
- `DMS_HSTS_INCLUDE_SUBDOMAINS` and `DMS_HSTS_PRELOAD`: default to false.
- `DMS_TRUST_X_FORWARDED_PROTO=1`: only when a trusted reverse proxy overwrites `X-Forwarded-Proto`.

Production fails closed when required values are missing or malformed. It does not fall back to SQLite. Secure cookies and HTTPS redirect are enabled. Enable HSTS only after HTTPS and all relevant subdomains have been verified.

## Static and media files

Run `python manage.py collectstatic --noinput` during the deployment build/release process. Configure the web server to serve `STATIC_ROOT` at `/static/`. Media uploads need a separately secured persistent location and backup policy; do not expose private uploads without an access-control design.

## Repository and deployment safety

- `.env` is local-only and ignored by Git. `.env.example` contains placeholders only.
- Never commit secrets, database files, production dumps, or user-uploaded media.
- The root `.gitignore` includes local database patterns, but Git does not stop tracking files already committed. The existing tracked `preview.sqlite3` therefore remains tracked until it is deliberately removed in a separate reviewed change.
- Do not run Production migrations as part of this settings change.
- This settings change does not configure a production web server, systemd service, backup automation, or CI/CD.
