import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class MFAChannelConfiguration(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        BALE = "bale", "Bale"
        SMS = "sms", "SMS"

    channel = models.CharField(max_length=12, choices=Channel.choices, unique=True)
    is_enabled = models.BooleanField(default=False)
    bot_username = models.CharField(max_length=100, blank=True)
    encrypted_bot_token = models.BinaryField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)

    def __str__(self):
        return f"{self.channel}: {'enabled' if self.is_enabled else 'disabled'}"


class UserDeliveryAddress(models.Model):
    class Channel(models.TextChoices):
        EMAIL = "email", "Email"
        BALE = "bale", "Bale"
        SMS = "sms", "SMS"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mfa_delivery_addresses")
    channel = models.CharField(max_length=12, choices=Channel.choices)
    address = models.CharField(max_length=254)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("user", "channel"), condition=Q(is_active=True), name="mfa_user_active_channel_unique"),
            models.UniqueConstraint(fields=("channel", "address"), condition=Q(is_active=True, is_verified=True), name="mfa_verified_destination_unique"),
        ]
        indexes = [models.Index(fields=("channel", "address", "is_active"), name="mfa_destination_lookup_idx")]

    def __str__(self):
        return f"{self.user_id}:{self.channel}"


class OTPChallenge(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONSUMED = "consumed", "Consumed"
        EXPIRED = "expired", "Expired"
        LOCKED = "locked", "Locked"
        CANCELLED = "cancelled", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="otp_challenges")
    purpose = models.CharField(max_length=40)
    channel = models.CharField(max_length=12, choices=UserDeliveryAddress.Channel.choices)
    destination = models.CharField(max_length=254)
    code_digest = models.CharField(max_length=64)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    failed_attempts = models.PositiveSmallIntegerField(default=0)
    send_count = models.PositiveSmallIntegerField(default=1)
    binding_digest = models.CharField(max_length=64, blank=True)

    class Meta:
        indexes = [models.Index(fields=("user", "purpose", "status", "created_at"), name="mfa_challenge_lookup_idx")]


class BaleLinkRequest(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bale_link_requests")
    token_digest = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        indexes = [models.Index(fields=("user", "expires_at"), name="mfa_bale_link_expiry_idx")]


class BaleUpdateCursor(models.Model):
    key = models.CharField(max_length=30, primary_key=True, default="default", editable=False)
    next_offset = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)


class BaleProcessedUpdate(models.Model):
    update_id = models.BigIntegerField(unique=True)
    processed_at = models.DateTimeField(default=timezone.now, editable=False)


class UserMFASettings(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mfa_settings")
    is_enabled = models.BooleanField(default=False)
    preferred_channel = models.CharField(max_length=12, choices=UserDeliveryAddress.Channel.choices, default=UserDeliveryAddress.Channel.EMAIL)
    updated_at = models.DateTimeField(auto_now=True)


class MFAPlatformPolicy(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    require_mfa = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="mfa_platform_policy_singleton")]


class MFAIPThrottle(models.Model):
    """Fixed-window, database-backed IP throttle; stores no raw IP address."""
    bucket_key = models.CharField(max_length=64, unique=True)
    action = models.CharField(max_length=24)
    window_started_at = models.DateTimeField()
    request_count = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=("action", "window_started_at"), name="mfa_ip_throttle_cleanup_idx")]


class BaleWorkerLease(models.Model):
    """Database lease prevents concurrent polling across hosts."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    owner_token = models.CharField(max_length=64, blank=True)
    lease_expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(id=1), name="mfa_bale_worker_lease_singleton")]
