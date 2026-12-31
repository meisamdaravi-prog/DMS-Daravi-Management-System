from decimal import Decimal
from django.db.models import Sum
from .services import official_lines

def ledger(*, year, branch=None, account=None, detail=None, start=None, end=None):
    rows = official_lines().filter(journal__year=year).select_related(
        "journal", "journal__branch", "account", "detail")
    if branch:
        rows = rows.filter(journal__branch=branch)
    if account:
        rows = rows.filter(account=account)
    if detail:
        rows = rows.filter(detail=detail)
    if start:
        rows = rows.filter(journal__financial_date__gte=start)
    if end:
        rows = rows.filter(journal__financial_date__lte=end)
    return rows.order_by("journal__financial_date", "journal__number", "pk")

def trial(*, year, branch=None):
    rows = ledger(year=year, branch=branch).values("account__code","account__name").annotate(
        debit=Sum("debit"), credit=Sum("credit")).order_by("account__code")
    result = []
    for row in rows:
        net = row["debit"] - row["credit"]
        result.append({**row, "debit_balance":max(net,Decimal(0)),
                       "credit_balance":max(-net,Decimal(0))})
    return result

def party_ledger(*, year, party, branch=None):
    if not party.detail_id:
        return official_lines().none()
    return ledger(year=year, branch=branch, detail=party.detail)
