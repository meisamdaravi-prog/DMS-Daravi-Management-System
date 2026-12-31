from decimal import Decimal
from django.db.models import Sum
from .services import official_lines

def statements(*, year, branch=None):
    rows = official_lines().filter(journal__year=year)
    if branch:
        rows = rows.filter(journal__branch=branch)
    totals = rows.values("account__category","account__code","account__name").annotate(
        debit=Sum("debit"), credit=Sum("credit")).order_by("account__code")
    groups = {k:[] for k in ("asset","liability","equity","revenue","expense","memorandum","unknown")}
    sums = {k:Decimal(0) for k in groups}
    for row in totals:
        category = row["account__category"]
        amount = row["debit"] - row["credit"]
        if category in ("liability","equity","revenue"):
            amount = -amount
        groups[category].append({**row, "balance":amount})
        sums[category] += amount
    profit = sums["revenue"] - sums["expense"]
    difference = sums["asset"] - sums["liability"] - sums["equity"] - profit
    return {"groups":groups,"sums":sums,"profit":profit,"difference":difference}
