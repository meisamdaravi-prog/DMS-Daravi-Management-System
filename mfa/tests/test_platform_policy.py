from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from mfa.models import MFAChannelConfiguration, UserDeliveryAddress, UserMFASettings
from mfa.services import all_active_users_have_mfa_destination


class GlobalMFAReadinessTests(TestCase):
    def setUp(self):
        MFAChannelConfiguration.objects.update_or_create(channel="email", defaults={"is_enabled": True})
        MFAChannelConfiguration.objects.update_or_create(channel="bale", defaults={"is_enabled": True})

    def add_address(self, user, channel):
        return UserDeliveryAddress.objects.create(
            user=user, channel=channel, address=f"{user.username}-{channel}",
            is_active=True, is_verified=True, verified_at=timezone.now(),
        )

    def test_all_users_need_an_available_channel_and_preferred_channel_must_match(self):
        user_without_preference = get_user_model().objects.create_user(
            username="ready-email", password="StrongPassword123!"
        )
        self.add_address(user_without_preference, "email")

        user_with_preference = get_user_model().objects.create_user(
            username="ready-bale", password="StrongPassword123!"
        )
        self.add_address(user_with_preference, "email")
        UserMFASettings.objects.create(
            user=user_with_preference, is_enabled=True, preferred_channel="bale"
        )

        self.assertFalse(all_active_users_have_mfa_destination())

        self.add_address(user_with_preference, "bale")
        self.assertTrue(all_active_users_have_mfa_destination())

    def test_active_user_without_any_verified_destination_blocks_global_policy(self):
        get_user_model().objects.create_user(
            username="uncovered-user", password="StrongPassword123!"
        )
        self.assertFalse(all_active_users_have_mfa_destination())
