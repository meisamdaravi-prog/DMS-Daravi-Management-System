import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import F
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from .crypto import constant_time_digest_match, otp_digest
from .models import MFAChannelConfiguration, MFAIPThrottle, OTPChallenge, UserDeliveryAddress, UserMFASettings
from .ip_throttle import enforce_ip_limit

OTP_TTL_SECONDS = 300
MAX_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 60
MAX_SENDS_PER_15_MINUTES = 3


def _new_code():
    return f"{secrets.randbelow(1_000_000):06d}"


def _binding_digest(binding):
    if not binding:
        return ""
    import hashlib
    return hashlib.sha256(str(binding).encode("utf-8")).hexdigest()


def issue_otp(*, user, channel, purpose, binding=None, client_ip=None):
    if client_ip:
        enforce_ip_limit(client_ip=client_ip, action="otp_send", limit=10)
    if channel not in (UserDeliveryAddress.Channel.EMAIL, UserDeliveryAddress.Channel.BALE):
        raise ValidationError("این روش ارسال در حال حاضر فعال نیست.")
    if not MFAChannelConfiguration.objects.filter(channel=channel, is_enabled=True).exists():
        raise PermissionDenied("این کانال ارسال در حال حاضر فعال نیست.")
    address_query = UserDeliveryAddress.objects.filter(user=user, channel=channel)
    if purpose == "verify_destination":
        address_query = address_query.filter(is_verified=False).order_by("-created_at")
    else:
        address_query = address_query.filter(is_active=True, is_verified=True)
    address = address_query.first()
    if not address:
        raise PermissionDenied("برای این روش، مقصد قابل استفاده‌ای به حساب متصل نیست.")

    now = timezone.now()
    code = _new_code()
    challenge_id = uuid.uuid4()
    challenge = OTPChallenge(
        id=challenge_id, user=user, purpose=purpose, channel=channel,
        destination=address.address,
        code_digest=otp_digest(user.pk, purpose, challenge_id, code),
        expires_at=now + timedelta(seconds=getattr(settings, "DMS_OTP_TTL_SECONDS", OTP_TTL_SECONDS)),
        binding_digest=_binding_digest(binding),
    )
    with transaction.atomic():
        # Serialize issuance per account so concurrent requests cannot bypass throttling.
        user.__class__.objects.select_for_update().get(pk=user.pk)
        recent = OTPChallenge.objects.filter(
            user=user, purpose=purpose, channel=channel,
            created_at__gte=now - timedelta(minutes=15),
        )
        if recent.count() >= MAX_SENDS_PER_15_MINUTES:
            raise PermissionDenied("تعداد درخواست‌های کد بیش از حد مجاز است.")
        if recent.filter(created_at__gte=now - timedelta(seconds=RESEND_COOLDOWN_SECONDS)).exists():
            raise PermissionDenied("برای ارسال مجدد کد کمی صبر کنید.")
        OTPChallenge.objects.filter(
            user=user, purpose=purpose, status=OTPChallenge.Status.PENDING
        ).update(status=OTPChallenge.Status.CANCELLED)
        challenge.save(force_insert=True)

    from .channels.registry import get_channel
    try:
        get_channel(channel).send_otp(destination=address.address, code=code, purpose=purpose)
    except Exception:
        OTPChallenge.objects.filter(pk=challenge.pk, status=OTPChallenge.Status.PENDING).update(
            status=OTPChallenge.Status.CANCELLED
        )
        raise
    return challenge


def verify_otp(*, challenge_id, user, code, purpose, binding=None, client_ip=None):
    if client_ip:
        enforce_ip_limit(client_ip=client_ip, action="otp_verify", limit=30)
    with transaction.atomic():
        challenge = OTPChallenge.objects.select_for_update().filter(
            pk=challenge_id, user=user, purpose=purpose,
        ).first()
        if challenge is None or challenge.status != OTPChallenge.Status.PENDING:
            return False
        now = timezone.now()
        if challenge.expires_at <= now:
            challenge.status = OTPChallenge.Status.EXPIRED
            challenge.save(update_fields=("status",))
            return False
        if challenge.failed_attempts >= getattr(settings, "DMS_OTP_MAX_ATTEMPTS", MAX_ATTEMPTS):
            challenge.status = OTPChallenge.Status.LOCKED
            challenge.save(update_fields=("status",))
            return False
        if challenge.binding_digest != _binding_digest(binding):
            return False
        candidate = otp_digest(user.pk, purpose, challenge.pk, str(code).strip())
        if not constant_time_digest_match(challenge.code_digest, candidate):
            challenge.failed_attempts += 1
            if challenge.failed_attempts >= getattr(settings, "DMS_OTP_MAX_ATTEMPTS", MAX_ATTEMPTS):
                challenge.status = OTPChallenge.Status.LOCKED
            challenge.save(update_fields=("failed_attempts", "status"))
            return False
        if purpose == "verify_destination":
            target = UserDeliveryAddress.objects.select_for_update().filter(
                user=user, channel=challenge.channel, address=challenge.destination, is_verified=False
            ).order_by("-created_at").first()
            if target is None or UserDeliveryAddress.objects.filter(
                channel=challenge.channel, address=challenge.destination,
                is_active=True, is_verified=True,
            ).exclude(user=user).exists():
                return False
            UserDeliveryAddress.objects.filter(
                user=user, channel=challenge.channel, is_active=True
            ).exclude(pk=target.pk).update(is_active=False)
            target.is_active = True
            target.is_verified = True
            target.verified_at = now
            target.save(update_fields=("is_active", "is_verified", "verified_at", "updated_at"))
        challenge.status = OTPChallenge.Status.CONSUMED
        challenge.consumed_at = now
        challenge.save(update_fields=("status", "consumed_at"))
        return True


def all_active_users_have_mfa_destination():
    """Check readiness using the actual preferred channel of MFA-enabled users."""
    User = get_user_model()
    enabled_channels = MFAChannelConfiguration.objects.filter(
        is_enabled=True, channel__in=("email", "bale")
    ).values("channel")
    covered_users = UserDeliveryAddress.objects.filter(
        is_active=True, is_verified=True, channel__in=enabled_channels
    ).values("user_id")
    uncovered_without_preference = User.objects.filter(
        is_active=True
    ).exclude(mfa_settings__is_enabled=True).exclude(pk__in=covered_users).exists()
    uncovered_preferred = UserMFASettings.objects.filter(
        is_enabled=True, user__is_active=True
    ).exclude(
        user__mfa_delivery_addresses__channel=F("preferred_channel"),
        user__mfa_delivery_addresses__is_active=True,
        user__mfa_delivery_addresses__is_verified=True,
        user__mfa_delivery_addresses__channel__in=enabled_channels,
    ).exists()
    return not (uncovered_without_preference or uncovered_preferred)
