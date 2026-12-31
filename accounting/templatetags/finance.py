from decimal import Decimal, InvalidOperation
from django import template
from accounting.calendar import jalali_text

register = template.Library()

@register.filter
def rial(value):
    try:
        return f"{Decimal(value or 0):,.0f}"
    except (InvalidOperation, ValueError, TypeError):
        return "—"

@register.filter
def serial(value):
    return f"{int(value):07d}" if value is not None else "—"

@register.filter
def status_fa(value):
    return {"draft": "پیش‌نویس", "registered": "ثبت‌شده، تأییدنشده",
            "approved": "تأییدشده", "final": "قطعی", "void": "باطل"}.get(value, value)

@register.filter
def kind_fa(value):
    return {"sale": "فروش", "purchase": "خرید", "receipt": "دریافت",
            "payment": "پرداخت", "expense": "هزینه"}.get(value, value)

register.filter('jalali', jalali_text)
