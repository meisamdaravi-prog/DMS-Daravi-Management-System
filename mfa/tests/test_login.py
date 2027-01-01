import os
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from mfa.models import MFAChannelConfiguration, UserDeliveryAddress, UserMFASettings


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", DMS_EMAIL_FROM="otp@daravi.ir")
class LoginMFAFlowTests(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "DMS_OTP_PEPPER": "test-only-otp-pepper-value-with-32-plus-characters",
        })
        self.env.start()
        self.addCleanup(self.env.stop)
        self.user = get_user_model().objects.create_user(
            username="mfa-login", email="mfa-login@example.com", password="StrongPassword123!"
        )
        MFAChannelConfiguration.objects.update_or_create(channel="email", defaults={"is_enabled": True})
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="mfa-login@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )
        UserMFASettings.objects.create(user=self.user, is_enabled=True, preferred_channel="email")
        self.client = Client()

    def test_password_success_does_not_authenticate_until_otp_success(self):
        response = self.client.post("/identity/login/", {
            "username": "mfa-login", "password": "StrongPassword123!", "next": "",
        })
        self.assertRedirects(response, "/mfa/login/challenge/", fetch_redirect_response=False)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertEqual(len(mail.outbox), 1)
        code = next(part for part in mail.outbox[0].body.split() if part.isdigit() and len(part) == 6)
        response = self.client.post("/mfa/login/challenge/", {"code": code})
        self.assertRedirects(response, "/identity/branches/", fetch_redirect_response=False)
        self.assertTrue(getattr(self.client, "session")["_auth_user_id"])
