"""Shared Django settings for DMS Phase 1."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


SECRET_KEY = ""
DEBUG = False
ALLOWED_HOSTS = []

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "identity.apps.IdentityConfig",
    "mfa.apps.MFAConfig",
    "accounting",
]

ROOT_URLCONF = "dms_preview.urls"
WSGI_APPLICATION = "dms_preview.wsgi.application"
ASGI_APPLICATION = "dms_preview.asgi.application"

TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.debug",
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "identity.User"
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LOGIN_URL = "/identity/login/"
LOGIN_REDIRECT_URL = "/identity/branches/"
LOGOUT_REDIRECT_URL = "/identity/login/"
DMS_ENFORCE_ACCESS_CONTROL = env_bool("DMS_ENFORCE_ACCESS_CONTROL", True)
PASSWORD_RESET_TIMEOUT = 60 * 60

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "identity.middleware.IdentityAccessMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

LANGUAGE_CODE = "fa"
LANGUAGES = [( "fa", "فارسی"), ("en", "English")]
USE_I18N = True
TIME_ZONE = "Asia/Tehran"
USE_TZ = True

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
PRIVATE_MEDIA_ROOT = Path(os.environ.get("DMS_PRIVATE_MEDIA_ROOT", BASE_DIR.parent / "private_media"))

SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = False
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_COOKIE_SAMESITE = "Lax"

SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_HOST = os.environ.get("DMS_EMAIL_HOST", "127.0.0.1")
EMAIL_PORT = int(os.environ.get("DMS_EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.environ.get("DMS_EMAIL_USERNAME", "")
EMAIL_HOST_PASSWORD = os.environ.get("DMS_EMAIL_PASSWORD", "")
EMAIL_USE_TLS = env_bool("DMS_EMAIL_USE_TLS", True)
EMAIL_USE_SSL = False
DMS_EMAIL_FROM = os.environ.get("DMS_EMAIL_FROM", "otp@daravi.ir")

# MFA secrets are deliberately external to source control and must be set in production.
DMS_OTP_TTL_SECONDS = int(os.environ.get("DMS_OTP_TTL_SECONDS", "300"))
DMS_OTP_MAX_ATTEMPTS = int(os.environ.get("DMS_OTP_MAX_ATTEMPTS", "5"))
DMS_OTP_PEPPER = os.environ.get("DMS_OTP_PEPPER", "")
DMS_MFA_ENCRYPTION_SECRET = os.environ.get("DMS_MFA_ENCRYPTION_SECRET", "")

# Enable only behind a trusted proxy that overwrites this header.
if env_bool("DMS_TRUST_X_FORWARDED_PROTO", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
