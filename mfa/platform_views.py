from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import redirect, render
import re
from django.views.decorators.http import require_POST

from identity.access import has_permission
from identity.access_models import AuditEvent
from .channels.bale import call_bale
from .crypto import encrypt_secret
from .services import all_active_users_have_mfa_destination
from .models import MFAChannelConfiguration, MFAPlatformPolicy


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
            with transaction.atomic():
                policy = MFAPlatformPolicy.objects.select_for_update().filter(pk=1).first()
                email, _ = MFAChannelConfiguration.objects.select_for_update().get_or_create(channel="email")
                before = {"is_enabled": email.is_enabled}
                enabled = request.POST.get("email_enabled") == "on"
                if not enabled and policy and policy.require_mfa and not all_active_users_have_mfa_destination(excluding_channel="email"):
                    messages.error(request, "غیرفعال‌سازی ایمیل ممکن نیست؛ برخی کاربران مشمول سیاست اجباری MFA فقط مقصد ایمیل معتبر دارند.")
                    return redirect("mfa:channel_configuration")
                email.is_enabled = enabled
                email.updated_by = request.user
                email.save(update_fields=("is_enabled", "updated_by", "updated_at"))
                AuditEvent.objects.create(
                    actor=request.user, action="mfa.channel.email.updated",
                    target_type="mfa_channel_configuration", target_id=str(email.pk),
                    before=before, after={"is_enabled": email.is_enabled},
                )
            messages.success(request, "وضعیت کانال ایمیل ذخیره شد.")
        elif action == "save_bale":
            token = request.POST.get("bot_token", "").strip()
            username = request.POST.get("bot_username", "").strip().lstrip("@")
            with transaction.atomic():
                policy = MFAPlatformPolicy.objects.select_for_update().filter(pk=1).first()
                bale, _ = MFAChannelConfiguration.objects.select_for_update().get_or_create(channel="bale")
                before = {
                    "is_enabled": bale.is_enabled,
                    "bot_username": bale.bot_username,
                    "token_configured": bool(bale.encrypted_bot_token),
                }
                if token:
                    if not re.fullmatch(r"[A-Za-z0-9:_-]{20,256}", token):
                        messages.error(request, "قالب Bot Token معتبر نیست.")
                        return redirect("mfa:channel_configuration")
                    bale.encrypted_bot_token = encrypt_secret(token)
                if username:
                    if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
                        messages.error(request, "نام کاربری ربات بله معتبر نیست.")
                        return redirect("mfa:channel_configuration")
                    bale.bot_username = username
                enabled = request.POST.get("bale_enabled") == "on" and bool(bale.encrypted_bot_token) and bool(bale.bot_username)
                if not enabled and policy and policy.require_mfa and not all_active_users_have_mfa_destination(excluding_channel="bale"):
                    messages.error(request, "غیرفعال‌سازی بله ممکن نیست؛ برخی کاربران مشمول سیاست اجباری MFA فقط مقصد بله معتبر دارند.")
                    return redirect("mfa:channel_configuration")
                bale.is_enabled = enabled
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
            with transaction.atomic():
                policy, _ = MFAPlatformPolicy.objects.select_for_update().get_or_create(pk=1)
                before = {"require_mfa": policy.require_mfa}
                require_mfa = request.POST.get("require_mfa") == "on"
                if require_mfa and not all_active_users_have_mfa_destination():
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
        sms, _ = MFAChannelConfiguration.objects.get_or_create(channel="sms", defaults={"is_enabled": False})
        if sms.is_enabled:
            sms.is_enabled = False
            sms.save(update_fields=("is_enabled", "updated_at"))
        return redirect("mfa:channel_configuration")
    return render(request, "mfa/platform_channels.html", {
        "email": email, "bale": bale, "sms": sms,
        "bale_token_configured": bool(bale.encrypted_bot_token),
        "policy": policy,
    })
