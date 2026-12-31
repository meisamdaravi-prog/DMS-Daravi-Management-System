from .localization import tr_lazy
from decimal import Decimal
from django.db.models import Sum
from .calendar import jalali_text
from .models import Journal, FinancialDocument, Account, Detail, Party
from .services import official_lines

class MappedRows:
    def __init__(self, queryset, transform):
        self.queryset=queryset
        self.transform=transform
    def __len__(self):
        return self.queryset.count()
    def __getitem__(self, key):
        selected=self.queryset[key]
        if isinstance(key,slice):
            return [self.transform(row) for row in selected]
        return self.transform(selected)
    def __iter__(self):
        return (self.transform(row) for row in self.queryset.iterator(chunk_size=500))

def rial(value):
    return f"{value or 0:,.0f}"

def run_report(*,mode,year,branch=None,account=None,detail=None,start=None,end=None):
    if start and end and start>end:
        raise ValueError(tr_lazy("تاریخ شروع پس از پایان است"))
    lines=official_lines().filter(journal__year=year)
    journals=Journal.objects.filter(year=year)
    docs=FinancialDocument.objects.filter(year=year)
    if branch:
        lines=lines.filter(journal__branch=branch)
        journals=journals.filter(branch=branch)
        docs=docs.filter(branch=branch)
    if start:
        lines=lines.filter(journal__financial_date__gte=start)
        journals=journals.filter(financial_date__gte=start)
        docs=docs.filter(financial_date__gte=start)
    if end:
        lines=lines.filter(journal__financial_date__lte=end)
        journals=journals.filter(financial_date__lte=end)
        docs=docs.filter(financial_date__lte=end)
    if account: lines=lines.filter(account=account)
    if detail: lines=lines.filter(detail=detail)
    if mode=="ledger":
        cols=[tr_lazy("تاریخ"),tr_lazy("شماره سند"),tr_lazy("شعبه"),tr_lazy("حساب"),tr_lazy("تفصیلی"),tr_lazy("شرح"),tr_lazy("بدهکار"),tr_lazy("بستانکار")]
        qs=lines.select_related("journal","journal__branch","account","detail").order_by("journal__financial_date","journal__number","pk")
        rows=MappedRows(qs,lambda l:(jalali_text(l.journal.financial_date),f"{l.journal.number:07d}",
            l.journal.branch.name,l.display_code + " · " + l.account.name,l.detail.name if l.detail else "—",l.description,rial(l.debit),rial(l.credit)))
        return cols,rows
    if mode in ("trial","party","treasury"):
        from .balances import balance_rows
        return balance_rows(mode=mode,year=year,branch=branch,account=account,detail=detail,start=start,end=end)
    if mode=="journal":
        data=journals.filter(status__in=["approved","final"]).annotate(debit=Sum("lines__debit"),credit=Sum("lines__credit")).select_related("branch").order_by("financial_date","number")
        return [tr_lazy("تاریخ"),tr_lazy("شماره"),tr_lazy("شعبه"),tr_lazy("شرح"),tr_lazy("بدهکار"),tr_lazy("بستانکار")],MappedRows(data,
            lambda j:(jalali_text(j.financial_date),f"{j.number:07d}",j.branch.name,j.description,rial(j.debit),rial(j.credit)))
    if mode=="pending":
        data=journals.filter(status="registered").select_related("branch").order_by("financial_date","number")
        return [tr_lazy("تاریخ"),tr_lazy("شماره"),tr_lazy("شعبه"),tr_lazy("شرح")],MappedRows(data,
            lambda j:(jalali_text(j.financial_date),f"{j.number:07d}",j.branch.name,j.description))
    if mode in ("sale","purchase","receipt","payment","expense"):
        data=docs.filter(kind=mode).exclude(status="void").select_related("party","branch").order_by("financial_date","number")
        return [tr_lazy("تاریخ"),tr_lazy("شماره"),tr_lazy("شعبه"),tr_lazy("طرف حساب"),tr_lazy("مبلغ ریال")],MappedRows(data,
            lambda d:(jalali_text(d.financial_date),f"{d.number:07d}",d.branch.name,d.party.name if d.party else "—",rial(d.total)))
    raise ValueError(tr_lazy("نوع گزارش نامعتبر است"))
