from .localization import tr_lazy
"""Chart code formatting and floating-detail numbering."""
from django.db import transaction
from .models import Detail, NumberCounter

def combined_code(account_code, detail_code=None):
    if len(account_code) != 3 or not account_code.isascii() or not account_code.isdigit():
        return account_code
    if detail_code and (len(detail_code) != 7 or not detail_code.isascii() or not detail_code.isdigit()):
        return account_code + " / " + detail_code
    return account_code[:1] + account_code[:2] + account_code + (detail_code or "0000000")

@transaction.atomic
def allocate_detail_code():
    counter, created = NumberCounter.objects.get_or_create(kind="detail", scope="")
    counter = NumberCounter.objects.select_for_update().get(pk=counter.pk)
    if created:
        existing = (int(c) for c in Detail.objects.values_list("code", flat=True) if len(c)==7 and c.isascii() and c.isdigit())
        counter.last_number = max(existing, default=0)
    number = counter.last_number + 1
    while number <= 9999999 and Detail.objects.filter(code=f"{number:07d}").exists():
        number += 1
    if number > 9999999:
        raise ValueError(tr_lazy("ظرفیت کد تفصیلی هفت‌رقمی تمام شده است"))
    counter.last_number = number
    counter.save(update_fields=["last_number"])
    return f"{number:07d}"
