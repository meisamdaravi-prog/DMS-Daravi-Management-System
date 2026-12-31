from .localization import tr_lazy
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from .models import NumberCounter, Journal, JournalLine, FiscalYear, FiscalPeriod, DocumentEvent, Account, Detail


def next_number(kind, scope=""):
    """Call inside the transaction that registers the document."""
    if not transaction.get_connection().in_atomic_block:
        raise ValueError(tr_lazy("شماره‌گذاری باید در تراکنش انجام شود"))
    counter, _ = NumberCounter.objects.get_or_create(kind=kind, scope=scope)
    counter = NumberCounter.objects.select_for_update().get(pk=counter.pk)
    counter.last_number += 1
    counter.save(update_fields=["last_number"])
    return counter.last_number


def event(journal, action, actor):
    DocumentEvent.objects.create(object_type="journal", object_id=journal.pk,
                                 action=action, actor_reference=actor)


def check_period(year, period, date):
    if year.closed or period.closed:
        raise ValueError(tr_lazy("سال یا دوره مالی بسته است"))
    if period.year_id != year.pk:
        raise ValueError(tr_lazy("دوره متعلق به سال مالی نیست"))
    if not (year.starts_on <= date <= year.ends_on and period.starts_on <= date <= period.ends_on):
        raise ValueError(tr_lazy("تاریخ خارج از دوره مالی است"))


def validate_lines(lines):
    if len(lines) < 2:
        raise ValueError(tr_lazy("سند حداقل دو ردیف نیاز دارد"))
    # Read current chart state while posting holds the accounting transaction.
    accounts = Account.objects.filter(pk__in={line["account"].pk for line in lines}).order_by("pk")
    details = Detail.objects.filter(pk__in={line["detail"].pk for line in lines if line.get("detail")}).order_by("pk")
    if transaction.get_connection().in_atomic_block:
        accounts = accounts.select_for_update()
        details = details.select_for_update()
    current_accounts = {a.pk: a for a in accounts}
    current_details = {d.pk: d for d in details}
    debit = credit = Decimal(0)
    for line in lines:
        d = Decimal(str(line["debit"]))
        c = Decimal(str(line["credit"]))
        if not d.is_finite() or not c.is_finite() or d != d.to_integral_value() or c != c.to_integral_value():
            raise ValueError(tr_lazy("مبلغ ریالی باید عدد صحیح باشد"))
        if not ((d > 0 and c == 0) or (c > 0 and d == 0)):
            raise ValueError(tr_lazy("هر ردیف فقط بدهکار یا بستانکار است"))
        account = current_accounts.get(line["account"].pk)
        if account is None: raise ValueError(tr_lazy("حساب یافت نشد"))
        detail = line.get("detail")
        if detail: 
            detail = current_details.get(detail.pk)
            if detail is None: raise ValueError(tr_lazy("تفصیلی یافت نشد"))
        if account.level != 3 or not account.active:
            raise ValueError(tr_lazy("حساب معین فعال لازم است"))
        if detail and (not detail.active or not detail.accounts.filter(pk=account.pk).exists()):
            raise ValueError(tr_lazy("تفصیلی با حساب معین مرتبط نیست"))
        debit += d
        credit += c
    if debit != credit:
        raise ValueError(tr_lazy("سند تراز نیست"))


@transaction.atomic
def register_journal(*, year, period, branch, date, lines, actor, description="", source=None, correction_of=None):
    year = FiscalYear.objects.select_for_update().get(pk=year.pk)
    period = FiscalPeriod.objects.select_for_update().get(pk=period.pk)
    check_period(year, period, date)
    validate_lines(lines)
    journal = Journal.objects.create(
        year=year, period=period, branch=branch, financial_date=date,
        number=next_number("journal", str(year.pk)), description=description,
        status="registered", registered_at=timezone.now(), source=source,
        correction_of=correction_of, entry_kind="correction" if correction_of else "normal")
    JournalLine.objects.bulk_create([
        JournalLine(journal=journal, account=line["account"], detail=line.get("detail"),
                    debit=Decimal(str(line["debit"])), credit=Decimal(str(line["credit"])),
                    description=line.get("description", ""))
        for line in lines
    ])
    event(journal, "registered", actor)
    return journal


@transaction.atomic
def transition_journal(journal_id, target, actor):
    journal = Journal.objects.select_for_update().get(pk=journal_id)
    year = FiscalYear.objects.select_for_update().get(pk=journal.year_id)
    period = FiscalPeriod.objects.select_for_update().get(pk=journal.period_id)
    check_period(year, period, journal.financial_date)
    allowed = {("registered", "approved"), ("approved", "final")}
    if (journal.status, target) not in allowed:
        raise ValueError(tr_lazy("تغییر وضعیت مجاز نیست"))
    if target == "approved":
        registration_event = DocumentEvent.objects.filter(
            object_type="journal",
            object_id=journal.pk,
            action="registered",
        ).order_by("occurred_at", "pk").first()
        if registration_event is None or registration_event.actor_reference == actor:
            raise ValueError(tr_lazy("تأییدکننده باید با ثبت‌کننده سند متفاوت باشد و ثبت‌کننده قابل احراز باشد"))
    lines = [{"account": l.account, "detail": l.detail, "debit": l.debit, "credit": l.credit}
             for l in journal.lines.select_related("account", "detail")]
    # Inactive historical accounts may still require an explicit review.
    validate_lines(lines)
    journal.status = target
    field = "approved_at" if target == "approved" else "final_at"
    setattr(journal, field, timezone.now())
    journal.save(update_fields=["status", field])
    event(journal, target, actor)
    return journal


def official_lines():
    return JournalLine.objects.filter(journal__status__in=["approved", "final"])
