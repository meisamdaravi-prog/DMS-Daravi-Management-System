from .localization import tr_lazy
from django.db import transaction
from .models import Journal
from .services import register_journal

@transaction.atomic
def register_correction(*, original_id, year, period, date, lines, actor, reason):
    original = Journal.objects.select_for_update().get(pk=original_id)
    if original.status != "final":
        raise ValueError(tr_lazy("فقط سند قطعی قابل اصلاح است"))
    if not reason.strip():
        raise ValueError(tr_lazy("علت اصلاح لازم است"))
    return register_journal(year=year, period=period, branch=original.branch,
        date=date, lines=lines, actor=actor, description=reason,
        source=original.source, correction_of=original)
