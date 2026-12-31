from .localization import tr_lazy
from decimal import Decimal
from django.db import transaction
from .models import FinancialDocument, Allocation
from .operations import money
from .revisions import log

@transaction.atomic
def allocate(*, payment_id, invoice_id, amount, actor):
    ids=sorted({payment_id,invoice_id})
    locked={d.pk:d for d in FinancialDocument.objects.select_for_update().filter(pk__in=ids).order_by("pk")}
    if len(locked) != 2:
        raise ValueError("دو سند معتبر لازم است")
    payment,invoice=locked[payment_id],locked[invoice_id]
    expected={"receipt":"sale","payment":"purchase"}.get(payment.kind)
    value=money(amount)
    if (expected != invoice.kind or value <= 0 or payment.status == "void" or invoice.status == "void"
        or not payment.party_id or payment.party_id != invoice.party_id
        or payment.branch_id != invoice.branch_id or payment.year_id != invoice.year_id):
        raise ValueError(tr_lazy("تخصیص نامعتبر است"))
    if payment.year.closed:
        raise ValueError(tr_lazy("سال مالی بسته است"))
    used=sum(payment.allocations.values_list("amount",flat=True),Decimal(0))
    settled=sum(invoice.settlements.values_list("amount",flat=True),Decimal(0))
    if used+value > payment.total or settled+value > invoice.total:
        raise ValueError(tr_lazy("مبلغ از مانده قابل تسویه بیشتر است"))
    allocation=Allocation.objects.create(payment=payment,invoice=invoice,amount=value)
    for doc in (payment,invoice):
        log(doc.kind,doc.pk,"allocated",actor,{"allocation_id":allocation.pk,"amount":str(value)})
    return allocation
