from .localization import tr_lazy
from django import forms
from django.forms import formset_factory
from django.shortcuts import render, redirect, get_object_or_404
from .calendar import JalaliDateField, jalali_text
from .models import Account, Detail, Branch, FiscalYear, FiscalPeriod, Journal
from .services import register_journal
from identity.access import request_active_branch, actor_reference_for_user
from .revisions import revise_manual_journal

class HeaderForm(forms.Form):
    branch=forms.ModelChoiceField(label=tr_lazy("شعبه"),queryset=Branch.objects.filter(active=True))
    year=forms.ModelChoiceField(label=tr_lazy("سال مالی"),queryset=FiscalYear.objects.filter(closed=False))
    period=forms.ModelChoiceField(label=tr_lazy("دوره"),queryset=FiscalPeriod.objects.filter(closed=False))
    date=JalaliDateField(label=tr_lazy("تاریخ مالی"))
    description=forms.CharField(label=tr_lazy("شرح سند"),required=False)

class LineForm(forms.Form):
    account=forms.ModelChoiceField(label=tr_lazy("حساب معین"),queryset=Account.objects.filter(level=3,active=True))
    detail=forms.ModelChoiceField(label=tr_lazy("تفصیلی"),queryset=Detail.objects.filter(active=True),required=False)
    debit=forms.DecimalField(label=tr_lazy("بدهکار"),min_value=0,decimal_places=0,required=False)
    credit=forms.DecimalField(label=tr_lazy("بستانکار"),min_value=0,decimal_places=0,required=False)
    description=forms.CharField(label=tr_lazy("شرح ردیف"),required=False)

LinesFormSet=formset_factory(LineForm,extra=2,min_num=2,validate_min=True,can_delete=True,max_num=200,validate_max=True)

def compose(request,pk=None,opening=False):
    journal=get_object_or_404(Journal,pk=pk) if pk else None
    if journal and (journal.source_id or journal.correction_of_id or journal.status!="registered"):
        return render(request,"accounting/error.html",{"message":tr_lazy("سند در این فرم قابل ویرایش نیست")},status=400)
    initial={}
    line_initial=[]
    if journal:
        initial=dict(branch=journal.branch_id,year=journal.year_id,period=journal.period_id,
                     date=jalali_text(journal.financial_date),description=journal.description)
        line_initial=[dict(account=l.account_id,detail=l.detail_id,debit=l.debit,credit=l.credit,
                           description=l.description) for l in journal.lines.order_by("pk")]
    bound=request.method=="POST"
    header=HeaderForm(request.POST if bound else None,initial=initial)
    branch=request_active_branch(request)
    if branch is not None:
        header.fields["branch"].queryset=Branch.objects.filter(pk=branch.pk)
    lines=LinesFormSet(request.POST if bound else None,initial=line_initial,prefix="lines")
    if bound and header.is_valid() and lines.is_valid():
        h=header.cleaned_data
        rows=[dict(account=r["account"],detail=r.get("detail"),debit=r.get("debit") or 0,
                   credit=r.get("credit") or 0,description=r.get("description",""))
              for r in lines.cleaned_data if r and not r.get("DELETE")]
        try:
            if journal:
                if h["branch"].pk!=journal.branch_id or h["year"].pk!=journal.year_id or h["period"].pk!=journal.period_id:
                    raise ValueError(tr_lazy("شعبه و دوره سند قابل تغییر نیستند"))
                result=revise_manual_journal(pk=journal.pk,date=h["date"],lines=rows,
                    description=h["description"],actor=actor_reference_for_user(request.user))
            elif opening:
                from .period_closing import register_opening
                if h["date"]!=h["year"].starts_on:
                    raise ValueError(tr_lazy("تاریخ افتتاحیه باید آغاز سال مالی باشد"))
                result=register_opening(year=h["year"],period=h["period"],branch=h["branch"],
                    lines=rows,description=h["description"] or tr_lazy("سند افتتاحیه"),actor=actor_reference_for_user(request.user))
            else:
                result=register_journal(year=h["year"],period=h["period"],branch=h["branch"],
                    date=h["date"],lines=rows,description=h["description"],actor=actor_reference_for_user(request.user))
            return redirect("accounting:journal_detail",pk=result.pk)
        except ValueError as exc:
            header.add_error(None,str(exc))
    return render(request,"accounting/compose.html",{"header":header,"lines":lines,"journal":journal,"opening":opening})
