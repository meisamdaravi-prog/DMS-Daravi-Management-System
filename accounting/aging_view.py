from .localization import tr_lazy
from django import forms
from django.shortcuts import render
from .models import FiscalYear,Branch,Party
from .calendar import JalaliDateField
from .aging import invoice_balances

class BalanceFilter(forms.Form):
    year=forms.ModelChoiceField(label=tr_lazy("سال مالی"),queryset=FiscalYear.objects.all())
    branch=forms.ModelChoiceField(label=tr_lazy("شعبه"),queryset=Branch.objects.all(),required=False)
    party=forms.ModelChoiceField(label=tr_lazy("طرف حساب"),queryset=Party.objects.all(),required=False)
    as_of=JalaliDateField(label=tr_lazy("تا تاریخ"),required=False)

def balances_page(request):
    form=BalanceFilter(request.GET or None)
    rows=invoice_balances(**form.cleaned_data) if form.is_valid() else []
    return render(request,"accounting/aging.html",{"form":form,"rows":rows})
