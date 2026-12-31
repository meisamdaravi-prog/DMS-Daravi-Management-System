from identity.access import actor_reference_for_user
from .localization import tr_lazy
from django import forms
from django.shortcuts import render, redirect, get_object_or_404
from .models import Journal, FinancialDocument
from .forms import JournalForm, OperationForm
from .calendar import jalali_text
from .revisions import revise_manual_journal, void_manual_journal, void_operation, revise_operation
from .settlements import allocate

class ReasonForm(forms.Form):
    reason=forms.CharField(label=tr_lazy("علت ابطال"),widget=forms.Textarea)

class AllocationForm(forms.Form):
    invoice=forms.ModelChoiceField(label=tr_lazy("فاکتور"),queryset=FinancialDocument.objects.none())
    amount=forms.DecimalField(label=tr_lazy("مبلغ تخصیص"),min_value=1,decimal_places=0)
    def __init__(self, payment, *args, **kwargs):
        super().__init__(*args,**kwargs)
        kind={"receipt":"sale","payment":"purchase"}.get(payment.kind)
        self.fields["invoice"].queryset=FinancialDocument.objects.filter(kind=kind,party_id=payment.party_id,
            branch_id=payment.branch_id,year_id=payment.year_id,status="registered") if kind else FinancialDocument.objects.none()

def journal_edit(request,pk):
    journal=get_object_or_404(Journal,pk=pk)
    lines=list(journal.lines.order_by("pk"))
    if journal.source_id or journal.correction_of_id or len(lines)!=2 or any(l.detail_id or l.description for l in lines):
        return render(request,"accounting/error.html",{"message":tr_lazy("این سند به فرم ویرایش چندردیفی نیاز دارد")},status=400)
    debit=next((l for l in lines if l.debit),None)
    credit=next((l for l in lines if l.credit),None)
    if not debit or not credit:
        return render(request,"accounting/error.html",{"message":tr_lazy("ساختار سند نامعتبر است")},status=400)
    form=JournalForm(request.POST if request.method=="POST" else None,
        initial={"branch":journal.branch_id,"year":journal.year_id,"period":journal.period_id,
                 "date":jalali_text(journal.financial_date),"description":journal.description,
                 "debit_account":debit.account_id,"credit_account":credit.account_id,"amount":debit.debit})
    if request.method=="POST" and form.is_valid():
        d=form.cleaned_data
        try:
            if d["year"].pk != journal.year_id or d["branch"].pk != journal.branch_id or d["period"].pk != journal.period_id:
                raise ValueError(tr_lazy("تغییر شعبه یا دوره در این فرم مجاز نیست"))
            revise_manual_journal(pk=pk,date=d["date"],description=d["description"],actor=actor_reference_for_user(request.user),
                lines=[dict(account=d["debit_account"],debit=d["amount"],credit=0),
                       dict(account=d["credit_account"],debit=0,credit=d["amount"])])
            return redirect("accounting:journal_detail",pk=pk)
        except ValueError as exc:
            form.add_error(None,str(exc))
    return render(request,"accounting/form.html",{"form":form,"title":tr_lazy("ویرایش سند دستی")})

def document_void(request,kind,pk):
    if kind not in ("journal","sale","purchase","receipt","payment","expense"):
        from django.http import Http404
        raise Http404
    form=ReasonForm(request.POST if request.method=="POST" else None)
    if request.method=="POST" and form.is_valid():
        try:
            if kind=="journal":
                void_manual_journal(pk=pk,actor=actor_reference_for_user(request.user),reason=form.cleaned_data["reason"])
                return redirect("accounting:journal_detail",pk=pk)
            existing=get_object_or_404(FinancialDocument,pk=pk,kind=kind)
            doc=void_operation(pk=existing.pk,actor=actor_reference_for_user(request.user),reason=form.cleaned_data["reason"])
            return redirect("accounting:operation_detail",pk=doc.pk)
        except (ValueError,Journal.DoesNotExist,FinancialDocument.DoesNotExist) as exc:
            form.add_error(None,str(exc))
    return render(request,"accounting/form.html",{"form":form,"title":tr_lazy("ابطال سند")})

def settlement_add(request,pk):
    payment=get_object_or_404(FinancialDocument,pk=pk)
    form=AllocationForm(payment,request.POST if request.method=="POST" else None)
    if request.method=="POST" and form.is_valid():
        try:
            allocate(payment_id=pk,invoice_id=form.cleaned_data["invoice"].pk,
                     amount=form.cleaned_data["amount"],actor=actor_reference_for_user(request.user))
            return redirect("accounting:operation_detail",pk=pk)
        except ValueError as exc:
            form.add_error(None,str(exc))
    return render(request,"accounting/form.html",{"form":form,"title":tr_lazy("تخصیص تسویه")})

def operation_edit(request,pk):
    doc=get_object_or_404(FinancialDocument,pk=pk)
    if doc.kind in ("sale","purchase"):
        return redirect("accounting:invoice_edit",pk=pk)
    journal=doc.journals.filter(correction_of__isnull=True).first()
    items=list(doc.items.select_related("item"))
    if not journal or len(items)>1:
        return render(request,"accounting/error.html",{"message":tr_lazy("ویرایش چندردیفی هنوز در این فرم موجود نیست")},status=400)
    lines=list(journal.lines.order_by("pk"))
    initial={"kind":doc.kind,"branch":doc.branch_id,"year":doc.year_id,"period":journal.period_id,
             "date":jalali_text(doc.financial_date),"party":doc.party_id,"amount":doc.total,"description":doc.description}
    if items:
        i=items[0]
        initial.update(item=i.item_id,quantity=i.quantity,unit_price=i.unit_price,discount=i.discount,tax=i.tax)
    if len(lines)>=2:
        if doc.kind=="sale":
            initial["receivable" if lines[0].detail_id else "settlement_account"]=lines[0].account_id
            initial["sales"]=lines[1].account_id
            if len(lines)>2: initial["output_tax"]=lines[2].account_id
        elif doc.kind=="purchase":
            initial["purchases"]=lines[0].account_id
            initial["payable" if lines[1].detail_id else "settlement_account"]=lines[1].account_id
            if len(lines)>2: initial["input_tax"]=lines[2].account_id
        elif doc.kind=="expense":
            initial["expense_account"]=lines[0].account_id
            initial["payable" if lines[1].detail_id else "settlement_account"]=lines[1].account_id
        elif doc.kind=="receipt":
            initial["settlement_account"]=lines[0].account_id
            initial["receivable"]=lines[1].account_id
        elif doc.kind=="payment":
            initial["payable"]=lines[0].account_id
            initial["settlement_account"]=lines[1].account_id
    form=OperationForm(request.POST if request.method=="POST" else None,initial=initial)
    if request.method=="POST" and form.is_valid():
        d=form.cleaned_data
        try:
            if d["kind"]!=doc.kind or d["branch"].pk!=doc.branch_id or d["year"].pk!=doc.year_id or d["period"].pk!=journal.period_id:
                raise ValueError(tr_lazy("نوع، شعبه، سال و دوره قابل تغییر نیستند"))
            mapping={k:d[k] for k in ("receivable","payable","sales","purchases","input_tax","output_tax") if d.get(k)}
            rows=[]
            if doc.kind in ("sale","purchase"):
                rows=[dict(item=d["item"],quantity=d["quantity"],unit_price=d["unit_price"],
                           discount=d.get("discount") or 0,tax=d.get("tax") or 0)]
            revise_operation(pk=pk,date=d["date"],actor=actor_reference_for_user(request.user),description=d.get("description",""),
                party=d.get("party"),items=rows,amount=d.get("amount") or 0,
                settlement_account=d.get("settlement_account"),expense_account=d.get("expense_account"),mapping=mapping)
            return redirect("accounting:operation_detail",pk=pk)
        except (ValueError,KeyError) as exc:
            form.add_error(None,str(exc))
    return render(request,"accounting/form.html",{"form":form,"title":tr_lazy("ویرایش عملیات مالی")})
