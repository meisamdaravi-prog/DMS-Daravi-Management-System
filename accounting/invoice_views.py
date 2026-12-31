from .localization import tr_lazy
from django import forms
from django.forms import formset_factory
from django.shortcuts import render, redirect, get_object_or_404
from .calendar import JalaliDateField, jalali_text
from .models import Branch,FiscalYear,FiscalPeriod,Party,Item,Account,FinancialDocument
from .operations import register_operation,invoice_rows
from .revisions import revise_operation
from identity.access import request_active_branch, actor_reference_for_user

class InvoiceHeader(forms.Form):
    kind=forms.ChoiceField(label=tr_lazy("نوع فاکتور"),choices=[("sale",tr_lazy("فروش")),("purchase",tr_lazy("خرید"))])
    branch=forms.ModelChoiceField(label=tr_lazy("شعبه"),queryset=Branch.objects.filter(active=True))
    year=forms.ModelChoiceField(label=tr_lazy("سال مالی"),queryset=FiscalYear.objects.filter(closed=False))
    period=forms.ModelChoiceField(label=tr_lazy("دوره"),queryset=FiscalPeriod.objects.filter(closed=False))
    date=JalaliDateField(label=tr_lazy("تاریخ مالی"))
    party=forms.ModelChoiceField(label=tr_lazy("طرف حساب"),queryset=Party.objects.filter(active=True),required=False)
    header_discount=forms.DecimalField(label=tr_lazy("تخفیف کل به ریال"),min_value=0,decimal_places=0,initial=0,required=False)
    description=forms.CharField(label=tr_lazy("شرح"),required=False)
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for key,label in [("receivable",tr_lazy("دریافتنی")),("payable",tr_lazy("پرداختنی")),("sales",tr_lazy("فروش")),
                          ("purchases",tr_lazy("خرید")),("input_tax",tr_lazy("مالیات خرید")),("output_tax",tr_lazy("مالیات فروش")),
                          ("settlement_account",tr_lazy("حساب تسویه نقدی"))]:
            self.fields[key]=forms.ModelChoiceField(label=label,queryset=Account.objects.filter(level=3,active=True),required=False)
        from .posting_defaults import defaults_for
        for key,account in defaults_for().items():
            if key in self.fields: self.initial.setdefault(key,account.pk)
    def clean(self):
        d=super().clean()
        kind=d.get("kind")
        required=["sales" if kind=="sale" else "purchases"]
        if not d.get("settlement_account"):
            required.extend(["party","receivable" if kind=="sale" else "payable"])
        for k in required:
            if not d.get(k): self.add_error(k,tr_lazy("این فیلد لازم است."))
        if d.get("year") and d.get("period") and d["period"].year_id!=d["year"].pk:
            self.add_error("period",tr_lazy("دوره متعلق به سال انتخابی نیست."))
        return d

class InvoiceItem(forms.Form):
    item=forms.ModelChoiceField(label=tr_lazy("کالا"),queryset=Item.objects.filter(active=True))
    quantity=forms.DecimalField(label=tr_lazy("تعداد"),min_value=0.0001,decimal_places=4)
    unit_price=forms.DecimalField(label=tr_lazy("قیمت واحد"),min_value=0,decimal_places=0)
    discount=forms.DecimalField(label=tr_lazy("تخفیف ردیف"),min_value=0,decimal_places=0,required=False)
    tax_rate=forms.DecimalField(label=tr_lazy("نرخ مالیات درصد"),min_value=0,max_value=100,decimal_places=3,required=False)
    tax_amount=forms.DecimalField(label=tr_lazy("مالیات مبلغی در صورت نبود نرخ"),min_value=0,decimal_places=0,required=False)

InvoiceItems=formset_factory(InvoiceItem,extra=1,min_num=1,validate_min=True,can_delete=True,max_num=200,validate_max=True)

def invoice_compose(request,pk=None):
    doc=get_object_or_404(FinancialDocument,pk=pk,kind__in=["sale","purchase"]) if pk else None
    initial={}
    initial_rows=[]
    journal=None
    if doc:
        journal=doc.journals.filter(correction_of__isnull=True).first()
        if not journal or journal.status!="registered":
            return render(request,"accounting/error.html",{"message":tr_lazy("فاکتور قابل ویرایش نیست")},status=400)
        initial=dict(kind=doc.kind,branch=doc.branch_id,year=doc.year_id,period=journal.period_id,
                     date=jalali_text(doc.financial_date),party=doc.party_id,
                     header_discount=doc.header_discount,description=doc.description)
        initial_rows=[dict(item=l.item_id,quantity=l.quantity,unit_price=l.unit_price,discount=l.discount,
                           tax_rate=l.tax_rate,tax_amount=l.tax if l.tax_rate is None else None) for l in doc.items.all()]
        lines=list(journal.lines.order_by("pk"))
        if len(lines)>=2:
            if doc.kind=="sale":
                initial["receivable" if lines[0].detail_id else "settlement_account"]=lines[0].account_id
                initial["sales"]=lines[1].account_id
                if len(lines)>2: initial["output_tax"]=lines[2].account_id
            else:
                initial["purchases"]=lines[0].account_id
                initial["payable" if lines[1].detail_id else "settlement_account"]=lines[1].account_id
                if len(lines)>2: initial["input_tax"]=lines[2].account_id
    bound=request.method=="POST"
    header=InvoiceHeader(request.POST if bound else None,initial=initial)
    branch=request_active_branch(request)
    if branch is not None:
        header.fields["branch"].queryset=Branch.objects.filter(pk=branch.pk)
    rows=InvoiceItems(request.POST if bound else None,initial=initial_rows,prefix="items")
    preview=None
    if bound and header.is_valid() and rows.is_valid():
        h=header.cleaned_data
        items=[dict(item=r["item"],quantity=r["quantity"],unit_price=r["unit_price"],
                    discount=r.get("discount") or 0,tax_rate=r.get("tax_rate"),
                    tax=r.get("tax_amount") or 0) for r in rows.cleaned_data if r and not r.get("DELETE")]
        try:
            calculated,total,tax=invoice_rows(items,h.get("header_discount") or 0)
            preview=dict(total=total,tax=tax)
            mapping={k:h[k] for k in ("receivable","payable","sales","purchases","input_tax","output_tax") if h.get(k)}
            tax_key="output_tax" if h["kind"]=="sale" else "input_tax"
            if tax and tax_key not in mapping: raise ValueError(tr_lazy("حساب مالیات لازم است"))
            if request.POST.get("action")!="save":
                return render(request,"accounting/invoice_compose.html",locals())
            if doc:
                if h["kind"]!=doc.kind or h["branch"].pk!=doc.branch_id or h["year"].pk!=doc.year_id or h["period"].pk!=journal.period_id:
                    raise ValueError(tr_lazy("نوع، شعبه و دوره قابل تغییر نیستند"))
                result=revise_operation(pk=doc.pk,date=h["date"],actor=actor_reference_for_user(request.user),
                    description=h.get("description",""),party=h.get("party"),items=items,mapping=mapping,
                    settlement_account=h.get("settlement_account"),header_discount=h.get("header_discount") or 0)
            else:
                result=register_operation(kind=h["kind"],branch=h["branch"],year=h["year"],period=h["period"],
                    date=h["date"],actor=actor_reference_for_user(request.user),party=h.get("party"),items=items,mapping=mapping,
                    settlement_account=h.get("settlement_account"),header_discount=h.get("header_discount") or 0,
                    description=h.get("description",""))
            return redirect("accounting:operation_detail",pk=result.pk)
        except (ValueError,KeyError) as exc:
            header.add_error(None,str(exc))
    return render(request,"accounting/invoice_compose.html",{"header":header,"rows":rows,"preview":preview,"doc":doc})
