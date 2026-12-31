from .localization import tr_lazy
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from .models import Journal, JournalLine, FinancialDocument, FiscalYear, FiscalPeriod, DocumentEvent
from .services import check_period, validate_lines

def check_window(registered_at, days):
    if not isinstance(days, int) or not 0 <= days <= 45:
        raise ValueError(tr_lazy("مهلت باید بین صفر و ۴۵ روز باشد"))
    if not registered_at or days == 0 or timezone.now() >= registered_at + timedelta(days=days):
        raise ValueError(tr_lazy("مهلت ویرایش پایان یافته است"))

def snapshot(journal):
    return [{"account":l.account_id,"detail":l.detail_id,"debit":str(l.debit),
             "credit":str(l.credit),"description":l.description} for l in journal.lines.all()]

def log(kind, pk, action, actor, details):
    DocumentEvent.objects.create(object_type=kind,object_id=pk,action=action,
                                 actor_reference=actor,details=details)

def locked_journal(pk):
    journal=Journal.objects.select_for_update().get(pk=pk)
    year=FiscalYear.objects.select_for_update().get(pk=journal.year_id)
    period=FiscalPeriod.objects.select_for_update().get(pk=journal.period_id)
    check_period(year,period,journal.financial_date)
    if journal.status != "registered":
        raise ValueError(tr_lazy("فقط سند ثبت‌شده و تأییدنشده قابل تغییر است"))
    return journal,year,period

@transaction.atomic
def revise_manual_journal(*, pk, date, lines, description, actor, days=None):
    journal,year,period=locked_journal(pk)
    if journal.source_id or journal.correction_of_id:
        raise ValueError(tr_lazy("سند وابسته باید از مسیر عملیات منشأ اصلاح شود"))
    from .personal_settings import edit_days_for
    check_window(journal.registered_at,edit_days_for(actor) if days is None else days)
    check_period(year,period,date)
    if journal.entry_kind=="opening" and date!=year.starts_on:
        raise ValueError(tr_lazy("تاریخ افتتاحیه باید آغاز سال مالی باشد"))
    validate_lines(lines)
    old=snapshot(journal)
    journal.lines.all().delete()
    JournalLine.objects.bulk_create([JournalLine(journal=journal,account=l["account"],
        detail=l.get("detail"),debit=l["debit"],credit=l["credit"],description=l.get("description","")) for l in lines])
    journal.financial_date=date
    journal.description=description
    journal.save(update_fields=["financial_date","description"])
    log("journal",pk,"revised",actor,{"previous_lines":old,"description":description})
    return journal

@transaction.atomic
def void_manual_journal(*, pk, actor, reason, days=None):
    journal,_,_=locked_journal(pk)
    if journal.source_id or journal.correction_of_id:
        raise ValueError(tr_lazy("ابطال سند وابسته از مسیر منشأ انجام می‌شود"))
    from .personal_settings import edit_days_for
    check_window(journal.registered_at,edit_days_for(actor) if days is None else days)
    if not reason.strip():
        raise ValueError(tr_lazy("علت ابطال لازم است"))
    journal.status="void"
    journal.save(update_fields=["status"])
    log("journal",pk,"voided",actor,{"reason":reason})
    return journal

@transaction.atomic
def void_operation(*, pk, actor, reason, days=None):
    doc=FinancialDocument.objects.select_for_update().get(pk=pk)
    if not reason.strip() or doc.status != "registered":
        raise ValueError(tr_lazy("وضعیت یا علت ابطال نامعتبر است"))
    from .personal_settings import edit_days_for
    check_window(doc.registered_at,edit_days_for(actor) if days is None else days)
    journals=list(doc.journals.select_for_update().all())
    if not journals or any(j.status != "registered" or j.correction_of_id for j in journals):
        raise ValueError(tr_lazy("سند حسابداری قابل ابطال نیست"))
    if doc.allocations.exists() or doc.settlements.exists():
        raise ValueError(tr_lazy("ابتدا باید تخصیص‌های مرتبط تعیین تکلیف شوند"))
    for j in journals:
        locked_journal(j.pk)
        j.status="void"
        j.save(update_fields=["status"])
        log("journal",j.pk,"voided",actor,{"reason":reason})
    doc.status="void"
    doc.save(update_fields=["status"])
    log(doc.kind,doc.pk,"voided",actor,{"reason":reason})
    return doc

@transaction.atomic
def revise_operation(*,pk,date,actor,description,party=None,items=(),amount=0,
                     settlement_account=None,expense_account=None,mapping=None,days=None,header_discount=0):
    from .operations import prepare
    from .models import InvoiceLine
    doc=FinancialDocument.objects.select_for_update().get(pk=pk)
    if doc.status != "registered" or doc.allocations.exists() or doc.settlements.exists():
        raise ValueError(tr_lazy("سند دارای تخصیص یا وضعیت غیرقابل تغییر است"))
    from .personal_settings import edit_days_for
    check_window(doc.registered_at,edit_days_for(actor) if days is None else days)
    journal=doc.journals.get(correction_of__isnull=True)
    journal,year,period=locked_journal(journal.pk)
    check_period(year,period,date)
    text=f"{doc.kind} {doc.number:07d}"
    prepared,total,lines=prepare(kind=doc.kind,party=party,items=items,amount=amount,
        settlement_account=settlement_account,expense_account=expense_account,mapping=mapping or {},text=text,header_discount=header_discount)
    old={"total":str(doc.total),"date":str(doc.financial_date),"lines":snapshot(journal)}
    doc.items.all().delete()
    InvoiceLine.objects.bulk_create([InvoiceLine(document=doc,**i) for i in prepared])
    journal.lines.all().delete()
    JournalLine.objects.bulk_create([JournalLine(journal=journal,account=l["account"],detail=l.get("detail"),
        debit=l["debit"],credit=l["credit"],description=l.get("description","")) for l in lines])
    doc.financial_date=date
    doc.party=party
    doc.total=total
    doc.header_discount=header_discount
    doc.description=description
    doc.save(update_fields=["financial_date","party","total","description","header_discount"])
    journal.financial_date=date
    journal.save(update_fields=["financial_date"])
    log(doc.kind,pk,"revised",actor,old)
    log("journal",journal.pk,"revised",actor,old)
    return doc

