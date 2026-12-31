from .localization import tr_lazy
from decimal import Decimal, ROUND_FLOOR, ROUND_HALF_UP
from django.db import transaction
from django.utils import timezone
from .models import FinancialDocument, InvoiceLine, Allocation, DocumentEvent
from .services import next_number, register_journal, check_period, validate_lines

def money(value):
    amount=Decimal(str(value))
    if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value():
        raise ValueError(tr_lazy("مبلغ ریالی نامعتبر است"))
    return amount

def line(account, debit=0, credit=0, detail=None, description=""):
    return dict(account=account,debit=debit,credit=credit,detail=detail,description=description)

def invoice_rows(items,header_discount=0):
    rows=[]
    for item in items:
        quantity=Decimal(str(item["quantity"]))
        price=money(item["unit_price"])
        discount=money(item.get("discount",0))
        if not quantity.is_finite() or quantity <= 0 or not item["item"].active:
            raise ValueError(tr_lazy("کالا یا تعداد نامعتبر است"))
        gross=quantity*price
        if gross != gross.to_integral_value() or discount > gross:
            raise ValueError(tr_lazy("مبلغ ردیف نامعتبر است"))
        rows.append(dict(item=item["item"],quantity=quantity,unit_price=price,
                         discount=discount,net=gross-discount,input=item))
    if not rows: raise ValueError(tr_lazy("حداقل یک ردیف لازم است"))
    header_discount=money(header_discount)
    net=sum((r["net"] for r in rows),Decimal(0))
    if header_discount > net or net <= 0:
        raise ValueError(tr_lazy("تخفیف کل از مبلغ خالص بیشتر است"))
    shares=[header_discount*r["net"]/net for r in rows]
    floors=[v.to_integral_value(rounding=ROUND_FLOOR) for v in shares]
    remaining=int(header_discount-sum(floors,Decimal(0)))
    order=sorted(range(len(rows)),key=lambda i:(-(shares[i]-floors[i]),i))
    for i in order[:remaining]: floors[i]+=1
    prepared=[]
    total=tax_total=Decimal(0)
    for i,r in enumerate(rows):
        taxable=r["net"]-floors[i]
        raw=r["input"]
        rate=raw.get("tax_rate")
        if rate is not None:
            rate=Decimal(str(rate))
            if not rate.is_finite() or rate < 0 or rate > 100:
                raise ValueError(tr_lazy("نرخ مالیات نامعتبر است"))
            tax=(taxable*rate/100).quantize(Decimal(1),rounding=ROUND_HALF_UP)
        else:
            tax=money(raw.get("tax",0))
        prepared.append(dict(item=r["item"],quantity=r["quantity"],unit_price=r["unit_price"],
            discount=r["discount"],header_discount=floors[i],tax=tax,tax_rate=rate))
        total+=taxable+tax
        tax_total+=tax
    return prepared,total,tax_total

def prepare(*,kind,party,items,amount,settlement_account,expense_account,mapping,text,header_discount=0):
    if kind not in {"sale","purchase","receipt","payment","expense"}:
        raise ValueError(tr_lazy("نوع عملیات نامعتبر است"))
    if not settlement_account and (not party or not party.detail):
        raise ValueError(tr_lazy("طرف حساب دارای تفصیلی یا حساب تسویه لازم است"))
    prepared=[]
    tax_total=Decimal(0)
    if kind in {"sale","purchase"}:
        prepared,total,tax_total=invoice_rows(items,header_discount)
    else:
        if money(header_discount): raise ValueError(tr_lazy("تخفیف کل فقط برای فاکتور است"))
        total=money(amount)
    if total <= 0 or total-tax_total <= 0:
        raise ValueError(tr_lazy("مبلغ خالص باید مثبت باشد"))
    detail=None if settlement_account else party.detail
    if kind=="sale":
        counter=settlement_account or mapping["receivable"]
        lines=[line(counter,debit=total,detail=detail,description=text),
               line(mapping["sales"],credit=total-tax_total,description=text)]
        if tax_total: lines.append(line(mapping["output_tax"],credit=tax_total,description=text))
    elif kind=="purchase":
        counter=settlement_account or mapping["payable"]
        lines=[line(mapping["purchases"],debit=total-tax_total,description=text),
               line(counter,credit=total,detail=detail,description=text)]
        if tax_total: lines.append(line(mapping["input_tax"],debit=tax_total,description=text))
    elif kind=="expense":
        if not expense_account: raise ValueError(tr_lazy("حساب هزینه لازم است"))
        counter=settlement_account or mapping["payable"]
        lines=[line(expense_account,debit=total,description=text),
               line(counter,credit=total,detail=detail,description=text)]
    elif kind=="receipt":
        if not settlement_account or not party or not party.detail:
            raise ValueError(tr_lazy("حساب صندوق یا بانک و طرف حساب لازم است"))
        lines=[line(settlement_account,debit=total,description=text),
               line(mapping["receivable"],credit=total,detail=party.detail,description=text)]
    else:
        if not settlement_account or not party or not party.detail:
            raise ValueError(tr_lazy("حساب صندوق یا بانک و طرف حساب لازم است"))
        lines=[line(mapping["payable"],debit=total,detail=party.detail,description=text),
               line(settlement_account,credit=total,description=text)]
    validate_lines(lines)
    return prepared,total,lines

@transaction.atomic
def register_operation(*,kind,branch,year,period,date,actor,party=None,items=(),amount=0,
                       settlement_account=None,expense_account=None,mapping=None,allocations=(),description="",header_discount=0):
    from .models import FiscalYear,FiscalPeriod
    year=FiscalYear.objects.select_for_update().get(pk=year.pk)
    period=FiscalPeriod.objects.select_for_update().get(pk=period.pk)
    check_period(year,period,date)
    if not branch.active: raise ValueError(tr_lazy("شعبه غیرفعال است"))
    number=next_number(kind)
    text=f"{kind} {number:07d}"
    prepared,total,lines=prepare(kind=kind,party=party,items=items,amount=amount,
        settlement_account=settlement_account,expense_account=expense_account,mapping=mapping or {},text=text,header_discount=header_discount)
    doc=FinancialDocument.objects.create(kind=kind,number=number,branch=branch,year=year,
        financial_date=date,party=party,description=description,status="registered",total=total,header_discount=money(header_discount),registered_at=timezone.now())
    InvoiceLine.objects.bulk_create([InvoiceLine(document=doc,**i) for i in prepared])
    journal=register_journal(year=year,period=period,branch=branch,date=date,lines=lines,
                             actor=actor,description=text,source=doc)
    from .settlements import allocate
    for invoice_id,value in allocations:
        allocate(payment_id=doc.pk,invoice_id=invoice_id,amount=value,actor=actor)
    DocumentEvent.objects.create(object_type=kind,object_id=doc.pk,action="registered",
                                 actor_reference=actor,details={"journal_id":journal.pk})
    return doc
