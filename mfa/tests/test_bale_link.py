import hashlib
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.core.management.base import CommandError
from django.utils import timezone

from mfa.management.commands.poll_bale_updates import Command
from identity.access_models import AuditEvent
from mfa.models import BaleLinkRequest, BaleProcessedUpdate, BaleUpdateCursor, BaleWorkerLease, UserDeliveryAddress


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

    def test_once_mode_releases_lease_after_transient_bale_api_failure(self):
        command = Command()
        with patch(
            "mfa.management.commands.poll_bale_updates.call_bale",
            side_effect=OSError("network unavailable"),
        ):
            with self.assertRaises(CommandError):
                command.handle(once=True, poll_timeout=1)
        lease = BaleWorkerLease.objects.get(pk=1)
        self.assertEqual(lease.owner_token, "")
        self.assertIsNone(lease.lease_expires_at)

    def test_failed_audit_rolls_back_link_and_does_not_acknowledge_update(self):
        user = get_user_model().objects.create_user(
            username="bale-audit-failure", password="SafePassword123!"
        )
        raw_token = "audit-failure-token-with-enough-entropy"
        BaleLinkRequest.objects.create(
            user=user,
            token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        update = {
            "update_id": 303,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543212, "type": "private"},
                "from": {"id": 9876543212},
            },
        }
        with patch.object(AuditEvent.objects, "create", side_effect=RuntimeError("audit unavailable")):
            with self.assertRaises(RuntimeError):
                Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())
        self.assertFalse(BaleProcessedUpdate.objects.filter(update_id=303).exists())
        self.assertFalse(BaleUpdateCursor.objects.filter(key="default").exists())

    def test_chat_sender_mismatch_cannot_link_account(self):
        user = get_user_model().objects.create_user(
            username="bale-sender-mismatch", password="SafePassword123!"
        )
        raw_token = "sender-mismatch-token-with-enough-entropy"
        link = BaleLinkRequest.objects.create(
            user=user, token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        update = {
            "update_id": 404,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543213, "type": "private"},
                "from": {"id": 9876543214, "is_bot": False},
            },
        }
        Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())
        link.refresh_from_db()
        self.assertIsNone(link.consumed_at)

    def test_deactivated_user_cannot_complete_bale_link(self):
        user = get_user_model().objects.create_user(
            username="bale-inactive-user", password="SafePassword123!"
        )
        raw_token = "inactive-user-link-token-with-entropy"
        link = BaleLinkRequest.objects.create(
            user=user, token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        user.is_active = False
        user.save(update_fields=("is_active",))
        update = {
            "update_id": 405,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543215, "type": "private"},
                "from": {"id": 9876543215, "is_bot": False},
            },
        }
        Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())
        link.refresh_from_db()
        self.assertIsNone(link.consumed_at)

    def test_bot_sender_cannot_complete_bale_link(self):
        user = get_user_model().objects.create_user(
            username="bale-bot-sender", password="SafePassword123!"
        )
        raw_token = "bot-sender-link-token-with-enough-entropy"
        link = BaleLinkRequest.objects.create(
            user=user, token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() + timedelta(minutes=5),
        )
        update = {
            "update_id": 406,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543216, "type": "private"},
                "from": {"id": 9876543216, "is_bot": True},
            },
        }
        Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())
        link.refresh_from_db()
        self.assertIsNone(link.consumed_at)

    def test_expired_link_token_cannot_be_used(self):
        user = get_user_model().objects.create_user(
            username="bale-expired-link", password="SafePassword123!"
        )
        raw_token = "expired-link-token-with-enough-entropy"
        link = BaleLinkRequest.objects.create(
            user=user, token_digest=hashlib.sha256(raw_token.encode()).hexdigest(),
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        update = {
            "update_id": 407,
            "message": {
                "text": f"/start {raw_token}",
                "chat": {"id": 9876543217, "type": "private"},
                "from": {"id": 9876543217, "is_bot": False},
            },
        }
        Command()._process_update(update)
        self.assertFalse(UserDeliveryAddress.objects.filter(user=user, channel="bale").exists())
        link.refresh_from_db()
        self.assertIsNone(link.consumed_at)

    def test_expired_owner_cannot_commit_update_after_lease_reacquired(self):
        command = Command()
        self.assertTrue(command._acquire_lease("old-worker"))
        BaleWorkerLease.objects.filter(pk=1).update(
            lease_expires_at=timezone.now() - timedelta(seconds=1)
        )
        self.assertTrue(command._acquire_lease("new-worker"))
        update = {"update_id": 510, "message": {}}
        with self.assertRaises(CommandError):
            command._process_update(update, owner_token="old-worker")
        self.assertFalse(BaleProcessedUpdate.objects.filter(update_id=510).exists())
        self.assertFalse(BaleUpdateCursor.objects.filter(key="default").exists())
        command._release_lease("new-worker")

    def test_active_lease_owner_can_process_and_acknowledge_update(self):
        command = Command()
        self.assertTrue(command._acquire_lease("current-worker"))
        command._process_update(
            {"update_id": 511, "message": {}}, owner_token="current-worker"
        )
        self.assertTrue(BaleProcessedUpdate.objects.filter(update_id=511).exists())
        self.assertEqual(BaleUpdateCursor.objects.get(key="default").next_offset, 512)
        command._release_lease("current-worker")

    def test_malformed_update_is_not_acknowledged(self):
        command = Command()
        with self.assertRaises(CommandError):
            command._process_update({"update_id": "not-an-integer"})
        self.assertFalse(BaleProcessedUpdate.objects.exists())
        self.assertFalse(BaleUpdateCursor.objects.exists())

    def test_update_without_identifier_is_not_acknowledged(self):
        command = Command()
        with self.assertRaises(CommandError):
            command._process_update({"message": {}})
        self.assertFalse(BaleProcessedUpdate.objects.exists())
        self.assertFalse(BaleUpdateCursor.objects.exists())

    def test_invalid_updates_batch_is_rejected_and_lease_released(self):
        command = Command()
        with patch(
            "mfa.management.commands.poll_bale_updates.call_bale",
            return_value={"unexpected": "object"},
        ):
            with self.assertRaises(CommandError):
                command.handle(once=True, poll_timeout=1)
        self.assertFalse(BaleProcessedUpdate.objects.exists())
        self.assertEqual(BaleUpdateCursor.objects.get(key="default").next_offset, 0)
        lease = BaleWorkerLease.objects.get(pk=1)
        self.assertEqual(lease.owner_token, "")
        self.assertIsNone(lease.lease_expires_at)
