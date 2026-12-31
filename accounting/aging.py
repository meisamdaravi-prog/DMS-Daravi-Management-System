from decimal import Decimal
from django.db.models import Sum
from .models import FinancialDocument

def invoice_balances(*,year,party=None,branch=None,as_of=None):
    """Operational invoice balances using approved original journals only."""
    docs=FinancialDocument.objects.filter(year=year,kind__in=["sale","purchase"],status="registered",
        journals__correction_of__isnull=True,journals__status__in=["approved","final"]).distinct()
    if party: docs=docs.filter(party=party)
    if branch: docs=docs.filter(branch=branch)
    if as_of: docs=docs.filter(financial_date__lte=as_of)
    result=[]
    for doc in docs.select_related("party","branch"):
        allocations=doc.settlements.filter(payment__journals__correction_of__isnull=True,
            payment__journals__status__in=["approved","final"])
        if as_of: allocations=allocations.filter(payment__financial_date__lte=as_of)
        paid=allocations.aggregate(v=Sum("amount"))["v"] or Decimal(0)
        result.append(dict(document=doc,settled=paid,remaining=doc.total-paid))
    return result
