from .localization import tr_lazy
from decimal import Decimal
from django.db.models import Sum
from .models import Journal, FinancialDocument

def reconcile(year, branch=None):
    issues=[]
    for j in Journal.objects.filter(year=year, **({"branch": branch} if branch is not None else {})).annotate(d=Sum("lines__debit"),c=Sum("lines__credit")).iterator():
        if j.status!="void" and (not j.d or j.d!=j.c):
            issues.append(("journal",j.pk,tr_lazy("سند فاقد توازن است")))
    for doc in FinancialDocument.objects.filter(year=year, **({"branch": branch} if branch is not None else {})).iterator():
        if doc.status=="void": continue
        originals=doc.journals.filter(correction_of__isnull=True).exclude(status="void").count()
        if originals!=1:
            issues.append((doc.kind,doc.pk,tr_lazy("تعداد اسناد اصلی مرتبط باید یک باشد")))
        paid=doc.allocations.aggregate(v=Sum("amount"))["v"] or Decimal(0)
        settled=doc.settlements.aggregate(v=Sum("amount"))["v"] or Decimal(0)
        if paid>doc.total or settled>doc.total:
            issues.append((doc.kind,doc.pk,tr_lazy("تخصیص از مبلغ سند بیشتر است")))
    return issues
