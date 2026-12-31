import datetime
import jdatetime
from django import forms
from django.core.exceptions import ValidationError

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

def jalali_text(value):
    if not value:
        return ""
    if isinstance(value, datetime.datetime):
        value = value.date()
    return jdatetime.date.fromgregorian(date=value).strftime("%Y/%m/%d")

class JalaliDateField(forms.Field):
    widget = forms.TextInput(attrs={"placeholder":"۱۴۰۵/۰۱/۰۱", "dir":"ltr", "autocomplete":"off"})
    def to_python(self, value):
        if not value:
            return None
        try:
            year, month, day = map(int, str(value).translate(DIGITS).strip().replace("-", "/").split("/"))
            return jdatetime.date(year, month, day).togregorian()
        except (ValueError, TypeError, OverflowError):
            raise ValidationError("تاریخ شمسی معتبر وارد کنید.")
