import hashlib
import time

from django.core.management.base import BaseCommand, CommandError
from django.db import IntegrityError, transaction
from django.utils import timezone

from mfa.channels.bale import call_bale
from mfa.models import (
    BaleLinkRequest,
    BaleProcessedUpdate,
    BaleUpdateCursor,
    UserDeliveryAddress,
)


class Command(BaseCommand):
    help = "Poll Bale Bot updates and securely link private chats to DMS users."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Fetch one batch and exit.")
        parser.add_argument("--poll-timeout", type=int, default=25)

    def handle(self, *args, **options):
        once = options["once"]
        poll_timeout = max(1, min(options["poll_timeout"], 45))
        while True:
            cursor, _ = BaleUpdateCursor.objects.get_or_create(key="default")
            try:
                updates = call_bale("getUpdates", {
                    "offset": cursor.next_offset,
                    "limit": 100,
                    "timeout": poll_timeout,
                }, timeout=poll_timeout + 10) or []
                for update in updates:
                    self._process_update(update)
                if once:
                    return
            except Exception as exc:
                if once:
                    raise CommandError("Bale polling failed; check channel configuration and connectivity.") from exc
                time.sleep(5)

    def _process_update(self, update):
        if not isinstance(update, dict) or "update_id" not in update:
            return
        update_id = int(update["update_id"])
        with transaction.atomic():
            if BaleProcessedUpdate.objects.filter(update_id=update_id).exists():
                self._advance(update_id)
                return
            message = update.get("message") or {}
            chat = message.get("chat") or {}
            sender = message.get("from") or {}
            text = message.get("text") or ""
            if chat.get("type") == "private" and text.startswith("/start "):
                raw_token = text.split(maxsplit=1)[1].strip()
                if 20 <= len(raw_token) <= 128:
                    digest = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
                    link = BaleLinkRequest.objects.select_for_update().filter(
                        token_digest=digest, consumed_at__isnull=True, expires_at__gt=timezone.now()
                    ).first()
                    chat_id = chat.get("id")
                    sender_id = sender.get("id")
                    if link and chat_id is not None and str(chat_id) == str(sender_id):
                        # A verified active Bale destination cannot be silently reassigned.
                        conflict = UserDeliveryAddress.objects.filter(
                            channel="bale", address=str(chat_id), is_active=True, is_verified=True
                        ).exclude(user=link.user).exists()
                        if not conflict:
                            link.consumed_at = timezone.now()
                            link.save(update_fields=("consumed_at",))
                            UserDeliveryAddress.objects.filter(
                                user=link.user, channel="bale", is_active=True
                            ).update(is_active=False)
                            UserDeliveryAddress.objects.create(
                                user=link.user, channel="bale", address=str(chat_id),
                                is_active=True, is_verified=True, verified_at=timezone.now(),
                            )
                            call_bale("sendMessage", {
                                "chat_id": str(chat_id),
                                "text": "اتصال حساب شما به ربات بله در سامانه جامع مدیریت دراوی با موفقیت انجام شد.",
                            })
            try:
                BaleProcessedUpdate.objects.create(update_id=update_id)
            except IntegrityError:
                pass
            self._advance(update_id)

    def _advance(self, update_id):
        cursor, _ = BaleUpdateCursor.objects.select_for_update().get_or_create(key="default")
        cursor.next_offset = max(cursor.next_offset, update_id + 1)
        cursor.save(update_fields=("next_offset", "updated_at"))
