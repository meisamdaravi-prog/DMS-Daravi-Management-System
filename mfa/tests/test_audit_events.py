from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from identity.access_models import AuditEvent
from mfa.models import MFAChannelConfiguration, UserDeliveryAddress, UserMFASettings


class MFAUserAuditTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="mfa-audit-user", password="StrongPassword123!"
        )
        self.client.force_login(self.user)

    def test_bale_link_request_is_audited_without_recording_raw_token(self):
        MFAChannelConfiguration.objects.update_or_create(
            channel="bale",
            defaults={
                "is_enabled": True, "bot_username": "dms_test_bot",
                "encrypted_bot_token": b"encrypted-test-token",
            },
        )
        response = self.client.post(
            reverse("mfa:start_bale_link"),
            {"current_password": "StrongPassword123!"},
        )
        self.assertRedirects(response, reverse("mfa:security_settings"))
        link_url = self.client.session["mfa_bale_link_url"]
        raw_token = link_url.split("start=", 1)[1]
        event = AuditEvent.objects.get(action="mfa.destination.bale.link_requested")
        self.assertEqual(event.actor, self.user)
        self.assertEqual(event.target_type, "mfa_bale_link_request")
        self.assertNotIn(raw_token, str(event.after))
        self.assertEqual(event.after["channel"], "bale")

    def test_user_mfa_preference_change_is_audited_with_before_and_after(self):
        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="mfa-audit@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )
        response = self.client.post(
            reverse("mfa:update_user_mfa"),
            {
                "current_password": "StrongPassword123!",
                "enabled": "on",
                "preferred_channel": "email",
            },
        )
        self.assertRedirects(response, reverse("mfa:security_settings"))
        settings = UserMFASettings.objects.get(user=self.user)
        self.assertTrue(settings.is_enabled)
        event = AuditEvent.objects.get(action="mfa.user_settings.updated")
        self.assertEqual(event.before["is_enabled"], False)
        self.assertEqual(event.after["is_enabled"], True)
        self.assertEqual(event.after["preferred_channel"], "email")

    def test_user_mfa_setting_rolls_back_when_audit_write_fails(self):
        from unittest.mock import patch

        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="rollback@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )
        with patch.object(AuditEvent.objects, "create", side_effect=RuntimeError("audit unavailable")):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse("mfa:update_user_mfa"),
                    {
                        "current_password": "StrongPassword123!",
                        "enabled": "on",
                        "preferred_channel": "email",
                    },
                )
        self.assertFalse(UserMFASettings.objects.filter(user=self.user, is_enabled=True).exists())

    def test_bale_link_request_rolls_back_when_audit_write_fails(self):
        from unittest.mock import patch

        MFAChannelConfiguration.objects.update_or_create(
            channel="bale",
            defaults={
                "is_enabled": True, "bot_username": "dms_test_bot",
                "encrypted_bot_token": b"encrypted-test-token",
            },
        )
        with patch.object(AuditEvent.objects, "create", side_effect=RuntimeError("audit unavailable")):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse("mfa:start_bale_link"),
                    {"current_password": "StrongPassword123!"},
                )
        from mfa.models import BaleLinkRequest
        self.assertFalse(BaleLinkRequest.objects.filter(user=self.user).exists())
