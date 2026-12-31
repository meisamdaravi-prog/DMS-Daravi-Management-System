# DMS Phase 1 — Environment configuration proposal

## Environment separation

| Purpose | Django settings module | Database |
|---|---|---|
| Local development | `dms_preview.development` | Local SQLite |
| Automated tests | `dms_preview.test` | In-memory SQLite |
| PostgreSQL tests | `dms_preview.pg_test_settings` | Explicit dedicated test DB only |
| Production | `dms_preview.production` | PostgreSQL only |

The legacy `dms_preview.settings` import remains as an alias for development. New deployment configuration must select `dms_preview.production` explicitly.

## Install and run locally

```bash
python -m pip install -r requirements.txt
export DJANGO_SETTINGS_MODULE=dms_preview.development
python manage.py check
python manage.py migrate
python manage.py runserver 127.0.0.1:8000
```

Use `python manage.py test` with `dms_preview.test` for the isolated default test database. The current repository's demo seed command is not automatically invoked.

## PostgreSQL test run

Create a dedicated disposable PostgreSQL database whose name starts with `test_` or ends with `_test`. Set `DMS_TEST_DATABASE_URL`, then run:

```bash
export DJANGO_SETTINGS_MODULE=dms_preview.pg_test_settings
python manage.py test
```

The settings module rejects a database name that does not follow the test-name guard. Do not point this URL at production or any database containing user data.

## Production requirements

Set `DJANGO_SETTINGS_MODULE=dms_preview.production` and provide, through the deployment secret manager or service environment:

- `DMS_SECRET_KEY` (at least 50 characters, unique and secret)
- `DMS_ALLOWED_HOSTS` (comma-separated hostnames, no URL scheme)
- `DMS_CSRF_TRUSTED_ORIGINS` (comma-separated full HTTPS origins)
- `DMS_DATABASE_URL` (PostgreSQL URL)
- `DMS_DB_SSLMODE` (defaults to `require`)

Production settings fail closed if the secret, hosts, CSRF origins, or PostgreSQL URL are absent. They do not fall back to SQLite. Secure cookies and HTTPS redirect are enabled.

If running behind a reverse proxy, set `DMS_TRUST_X_FORWARDED_PROTO=1` only when that proxy overwrites `X-Forwarded-Proto` and is trusted. Configure TLS termination and static/media serving at the web server. Do not enable HSTS until HTTPS and all relevant subdomains have been verified; then set `DMS_HSTS_SECONDS` deliberately.

## Static and media files

Run `python manage.py collectstatic --noinput` in the deployment build/release process. Configure the web server to serve `STATIC_ROOT` at `/static/`. Media uploads require a separately secured persistent location and backup policy; do not expose private uploads as public files without an access-control design.

## Important safety notes

- `.env` is local-only and ignored by Git. `.env.example` contains placeholders only.
- Never commit database files, production dumps, secrets, or user-uploaded media.
- Do not run migrations against production as part of this settings change.
- This proposal does not configure a production web server, systemd service, backup automation, or CI/CD.
- `wsgi.py` and `asgi.py` default to production settings; set `DJANGO_SETTINGS_MODULE` explicitly for local commands and tests.
