from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from identity.access import has_permission
from identity.access_models import AuditEvent
from .models import BaleLinkRequest, MFAChannelConfiguration, MFAPlatformPolicy, OTPChallenge, UserDeliveryAddress, UserMFASettings
from .services import issue_otp, verify_otp
from .crypto import otp_digest
import hashlib
import re
import secrets
from datetime import timedelta
from django.utils import timezone
from django.conf import settings


@login_required
def security_settings(request):
    addresses = UserDeliveryAddress.objects.filter(user=request.user, is_active=True)
    channels = {item.channel: item for item in MFAChannelConfiguration.objects.all()}
    user_mfa = UserMFASettings.objects.filter(user=request.user).first()
    platform_policy = MFAPlatformPolicy.objects.filter(pk=1).first()
    pending_email_challenge = OTPChallenge.objects.filter(
        pk=request.session.get("mfa_email_challenge"), user=request.user,
        purpose="verify_destination", status=OTPChallenge.Status.PENDING,
    ).first()
    return render(request, "mfa/security_settings.html", {
        "addresses": addresses,
        "user_mfa": user_mfa,
        "platform_requires_mfa": bool(platform_policy and platform_policy.require_mfa),
        "email": (addresses.filter(channel="email").first().address if addresses.filter(channel="email").first() else request.user.email),
        "email_address": addresses.filter(channel="email").first(),
        "pending_email": pending_email_challenge.destination if pending_email_challenge else "",
        "bale_address": addresses.filter(channel="bale").first(),
        "email_enabled": bool(channels.get("email") and channels["email"].is_enabled),
        "bale_enabled": bool(channels.get("bale") and channels["bale"].is_enabled),
        "can_manage_channels": has_permission(request.user, "platform.security_policy.manage"),
    })


@login_required
@require_POST
def start_email_verification(request):
    if not request.user.check_password(request.POST.get("current_password", "")):
        messages.error(request, "گذرواژه فعلی صحیح نیست.")
        return redirect("mfa:security_settings")
    email = (request.POST.get("email") or request.user.email or "").strip().lower()
    try:
        validate_email(email)
    except ValidationError:
        messages.error(request, "آدرس ایمیل معتبر وارد کنید.")
        return redirect("mfa:security_settings")
    claimed = UserDeliveryAddress.objects.filter(
        channel="email", address=email, is_active=True, is_verified=True
    ).exclude(user=request.user).exists()
    if claimed:
        messages.error(request, "این آدرس ایمیل قبلاً به حساب دیگری متصل شده است.")
        return redirect("mfa:security_settings")
    verified = UserDeliveryAddress.objects.filter(
        user=request.user, channel="email", address=email, is_active=True, is_verified=True
    ).exists()
    if verified:
        messages.info(request, "این آدرس ایمیل قبلاً تأیید شده است.")
        return redirect("mfa:security_settings")
    pending = UserDeliveryAddress.objects.filter(
        user=request.user, channel="email", address=email, is_active=False, is_verified=False
    ).first()
    if pending is None:
        active_unverified = UserDeliveryAddress.objects.filter(
            user=request.user, channel="email", address=email, is_active=True, is_verified=False
        ).first()
        if active_unverified is None:
            UserDeliveryAddress.objects.create(
                user=request.user, channel="email", address=email, is_active=False,
                is_verified=False, verified_at=None,
            )
    try:
        challenge = issue_otp(
            user=request.user, channel="email", purpose="verify_destination",
            binding=request.session.session_key,
        )
    except Exception:
        messages.error(request, "ارسال کد تأیید ایمیل انجام نشد؛ تنظیمات سرویس را بررسی کنید.")
        return redirect("mfa:security_settings")
    request.session["mfa_email_challenge"] = str(challenge.pk)
    messages.success(request, "کد تأیید به ایمیل واردشده ارسال شد.")
    return redirect("mfa:security_settings")


@login_required
@require_POST
def confirm_email_verification(request):
    challenge_id = request.session.get("mfa_email_challenge")
    code = request.POST.get("code", "")
    verified = False
    if challenge_id:
        with transaction.atomic():
            verified = verify_otp(
                challenge_id=challenge_id, user=request.user, code=code,
                purpose="verify_destination", binding=request.session.session_key,
            )
            if verified:
                verified_address = UserDeliveryAddress.objects.filter(
                    user=request.user, channel="email", is_active=True, is_verified=True
                ).first()
                AuditEvent.objects.create(
                    actor=request.user, action="mfa.destination.email.verified",
                    target_type="mfa_delivery_address",
                    target_id=str(verified_address.pk) if verified_address else "unknown",
                    after={"channel": "email"},
                )
    if verified:
        request.session.pop("mfa_email_challenge", None)
        messages.success(request, "مالکیت ایمیل تأیید شد.")
    else:
        messages.error(request, "کد نامعتبر یا منقضی است.")
    return redirect("mfa:security_settings")


@login_required
@require_POST
def start_bale_link(request):
    if not request.user.check_password(request.POST.get("current_password", "")):
        messages.error(request, "برای اتصال بله، تأیید مجدد گذرواژه لازم است.")
        return redirect("mfa:security_settings")
    with transaction.atomic():
        config = MFAChannelConfiguration.objects.select_for_update().filter(channel="bale", is_enabled=True).first()
        if (
            not config or not config.encrypted_bot_token
            or not re.fullmatch(r"[A-Za-z0-9_]{5,32}", config.bot_username or "")
        ):
            messages.error(request, "اتصال ربات بله هنوز توسط مدیر سامانه پیکربندی نشده است.")
            return redirect("mfa:security_settings")
        raw_token = secrets.token_urlsafe(24)
        now = timezone.now()
        BaleLinkRequest.objects.filter(user=request.user, consumed_at__isnull=True).update(consumed_at=now)
        link = BaleLinkRequest.objects.create(
            user=request.user,
            token_digest=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
            expires_at=now + timedelta(minutes=10),
        )
        request.session["mfa_bale_link_request"] = str(link.pk)
        request.session["mfa_bale_link_digest"] = link.token_digest
        request.session["mfa_bale_link_url"] = f"https://ble.ir/{config.bot_username}?start={raw_token}"
        AuditEvent.objects.create(
            actor=request.user, action="mfa.destination.bale.link_requested",
            target_type="mfa_bale_link_request", target_id=str(link.pk),
            after={"channel": "bale", "expires_at": link.expires_at.isoformat()},
        )
    messages.success(request, "پیوند اتصال بله ایجاد شد و ۱۰ دقیقه اعتبار دارد.")
    return redirect("mfa:security_settings")


@login_required
@require_POST
def update_user_mfa(request):
    if not request.user.check_password(request.POST.get("current_password", "")):
        messages.error(request, "برای تغییر تنظیمات OTP، گذرواژه فعلی را تأیید کنید.")
        return redirect("mfa:security_settings")
    with transaction.atomic():
        policy = MFAPlatformPolicy.objects.select_for_update().filter(pk=1).first()
        settings_obj, _ = UserMFASettings.objects.select_for_update().get_or_create(user=request.user)
        before = {"is_enabled": settings_obj.is_enabled, "preferred_channel": settings_obj.preferred_channel}
        enable = request.POST.get("enabled") == "on"
        if not enable and policy and policy.require_mfa:
            messages.error(request, "مدیر ارشد سامانه احراز هویت دومرحله‌ای را اجباری کرده است.")
            return redirect("mfa:security_settings")
        channel = request.POST.get("preferred_channel", "email")
        if enable:
            config = MFAChannelConfiguration.objects.select_for_update().filter(
                channel=channel, is_enabled=True
            ).exists()
            address = UserDeliveryAddress.objects.select_for_update().filter(
                user=request.user, channel=channel, is_active=True, is_verified=True
            ).first()
            if not address or not config or channel not in ("email", "bale"):
                messages.error(request, "برای فعال‌سازی، ابتدا یک مقصد تأییدشده در کانال فعال انتخاب کنید.")
                return redirect("mfa:security_settings")
        settings_obj.is_enabled = enable
        settings_obj.preferred_channel = channel
        settings_obj.save(update_fields=("is_enabled", "preferred_channel", "updated_at"))
        AuditEvent.objects.create(
            actor=request.user, action="mfa.user_settings.updated",
            target_type="mfa_user_settings", target_id=str(settings_obj.pk),
            before=before,
            after={"is_enabled": settings_obj.is_enabled, "preferred_channel": settings_obj.preferred_channel},
        )
    messages.success(request, "تنظیمات تأیید دومرحله‌ای ذخیره شد.")
    return redirect("mfa:security_settings")



def login_challenge(request):
    user_id = request.session.get("mfa_pending_user_id")
    challenge_id = request.session.get("mfa_login_challenge_id")
    channel = request.session.get("mfa_login_channel")
    if not user_id or not challenge_id or not channel:
        return redirect("identity:login")
    from django.contrib.auth import get_user_model
    User = get_user_model()
    user = User.objects.filter(pk=user_id, is_active=True).first()
    if user is None:
        request.session.flush()
        return redirect("identity:login")
    if request.method == "POST":
        if request.POST.get("action") == "resend":
            try:
                challenge = issue_otp(
                    user=user, channel=channel, purpose="login_mfa",
                    binding=request.session.session_key,
                )
                request.session["mfa_login_challenge_id"] = str(challenge.pk)
                messages.success(request, "کد جدید ارسال شد.")
            except Exception:
                messages.error(request, "ارسال مجدد کد در حال حاضر ممکن نیست.")
            return redirect("mfa:login_challenge")
        if verify_otp(
            challenge_id=challenge_id, user=user, code=request.POST.get("code", ""),
            purpose="login_mfa", binding=request.session.session_key,
        ):
            next_url = request.session.pop("mfa_login_next", None)
            for key in ("mfa_pending_user_id", "mfa_login_challenge_id", "mfa_login_channel"):
                request.session.pop(key, None)
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            request.session.pop("active_branch_id", None)
            if getattr(user, "force_password_change", False):
                return redirect("identity:password_change")
            if next_url and url_has_allowed_host_and_scheme(
                next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
            ):
                return redirect(next_url)
            return redirect("identity:select_branch")
        messages.error(request, "کد واردشده معتبر نیست یا مهلت آن پایان یافته است.")
    return render(request, "mfa/login_challenge.html", {"channel": channel})
