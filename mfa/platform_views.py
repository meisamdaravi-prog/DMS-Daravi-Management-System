from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ImproperlyConfigured
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from identity.access import has_permission
from identity.access_models import AuditEvent
from .channels.bale import call_bale
from .crypto import encrypt_secret
from .models import MFAChannelConfiguration, MFAPlatformPolicy, UserDeliveryAddress


@login_required
def channel_configuration(request):
    if not has_permission(request.user, "platform.security_policy.manage"):
        return HttpResponseForbidden("مجوز مدیریت سیاست امنیتی سامانه لازم است.")
    email = MFAChannelConfiguration.objects.filter(channel="email").first()
    bale = MFAChannelConfiguration.objects.filter(channel="bale").first()
    sms = MFAChannelConfiguration.objects.filter(channel="sms").first()
    policy = MFAPlatformPolicy.objects.filter(pk=1).first()
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_email":
            email, _ = MFAChannelConfiguration.objects.get_or_create(channel="email")
            before = {"is_enabled": email.is_enabled}
            email.is_enabled = request.POST.get("email_enabled") == "on"
            email.updated_by = request.user
            email.save(update_fields=("is_enabled", "updated_by", "updated_at"))
            AuditEvent.objects.create(
                actor=request.user, action="mfa.channel.email.updated",
                target_type="mfa_channel_configuration", target_id=str(email.pk),
                before=before, after={"is_enabled": email.is_enabled},
            )
            messages.success(request, "وضعیت کانال ایمیل ذخیره شد.")
        elif action == "save_bale":
            bale, _ = MFAChannelConfiguration.objects.get_or_create(channel="bale")
            token = request.POST.get("bot_token", "").strip()
            username = request.POST.get("bot_username", "").strip().lstrip("@")
            before = {
                "is_enabled": bale.is_enabled,
                "bot_username": bale.bot_username,
                "token_configured": bool(bale.encrypted_bot_token),
            }
            if token:
                if len(token) < 20:
                    messages.error(request, "Bot Token واردشده معتبر به نظر نمی‌رسد.")
                    return redirect("mfa:channel_configuration")
                bale.encrypted_bot_token = encrypt_secret(token)
            if username:
                bale.bot_username = username
            bale.is_enabled = request.POST.get("bale_enabled") == "on" and bool(bale.encrypted_bot_token) and bool(bale.bot_username)
            bale.updated_by = request.user
            bale.save(update_fields=("encrypted_bot_token", "bot_username", "is_enabled", "updated_by", "updated_at"))
            AuditEvent.objects.create(
                actor=request.user, action="mfa.channel.bale.updated",
                target_type="mfa_channel_configuration", target_id=str(bale.pk),
                before=before,
                after={
                    "is_enabled": bale.is_enabled,
                    "bot_username": bale.bot_username,
                    "token_configured": bool(bale.encrypted_bot_token),
                },
            )
            messages.success(request, "تنظیمات ربات بله ذخیره شد؛ Token دوباره نمایش داده نمی‌شود.")
        elif action == "save_policy":
            policy, _ = MFAPlatformPolicy.objects.get_or_create(pk=1)
            before = {"require_mfa": policy.require_mfa}
            require_mfa = request.POST.get("require_mfa") == "on"
            if require_mfa:
                enabled_channels = MFAChannelConfiguration.objects.filter(
                    is_enabled=True, channel__in=("email", "bale")
                ).values("channel")
                covered_users = set(UserDeliveryAddress.objects.filter(
                    is_active=True, is_verified=True, channel__in=enabled_channels
                ).values_list("user_id", flat=True))
                uncovered = get_user_model().objects.filter(is_active=True).exclude(pk__in=covered_users)
                if uncovered.exists():
                    messages.error(
                        request,
                        "سیاست سراسری فعال نشد؛ ابتدا برای تمام حساب‌های فعال، مقصد تأییدشده در یک کانال فعال ثبت کنید.",
                    )
                    return redirect("mfa:channel_configuration")
            policy.require_mfa = require_mfa
            policy.updated_by = request.user
            policy.save(update_fields=("require_mfa", "updated_by", "updated_at"))
            AuditEvent.objects.create(
                actor=request.user, action="mfa.platform_policy.updated",
                target_type="mfa_platform_policy", target_id=str(policy.pk),
                before=before, after={"require_mfa": policy.require_mfa},
            )
            messages.success(request, "سیاست سراسری MFA ذخیره شد.")
        elif action == "test_bale":
            bale = bale or MFAChannelConfiguration.objects.filter(channel="bale").first()
            if not bale or not bale.encrypted_bot_token:
                messages.error(request, "ابتدا Bot Token را ذخیره کنید.")
            else:
                try:
                    result = call_bale("getMe")
                    messages.success(request, f"اتصال ربات بله موفق بود: {result.get('username', 'Bot')}")
                except Exception:
                    messages.error(request, "ارتباط با Bot API بله برقرار نشد؛ Token و دسترسی شبکه را بررسی کنید.")
        else:
            return HttpResponseForbidden("عملیات نامعتبر است.")
        # SMS remains unavailable in this release, regardless of submitted form values.
        sms, _ = MFAChannelConfiguration.objects.get_or_create(channel="sms", defaults={"is_enabled": False})
        sms.is_enabled = False
        sms.save(update_fields=("is_enabled", "updated_at"))
        return redirect("mfa:channel_configuration")
    return render(request, "mfa/platform_channels.html", {
        "email": email, "bale": bale, "sms": sms,
        "bale_token_configured": bool(bale.encrypted_bot_token),
        "policy": policy,
    })
