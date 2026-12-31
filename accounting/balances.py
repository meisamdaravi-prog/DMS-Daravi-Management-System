from .localization import tr_lazy
from decimal import Decimal
from django.db.models import Sum,Q
from .services import official_lines
from .models import Party

def balance_rows(*,mode,year,branch=None,account=None,detail=None,start=None,end=None):
    rows=official_lines().filter(journal__year=year)
    if branch: rows=rows.filter(journal__branch=branch)
    if account: rows=rows.filter(account=account)
    if detail: rows=rows.filter(detail=detail)
    if end: rows=rows.filter(journal__financial_date__lte=end)
    if mode=="party":
        rows=rows.filter(detail_id__in=Party.objects.exclude(detail_id=None).values_list("detail_id",flat=True))
        keys=("account__code","detail__code","detail__name")
    else:
        if mode=="treasury": rows=rows.filter(account__is_treasury=True)
        keys=("account__code","account__name")
    opening=Q(journal__entry_kind="opening")
    if start: opening |= Q(journal__financial_date__lt=start)
    movement=~opening
    totals=rows.values(*keys).annotate(
        od=Sum("debit",filter=opening,default=Decimal(0)),
        oc=Sum("credit",filter=opening,default=Decimal(0)),
        md=Sum("debit",filter=movement,default=Decimal(0)),
        mc=Sum("credit",filter=movement,default=Decimal(0))).order_by(*keys)
    def split(net): return max(net,Decimal(0)),max(-net,Decimal(0))
    def fmt(n): return f"{n:,.0f}"
    result=[]
    for r in totals:
        opening_net=r["od"]-r["oc"]
        od,oc=split(opening_net)
        cd,cc=split(opening_net+r["md"]-r["mc"])
        if mode=="party":
            from .account_codes import combined_code
            code, name = combined_code(r["account__code"],r["detail__code"]), r["detail__name"]
        else:
            code, name = r[keys[0]], r[keys[1]]
        result.append((code,name,fmt(od),fmt(oc),fmt(r["md"]),fmt(r["mc"]),fmt(cd),fmt(cc)))
    return [tr_lazy("کد"),tr_lazy("عنوان"),tr_lazy("افتتاحیه بدهکار"),tr_lazy("افتتاحیه بستانکار"),tr_lazy("گردش بدهکار"),tr_lazy("گردش بستانکار"),tr_lazy("مانده بدهکار"),tr_lazy("مانده بستانکار")],result
