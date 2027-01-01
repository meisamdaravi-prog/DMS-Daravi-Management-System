import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from identity.access_models import AuditEvent
from mfa.models import MFAChannelConfiguration, OTPChallenge, UserDeliveryAddress


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DMS_EMAIL_FROM="otp@daravi.ir",
)
class EmailOTPVerificationTests(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "DMS_OTP_PEPPER": "test-only-otp-pepper-value-with-32-plus-characters",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.user = get_user_model().objects.create_user(
            username="email-otp-audit", email="old@example.com",
            password="StrongPassword123!",
        )
        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        self.client.force_login(self.user)

    def test_invalid_email_is_rejected_before_creating_destination_or_sending(self):
        response = self.client.post(
            reverse("mfa:start_email_verification"),
            {"current_password": "StrongPassword123!", "email": "not-an-email"},
        )
        self.assertRedirects(response, reverse("mfa:security_settings"))
        self.assertFalse(UserDeliveryAddress.objects.filter(user=self.user).exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_email_verification_is_bound_to_session_and_audited(self):
        response = self.client.post(
            reverse("mfa:start_email_verification"),
            {"current_password": "StrongPassword123!", "email": "new@example.com"},
        )
        self.assertRedirects(response, reverse("mfa:security_settings"))
        challenge_id = self.client.session["mfa_email_challenge"]
        challenge = OTPChallenge.objects.get(pk=challenge_id)
        self.assertNotEqual(challenge.binding_digest, "")
        self.assertEqual(challenge.destination, "new@example.com")
        self.assertEqual(len(mail.outbox), 1)
        code = next(
            part for part in mail.outbox[0].body.split()
            if part.isdigit() and len(part) == 6
        )
        response = self.client.post(
            reverse("mfa:confirm_email_verification"), {"code": code}
        )
        self.assertRedirects(response, reverse("mfa:security_settings"))
        destination = UserDeliveryAddress.objects.get(
            user=self.user, channel="email", address="new@example.com"
        )
        self.assertTrue(destination.is_active)
        self.assertTrue(destination.is_verified)
        self.assertEqual(
            AuditEvent.objects.filter(
                action="mfa.destination.email.verified",
                target_id=str(destination.pk),
            ).count(),
            1,
        )
