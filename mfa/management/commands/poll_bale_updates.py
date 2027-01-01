import hashlib
import logging
import time
import uuid
from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from identity.access_models import AuditEvent
from mfa.channels.bale import call_bale
from mfa.models import (
    BaleLinkRequest,
    BaleProcessedUpdate,
    BaleUpdateCursor,
    BaleWorkerLease,
    UserDeliveryAddress,
)

LEASE_SECONDS = 120
MAX_POLL_TIMEOUT = 45
API_TIMEOUT_MARGIN = 10
RETRY_DELAY_SECONDS = 5
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Poll Bale Bot updates and securely link private chats to DMS users."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Fetch one batch and exit.")
        parser.add_argument("--poll-timeout", type=int, default=25)

    def handle(self, *args, **options):
        once = options["once"]
        poll_timeout = max(1, min(options["poll_timeout"], MAX_POLL_TIMEOUT))
        owner_token = uuid.uuid4().hex
        if not self._acquire_lease(owner_token):
            raise CommandError("Another Bale polling worker currently holds the database lease.")
        try:
            while True:
                # A lost lease is fatal: never continue polling after another worker takes ownership.
                self._renew_lease(owner_token)
                cursor, _ = BaleUpdateCursor.objects.get_or_create(key="default")
                try:
                    updates = call_bale(
                        "getUpdates",
                        {"offset": cursor.next_offset, "limit": 100, "timeout": poll_timeout},
                        timeout=poll_timeout + API_TIMEOUT_MARGIN,
                    )
                    if updates is None:
                        updates = []
                    if not isinstance(updates, list):
                        raise CommandError("Bale returned an invalid updates payload.")
                except Exception as exc:
                    logger.warning("Bale polling failed (%s); retrying without advancing cursor.", type(exc).__name__)
                    if once:
                        raise CommandError(
                            "Bale polling failed; check channel configuration and connectivity."
                        ) from exc
                    time.sleep(RETRY_DELAY_SECONDS)
                    continue

                # Refresh the lease after long polling before processing the returned batch.
                self._renew_lease(owner_token)
                for update in updates:
                    self._renew_lease(owner_token)
                    try:
                        self._process_update(update, owner_token=owner_token)
                    except Exception as exc:
                        logger.warning(
                            "Bale update processing failed for update %s (%s); cursor unchanged.",
                            update.get("update_id") if isinstance(update, dict) else "unknown",
                            type(exc).__name__,
                        )
                        if once:
                            raise CommandError(
                                "Bale update processing failed; the update was not acknowledged."
                            ) from exc
                        # Do not advance the cursor: the failed update will be retried.
                        time.sleep(RETRY_DELAY_SECONDS)
                        break
                if once:
                    return
        finally:
            self._release_lease(owner_token)

    def _acquire_lease(self, owner_token):
        now = timezone.now()
        with transaction.atomic():
            BaleWorkerLease.objects.get_or_create(pk=1)
            lease = BaleWorkerLease.objects.select_for_update().get(pk=1)
            if lease.owner_token and lease.lease_expires_at and lease.lease_expires_at > now:
                return False
            lease.owner_token = owner_token
            lease.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
            lease.save(update_fields=("owner_token", "lease_expires_at", "updated_at"))
            return True

    def _renew_lease(self, owner_token):
        now = timezone.now()
        with transaction.atomic():
            lease = BaleWorkerLease.objects.select_for_update().get(pk=1)
            if lease.owner_token != owner_token or not lease.lease_expires_at or lease.lease_expires_at <= now:
                raise CommandError("Bale worker lost its database lease.")
            lease.lease_expires_at = now + timedelta(seconds=LEASE_SECONDS)
            lease.save(update_fields=("lease_expires_at", "updated_at"))

    def _release_lease(self, owner_token):
        with transaction.atomic():
            lease = BaleWorkerLease.objects.select_for_update().filter(
                pk=1, owner_token=owner_token
            ).first()
            if lease:
                lease.owner_token = ""
                lease.lease_expires_at = None
                lease.save(update_fields=("owner_token", "lease_expires_at", "updated_at"))

    def _process_update(self, update, owner_token=None):
        if not isinstance(update, dict) or "update_id" not in update:
            raise CommandError("Bale returned an update without a valid update_id.")
        raw_update_id = update["update_id"]
        if isinstance(raw_update_id, bool) or not str(raw_update_id).isdigit():
            raise CommandError("Bale returned an update with an invalid update_id.")
        update_id = int(raw_update_id)
        if update_id < 0:
            raise CommandError("Bale returned an update with a negative update_id.")

        confirmation_chat_id = None
        with transaction.atomic():
            # Fencing: hold the lease row lock through the update transaction so an
            # expired owner cannot commit after another worker has acquired the lease.
            if owner_token is not None:
                lease = BaleWorkerLease.objects.select_for_update().filter(pk=1).first()
                if (
                    lease is None or lease.owner_token != owner_token
                    or lease.lease_expires_at is None
                    or lease.lease_expires_at <= timezone.now()
                ):
                    raise CommandError("Bale worker lost its database lease before processing.")
            if BaleProcessedUpdate.objects.filter(update_id=update_id).exists():
                self._advance(update_id)
                return

            message = update.get("message") or {}
            if not isinstance(message, dict):
                message = {}
            chat = message.get("chat") or {}
            sender = message.get("from") or {}
            if not isinstance(chat, dict):
                chat = {}
            if not isinstance(sender, dict):
                sender = {}
            text = message.get("text") or ""

            if chat.get("type") == "private" and isinstance(text, str) and text.startswith("/start "):
                raw_token = text.split(maxsplit=1)[1].strip()
                if 20 <= len(raw_token) <= 128:
                    digest = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
                    link = BaleLinkRequest.objects.select_for_update().select_related("user").filter(
                        token_digest=digest, consumed_at__isnull=True,
                        expires_at__gt=timezone.now(), user__is_active=True,
                    ).first()
                    chat_id = chat.get("id")
                    sender_id = sender.get("id")
                    valid_chat_id = (
                        isinstance(chat_id, (int, str)) and not isinstance(chat_id, bool)
                        and str(chat_id).isdigit() and len(str(chat_id)) <= 20
                        and 0 < int(chat_id) < 10**20
                    )
                    valid_sender = (
                        isinstance(sender_id, (int, str)) and not isinstance(sender_id, bool)
                        and str(sender_id).isdigit() and len(str(sender_id)) <= 20
                        and str(chat_id) == str(sender_id)
                        and sender.get("is_bot") is not True
                    )
                    if link and valid_chat_id and valid_sender:
                        conflict = UserDeliveryAddress.objects.filter(
                            channel="bale", address=str(chat_id), is_active=True, is_verified=True
                        ).exclude(user=link.user).exists()
                        if not conflict:
                            previous_link = UserDeliveryAddress.objects.filter(
                                user=link.user, channel="bale", is_active=True, is_verified=True
                            ).exists()
                            link.consumed_at = timezone.now()
                            link.save(update_fields=("consumed_at",))
                            UserDeliveryAddress.objects.filter(
                                user=link.user, channel="bale", is_active=True
                            ).update(is_active=False)
                            destination = UserDeliveryAddress.objects.create(
                                user=link.user, channel="bale", address=str(chat_id),
                                is_active=True, is_verified=True, verified_at=timezone.now(),
                            )
                            confirmation_chat_id = str(chat_id)
                            AuditEvent.objects.create(
                                actor=link.user, action="mfa.destination.bale.linked",
                                target_type="mfa_delivery_address", target_id=str(destination.pk),
                                before={"channel": "bale", "previously_linked": previous_link},
                                after={"channel": "bale", "link_request_id": str(link.pk)},
                            )

            BaleProcessedUpdate.objects.get_or_create(update_id=update_id)
            self._advance(update_id)

        if confirmation_chat_id is not None:
            try:
                call_bale("sendMessage", {
                    "chat_id": confirmation_chat_id,
                    "text": "اتصال حساب شما به ربات بله در سامانه جامع مدیریت دراوی با موفقیت انجام شد.",
                })
            except Exception:
                # The verified link is committed; confirmation delivery is best-effort.
                pass

    def _advance(self, update_id):
        cursor, _ = BaleUpdateCursor.objects.select_for_update().get_or_create(key="default")
        cursor.next_offset = max(cursor.next_offset, update_id + 1)
        cursor.save(update_fields=("next_offset", "updated_at"))
