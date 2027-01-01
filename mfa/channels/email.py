from django.conf import settings
from django.core.mail import send_mail


def send_otp(*, destination, code, purpose):
    subject = "کد تأیید امنیتی سامانه جامع مدیریت دراوی"
    body = (
        f"کد یک‌بارمصرف شما: {code}\n\n"
        f"کاربرد: {purpose}\nاعتبار کد: ۵ دقیقه\n"
        "این کد را در اختیار هیچ‌کس قرار ندهید. اگر این درخواست از طرف شما نبوده، پیام را نادیده بگیرید."
    )
    return send_mail(
        subject, body, settings.DMS_EMAIL_FROM, [destination],
        fail_silently=False,
    )
