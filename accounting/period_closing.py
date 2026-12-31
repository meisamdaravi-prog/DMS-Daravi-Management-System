from .localization import tr_lazy
from django.db import transaction
from .models import FiscalYear,FiscalPeriod,Journal,DocumentEvent
from .services import register_journal

@transaction.atomic
def register_opening(*,year,period,branch,lines,actor,description=tr_lazy("سند افتتاحیه")):
    year=FiscalYear.objects.select_for_update().get(pk=year.pk)
    if Journal.objects.filter(year=year,branch=branch,entry_kind="opening").exclude(status="void").exists():
        raise ValueError(tr_lazy("برای این شعبه و سال سند افتتاحیه وجود دارد"))
    journal=register_journal(year=year,period=period,branch=branch,date=year.starts_on,
                            lines=lines,actor=actor,description=description)
    journal.entry_kind="opening"
    journal.save(update_fields=["entry_kind"])
    return journal

@transaction.atomic
def close_period(pk,actor):
    period=FiscalPeriod.objects.select_for_update().get(pk=pk)
    year=FiscalYear.objects.select_for_update().get(pk=period.year_id)
    if year.closed or period.closed:
        raise ValueError(tr_lazy("دوره یا سال قبلاً بسته شده است"))
    if Journal.objects.filter(period=period).exclude(status__in=["final","void"]).exists():
        raise ValueError(tr_lazy("همه اسناد دوره باید قطعی یا باطل شوند"))
    period.closed=True
    period.save(update_fields=["closed"])
    DocumentEvent.objects.create(object_type="period",object_id=pk,action="closed",actor_reference=actor)

@transaction.atomic
def close_year(pk,actor):
    year=FiscalYear.objects.select_for_update().get(pk=pk)
    if year.closed: raise ValueError(tr_lazy("سال قبلاً بسته شده است"))
    if Journal.objects.filter(year=year).exclude(status__in=["final","void"]).exists():
        raise ValueError(tr_lazy("همه اسناد سال باید قطعی یا باطل شوند"))
    FiscalPeriod.objects.filter(year=year).update(closed=True)
    year.closed=True
    year.save(update_fields=["closed"])
    DocumentEvent.objects.create(object_type="year",object_id=pk,action="closed",actor_reference=actor)
