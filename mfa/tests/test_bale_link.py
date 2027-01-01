import hashlib
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.core.management.base import CommandError
from django.utils import timezone

from mfa.management.commands.poll_bale_updates import Command
from identity.access_models import AuditEvent\nfrom mfa.models import BaleLinkRequest, BaleWorkerLease, UserDeliveryAddress


class BaleLinkWorkerTests(TestCase):
    def test_private_start_deep_link_verifies_chat_and_is_idempotent(self):
        user = get_user_model().objects.create_user(username="bale-link-user", password="SafePassword123!")
        raw_token = "link-token-with-enough-entropy-1234567890"
        link = BaleLinkRequest.objects.create(
            user=user,
            token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        update = {
            "update_id": 101,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543210, "type": "private"},
                "from": {"id": 9876543210},
            },
        }
        with patch("mfa.management.commands.poll_bale_updates.call_bale") as send:
            Command()._process_update(update)
            Command()._process_update(update)
        destination = UserDeliveryAddress.objects.get(user=user, channel="bale", is_active=True)
        self.assertEqual(destination.address, "9876543210")
        self.assertTrue(destination.is_verified)
        link.refresh_from_db()
        self.assertIsNotNone(link.consumed_at)
        self.assertEqual(send.call_count, 1)
        event = AuditEvent.objects.get(action="mfa.destination.bale.linked")
        self.assertEqual(event.target_type, "mfa_delivery_address")
        self.assertEqual(event.target_id, str(destination.pk))

    def test_group_message_cannot_link_chat(self):
        user = get_user_model().objects.create_user(username="bale-group-user", password="SafePassword123!")
        raw_token = "another-link-token-with-enough-entropy"
        BaleLinkRequest.objects.create(
            user=user,
            token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        update = {
            "update_id": 102,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": -100123, "type": "group"},
                "from": {"id": 123},
            },
        }
        with patch("mfa.management.commands.poll_bale_updates.call_bale"):
            Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())


class BaleWorkerLeaseTests(TestCase):
    def test_only_one_worker_can_hold_live_database_lease(self):
        command = Command()
        self.assertTrue(command._acquire_lease("worker-one"))
        self.assertFalse(command._acquire_lease("worker-two"))
        command._renew_lease("worker-one")
        command._release_lease("worker-one")
        self.assertTrue(command._acquire_lease("worker-two"))

    def test_worker_cannot_renew_another_workers_lease(self):
        command = Command()
        self.assertTrue(command._acquire_lease("worker-one"))
        with self.assertRaises(CommandError):
            command._renew_lease("worker-two")

    def test_expired_worker_lease_can_be_recovered_by_new_worker(self):
        command = Command()
        self.assertTrue(command._acquire_lease("worker-one"))
        BaleWorkerLease.objects.filter(pk=1).update(
            lease_expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertTrue(command._acquire_lease("worker-two"))
        with self.assertRaises(CommandError):
            command._renew_lease("worker-one")
        command._release_lease("worker-two")

    def test_expired_owner_cannot_renew_lease_without_reacquiring(self):
        command = Command()
        self.assertTrue(command._acquire_lease("worker-one"))
        BaleWorkerLease.objects.filter(pk=1).update(
            lease_expires_at=timezone.now() - timedelta(seconds=1)
        )
        with self.assertRaises(CommandError):
            command._renew_lease("worker-one")
