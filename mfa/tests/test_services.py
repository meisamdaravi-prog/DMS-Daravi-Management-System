from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from datetime import timedelta

from mfa.models import MFAChannelConfiguration, OTPChallenge, UserDeliveryAddress
from mfa.services import issue_otp, verify_otp


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DMS_EMAIL_FROM="otp@daravi.ir")
class OTPServiceTests(TestCase):
    def setUp(self):
        self.env = patch.dict("os.environ", {
            "DMS_OTP_PEPPER": "test-only-otp-pepper-value-with-32-plus-characters",
            "DMS_MFA_ENCRYPTION_SECRET": "test-only-encryption-secret-with-32-plus-characters",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.user = get_user_model().objects.create_user(username="otp-user", password="SafePassword123!", email="otp@example.com")
        MFAChannelConfiguration.objects.update_or_create(channel="email", defaults={"is_enabled": True})
        self.address = UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="otp@example.com", is_active=True, is_verified=True,
            verified_at=timezone.now(),
        )

    @patch("mfa.services._new_code", return_value="123456")
    def test_otp_is_hmac_stored_and_consumed_once(self, mocked_code):
        challenge = issue_otp(user=self.user, channel="email", purpose="login_mfa", binding="session-1")
        self.assertNotEqual(challenge.code_digest, "123456")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("123456", mail.outbox[0].body)
        self.assertTrue(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="123456", purpose="login_mfa", binding="session-1"
        ))
        self.assertFalse(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="123456", purpose="login_mfa", binding="session-1"
        ))

    @patch("mfa.services._new_code", return_value="123456")
    def test_wrong_code_increments_attempts(self, mocked_code):
        challenge = issue_otp(user=self.user, channel="email", purpose="login_mfa", binding="session-1")
        self.assertFalse(verify_otp(challenge_id=challenge.pk, user=self.user, code="000000", purpose="login_mfa", binding="session-1"))
        challenge.refresh_from_db()
        self.assertEqual(challenge.failed_attempts, 1)

    @patch("mfa.services._new_code", return_value="123456")
    def test_unverified_email_can_only_receive_destination_verification(self, mocked_code):
        self.address.is_verified = False
        self.address.save(update_fields=("is_verified",))
        challenge = issue_otp(user=self.user, channel="email", purpose="verify_destination", binding="session-1")
        self.assertTrue(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="123456", purpose="verify_destination", binding="session-1"
        ))
        self.address.refresh_from_db()
        self.assertTrue(self.address.is_verified)

    def test_disabled_channel_rejects_issue(self):
        MFAChannelConfiguration.objects.filter(channel="email").update(is_enabled=False)
        with self.assertRaises(PermissionDenied):
            issue_otp(user=self.user, channel="email", purpose="login_mfa", binding="session-1")

    @patch("mfa.services._new_code", return_value="123456")
    def test_expired_challenge_is_rejected(self, mocked_code):
        challenge = issue_otp(user=self.user, channel="email", purpose="login_mfa", binding="session-1")
        OTPChallenge.objects.filter(pk=challenge.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertFalse(verify_otp(challenge_id=challenge.pk, user=self.user, code="123456", purpose="login_mfa", binding="session-1"))
        challenge.refresh_from_db()
        self.assertEqual(challenge.status, OTPChallenge.Status.EXPIRED)

    @patch("mfa.services._new_code", return_value="654321")
    def test_otp_issuance_has_no_ip_or_account_request_throttle(self, mocked_code):
        challenges = [
            issue_otp(user=self.user, channel="email", purpose="login_mfa", binding="session-1")
            for _ in range(5)
        ]
        self.assertEqual(len(mail.outbox), 5)
        self.assertEqual(
            OTPChallenge.objects.filter(
                user=self.user, purpose="login_mfa", status=OTPChallenge.Status.PENDING
            ).count(),
            1,
        )
        self.assertEqual(challenges[-1].status, OTPChallenge.Status.PENDING)
        self.assertTrue(all(challenge.pk for challenge in challenges))

    @patch("mfa.services._new_code", return_value="123456")
    def test_login_challenge_requires_session_binding(self, mocked_code):
        from django.core.exceptions import ValidationError
        with self.assertRaises(ValidationError):
            issue_otp(user=self.user, channel="email", purpose="login_mfa")

    @patch("mfa.services._new_code", return_value="123456")
    def test_wrong_session_cannot_consume_challenge(self, mocked_code):
        challenge = issue_otp(
            user=self.user, channel="email", purpose="login_mfa", binding="session-1"
        )
        self.assertFalse(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="123456",
            purpose="login_mfa", binding="session-2",
        ))
        challenge.refresh_from_db()
        self.assertEqual(challenge.failed_attempts, 0)
        self.assertEqual(challenge.status, OTPChallenge.Status.PENDING)

    @patch("mfa.services._new_code", return_value="123456")
    def test_non_six_digit_code_is_rejected_and_counts_as_attempt(self, mocked_code):
        challenge = issue_otp(
            user=self.user, channel="email", purpose="login_mfa", binding="session-1"
        )
        self.assertFalse(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="12345",
            purpose="login_mfa", binding="session-1",
        ))
        challenge.refresh_from_db()
        self.assertEqual(challenge.failed_attempts, 1)

    @patch("mfa.services._new_code", return_value="123456")
    @patch("mfa.channels.email.send_otp", return_value=0)
    def test_failed_email_delivery_cancels_challenge(self, mocked_send, mocked_code):
        with self.assertRaises(Exception):
            issue_otp(
                user=self.user, channel="email", purpose="login_mfa", binding="session-1"
            )
        challenge = OTPChallenge.objects.latest("created_at")
        self.assertEqual(challenge.status, OTPChallenge.Status.CANCELLED)

    @patch("mfa.services._new_code", return_value="123456")
    def test_five_wrong_attempts_lock_challenge(self, mocked_code):
        challenge = issue_otp(
            user=self.user, channel="email", purpose="login_mfa", binding="session-1"
        )
        for _ in range(5):
            self.assertFalse(verify_otp(
                challenge_id=challenge.pk, user=self.user, code="000000",
                purpose="login_mfa", binding="session-1",
            ))
        challenge.refresh_from_db()
        self.assertEqual(challenge.failed_attempts, 5)
        self.assertEqual(challenge.status, OTPChallenge.Status.LOCKED)
        self.assertFalse(verify_otp(
            challenge_id=challenge.pk, user=self.user, code="123456",
            purpose="login_mfa", binding="session-1",
        ))
