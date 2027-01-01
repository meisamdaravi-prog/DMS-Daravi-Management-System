import base64
import hashlib
import hmac
import os

from cryptography.fernet import Fernet, InvalidToken
from django.core.exceptions import ImproperlyConfigured


def _fernet():
    secret = os.environ.get("DMS_MFA_ENCRYPTION_SECRET", "").strip()
    if len(secret) < 32:
        raise ImproperlyConfigured("DMS_MFA_ENCRYPTION_SECRET must be configured with at least 32 characters.")
    key = base64.urlsafe_b64encode(hashlib.sha256(secret.encode("utf-8")).digest())
    return Fernet(key)


def encrypt_secret(value: str) -> bytes:
    return _fernet().encrypt(value.encode("utf-8"))


def decrypt_secret(value: bytes) -> str:
    try:
        return _fernet().decrypt(bytes(value)).decode("utf-8")
    except (InvalidToken, ValueError, TypeError) as exc:
        raise ImproperlyConfigured("Stored MFA secret cannot be decrypted.") from exc


def otp_digest(user_id, purpose, challenge_id, code):
    pepper = os.environ.get("DMS_OTP_PEPPER", "").strip()
    if len(pepper) < 32:
        raise ImproperlyConfigured("DMS_OTP_PEPPER must be configured with at least 32 characters.")
    message = f"{user_id}:{purpose}:{challenge_id}:{code}".encode("utf-8")
    return hmac.new(pepper.encode("utf-8"), message, hashlib.sha256).hexdigest()


def constant_time_digest_match(expected, actual):
    return hmac.compare_digest(expected, actual)
