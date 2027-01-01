"""Database-backed MFA throttling keyed by a one-way IP fingerprint."""
import hashlib
import hmac
from datetime import datetime, timezone as datetime_timezone

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from .models import MFAIPThrottle

WINDOW_SECONDS = 15 * 60


def request_client_ip(request):
    # REMOTE_ADDR is used intentionally. Never trust X-Forwarded-For unless a
    # trusted proxy is explicitly configured to overwrite and sanitize it.
    return (request.META.get("REMOTE_ADDR") or "").strip()[:64]


def enforce_ip_limit(*, client_ip, action, limit):
    if not client_ip:
        raise PermissionDenied("درخواست از مبدأ قابل‌اعتبارسنجی پذیرفته نشد.")
    now = timezone.now()
    window_number = int(now.timestamp()) // WINDOW_SECONDS
    window_start = datetime.fromtimestamp(
        window_number * WINDOW_SECONDS, tz=datetime_timezone.utc
    )
    material = f"{action}:{client_ip}:{window_number}".encode("utf-8")
    secret = str(settings.SECRET_KEY).encode("utf-8")
    bucket_key = hmac.new(secret, material, hashlib.sha256).hexdigest()

    with transaction.atomic():
        MFAIPThrottle.objects.get_or_create(
            bucket_key=bucket_key,
            defaults={
                "action": action,
                "window_started_at": window_start,
                "request_count": 0,
            },
        )
        bucket = MFAIPThrottle.objects.select_for_update().get(bucket_key=bucket_key)
        if bucket.request_count >= limit:
            raise PermissionDenied("تعداد درخواست‌ها از این مبدأ بیش از حد مجاز است.")
        bucket.request_count += 1
        bucket.save(update_fields=("request_count", "updated_at"))
