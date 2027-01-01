from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from identity.access_models import AuditEvent
from mfa.models import MFAChannelConfiguration, MFAPlatformPolicy, UserDeliveryAddress


class MFAPlatformAuditTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="mfa-platform-audit", password="StrongPassword123!"
        )
        self.client.force_login(self.user)
        self.url = reverse("mfa:channel_configuration")

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_email_channel_change_is_audited(self, mocked_permission):
        response = self.client.post(
            self.url, {"action": "save_email", "email_enabled": "on"}
        )
        self.assertRedirects(response, self.url)
        event = AuditEvent.objects.get(action="mfa.channel.email.updated")
        self.assertEqual(event.before, {"is_enabled": False})
        self.assertEqual(event.after, {"is_enabled": True})
        self.assertEqual(event.actor, self.user)

    @patch("mfa.platform_views.has_permission", return_value=True)
    @patch("mfa.platform_views.encrypt_secret", return_value=b"encrypted-test-token")
    def test_bale_token_change_is_audited_without_exposing_token(
        self, mocked_encrypt, mocked_permission
    ):
        raw_token = "12345678901234567890:secret-bot-token"
        response = self.client.post(
            self.url,
            {
                "action": "save_bale",
                "bot_token": raw_token,
                "bot_username": "dms_test_bot",
                "bale_enabled": "on",
            },
        )
        self.assertRedirects(response, self.url)
        event = AuditEvent.objects.get(action="mfa.channel.bale.updated")
        self.assertTrue(event.after["token_configured"])
        self.assertNotIn(raw_token, str(event.before))
        self.assertNotIn(raw_token, str(event.after))
        config = MFAChannelConfiguration.objects.get(channel="bale")
        self.assertNotEqual(config.encrypted_bot_token, raw_token.encode())

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_global_mfa_policy_change_is_audited(self, mocked_permission):
        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="platform-audit@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )
        response = self.client.post(
            self.url, {"action": "save_policy", "require_mfa": "on"}
        )
        self.assertRedirects(response, self.url)
        policy = MFAPlatformPolicy.objects.get(pk=1)
        self.assertTrue(policy.require_mfa)
        event = AuditEvent.objects.get(action="mfa.platform_policy.updated")
        self.assertEqual(event.before, {"require_mfa": False})
        self.assertEqual(event.after, {"require_mfa": True})
        self.assertEqual(event.actor, self.user)

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_invalid_bale_token_is_rejected_without_storage(self, mocked_permission):
        response = self.client.post(
            self.url,
            {
                "action": "save_bale",
                "bot_token": "https://attacker.example/token",
                "bot_username": "dms_test_bot",
                "bale_enabled": "on",
            },
        )
        self.assertRedirects(response, self.url)
        config = MFAChannelConfiguration.objects.get(channel="bale")
        self.assertFalse(config.encrypted_bot_token)
        self.assertFalse(config.is_enabled)
        self.assertFalse(AuditEvent.objects.filter(action="mfa.channel.bale.updated").exists())

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_invalid_bale_username_is_rejected_without_storage(self, mocked_permission):
        response = self.client.post(
            self.url,
            {
                "action": "save_bale",
                "bot_token": "",
                "bot_username": "https://evil.example",
                "bale_enabled": "on",
            },
        )
        self.assertRedirects(response, self.url)
        config = MFAChannelConfiguration.objects.get(channel="bale")
        self.assertFalse(config.is_enabled)
        self.assertFalse(config.bot_username)

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_required_mfa_prevents_disabling_only_channel_covering_active_user(self, mocked_permission):
        from mfa.models import MFAPlatformPolicy

        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        MFAPlatformPolicy.objects.update_or_create(
            pk=1, defaults={"require_mfa": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="only-email@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )

        response = self.client.post(self.url, {"action": "save_email"})
        self.assertRedirects(response, self.url)
        self.assertTrue(MFAChannelConfiguration.objects.get(channel="email").is_enabled)
        self.assertFalse(AuditEvent.objects.filter(action="mfa.channel.email.updated").exists())

    @patch("mfa.platform_views.has_permission", return_value=True)
    def test_required_mfa_allows_disabling_channel_when_every_user_remains_covered(self, mocked_permission):
        from mfa.models import MFAPlatformPolicy

        MFAChannelConfiguration.objects.update_or_create(
            channel="email", defaults={"is_enabled": True}
        )
        MFAChannelConfiguration.objects.update_or_create(
            channel="bale", defaults={"is_enabled": True}
        )
        MFAPlatformPolicy.objects.update_or_create(
            pk=1, defaults={"require_mfa": True}
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="email", address="covered-email@example.com",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )
        UserDeliveryAddress.objects.create(
            user=self.user, channel="bale", address="covered-bale",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )

        response = self.client.post(self.url, {"action": "save_email"})
        self.assertRedirects(response, self.url)
        self.assertFalse(MFAChannelConfiguration.objects.get(channel="email").is_enabled)
        event = AuditEvent.objects.get(action="mfa.channel.email.updated")
        self.assertEqual(event.before, {"is_enabled": True})
        self.assertEqual(event.after, {"is_enabled": False})
