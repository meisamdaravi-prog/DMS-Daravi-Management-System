from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.test import SimpleTestCase

from mfa.crypto import decrypt_secret, encrypt_secret, otp_digest


class MFACryptoTests(SimpleTestCase):
    def test_bot_secret_is_encrypted_and_round_trips(self):
        with patch.dict(
            "os.environ",
            {"DMS_MFA_ENCRYPTION_SECRET": "test-only-encryption-secret-with-32-plus-characters"},
        ):
            encrypted = encrypt_secret("test-bot-token")
            self.assertNotIn(b"test-bot-token", encrypted)
            self.assertEqual(decrypt_secret(encrypted), "test-bot-token")

    def test_weak_encryption_secret_fails_closed(self):
        with patch.dict("os.environ", {"DMS_MFA_ENCRYPTION_SECRET": "short"}):
            with self.assertRaises(ImproperlyConfigured):
                encrypt_secret("test-bot-token")

    def test_otp_digest_requires_independent_pepper(self):
        with patch.dict("os.environ", {"DMS_OTP_PEPPER": "short"}):
            with self.assertRaises(ImproperlyConfigured):
                otp_digest(1, "login_mfa", "challenge-id", "123456")

    def test_otp_digest_is_bound_to_user_purpose_and_challenge(self):
        with patch.dict(
            "os.environ",
            {"DMS_OTP_PEPPER": "test-only-otp-pepper-value-with-32-plus-characters"},
        ):
            original = otp_digest(1, "login_mfa", "challenge-a", "123456")
            self.assertNotEqual(original, otp_digest(2, "login_mfa", "challenge-a", "123456"))
            self.assertNotEqual(original, otp_digest(1, "verify_destination", "challenge-a", "123456"))
            self.assertNotEqual(original, otp_digest(1, "login_mfa", "challenge-b", "123456"))
