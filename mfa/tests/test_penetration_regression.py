"""Adversarial regression tests for the MFA login boundary.

These tests exercise session tampering and account-state changes at the HTTP
boundary. They intentionally do not test or add OTP issuance throttling.
"""
import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from mfa.models import MFAChannelConfiguration, UserDeliveryAddress, UserMFASettings


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DMS_EMAIL_FROM="otp@daravi.ir",
)
class MFALoginPenetrationRegressionTests(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "DMS_OTP_PEPPER": "test-only-otp-pepper-value-with-32-plus-characters",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.user = get_user_model().objects.create_user(
            username="mfa-penetration-user",
            email="mfa-penetration@example.com",
            password="StrongPassword123!",
        )
        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user,
            channel="email",
            address="mfa-penetration@example.com",
            is_active=True,
            is_verified=True,
            verified_at=timezone.now(),
        )
        UserMFASettings.objects.create(
            user=self.user, is_enabled=True, preferred_channel="email"
        )
        self.client = Client()

    def _begin_password_stage(self):
        response = self.client.post("/identity/login/", {
            "username": "mfa-penetration-user",
            "password": "StrongPassword123!",
            "next": "",
        })
        self.assertRedirects(
            response, "/mfa/login/challenge/", fetch_redirect_response=False
        )
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertEqual(len(mail.outbox), 1)
        return next(
            part for part in mail.outbox[0].body.split()
            if part.isdigit() and len(part) == 6
        )

    def test_challenge_cannot_be_reassigned_to_another_session_user(self):
        code = self._begin_password_stage()
        other = get_user_model().objects.create_user(
            username="mfa-attacker-target", password="OtherStrongPassword123!"
        )
        session = self.client.session
        session["mfa_pending_user_id"] = other.pk
        session.save()

        response = self.client.post("/mfa/login/challenge/", {"code": code})

        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_challenge_is_rejected_after_session_key_rotation(self):
        code = self._begin_password_stage()
        session = self.client.session
        session.cycle_key()
        session.save()

        response = self.client.post("/mfa/login/challenge/", {"code": code})

        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_deactivated_account_cannot_finish_pending_mfa_login(self):
        code = self._begin_password_stage()
        self.user.is_active = False
        self.user.save(update_fields=("is_active",))

        response = self.client.post("/mfa/login/challenge/", {"code": code})

        self.assertRedirects(
            response, "/identity/login/", fetch_redirect_response=False
        )
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertNotIn("mfa_pending_user_id", self.client.session)
