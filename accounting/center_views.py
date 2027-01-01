from .localization import tr_lazy
from django import forms
from django.shortcuts import render
from django.core.paginator import Paginator
from .calendar import JalaliDateField
from .models import FiscalYear, Branch, Account, Detail
from .report_center import run_report
from identity.access import request_active_branch

MODES=[("trial",tr_lazy("تراز آزمایشی")),("journal",tr_lazy("دفتر روزنامه")),("ledger",tr_lazy("گردش کل، معین و تفصیلی")),
       ("party",tr_lazy("مانده طرف حساب")),("treasury",tr_lazy("گردش صندوق و بانک")),("pending",tr_lazy("اسناد در انتظار تأیید")),
       ("sale",tr_lazy("فروش")),("purchase",tr_lazy("خرید")),("receipt",tr_lazy("دریافت")),("payment",tr_lazy("پرداخت")),("expense",tr_lazy("هزینه"))]

class CenterForm(forms.Form):
    mode=forms.ChoiceField(label=tr_lazy("گزارش"),choices=MODES)
    year=forms.ModelChoiceField(label=tr_lazy("سال مالی"),queryset=FiscalYear.objects.all())
    branch=forms.ModelChoiceField(label=tr_lazy("شعبه"),queryset=Branch.objects.all(),required=False)
    account=forms.ModelChoiceField(label=tr_lazy("حساب"),queryset=Account.objects.all(),required=False)
    detail=forms.ModelChoiceField(label=tr_lazy("تفصیلی"),queryset=Detail.objects.all(),required=False)
    start=JalaliDateField(label=tr_lazy("از تاریخ"),required=False)
    end=JalaliDateField(label=tr_lazy("تا تاریخ"),required=False)
    def clean(self):
        d=super().clean()
        if d.get("start") and d.get("end") and d["start"]>d["end"]:
            raise forms.ValidationError(tr_lazy("بازه تاریخ نامعتبر است"))
        return d

def center(request):
    form=CenterForm(request.GET or None)
    branch=request_active_branch(request)
    if branch is not None:
        form.fields["branch"].queryset=Branch.objects.filter(pk=branch.pk)
    columns,rows=[],[]
    if form.is_valid():
        try:
            data=form.cleaned_data
            if branch is not None:
                data["branch"]=branch
            columns,rows=run_report(**data)
        except ValueError as exc:
            form.add_error(None,str(exc))
    page=Paginator(rows,100).get_page(request.GET.get("page"))
    query=request.GET.copy()
    query.pop("page",None)
    return render(request,"accounting/center.html",{"form":form,"columns":columns,
                  "page":page,"query":query.urlencode()})
