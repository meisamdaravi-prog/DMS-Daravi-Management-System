from .localization import tr_lazy
from django.shortcuts import render
from .models import Company,Branch,FiscalYear,Account,PostingDefaults

def setup_checklist(request):
    company=Company.objects.first()
    steps=[
      (tr_lazy("تعریف شرکت"),bool(company),"accounting:catalog_list","company"),
      (tr_lazy("تعریف شعبه"),Branch.objects.filter(company=company,active=True).exists() if company else False,"accounting:catalog_list","branch"),
      (tr_lazy("تعریف سال مالی"),FiscalYear.objects.filter(closed=False).exists(),"accounting:catalog_list","year"),
      (tr_lazy("تعریف کدینگ"),Account.objects.filter(level=3,active=True).exists(),"accounting:catalog_list","account"),
      (tr_lazy("حساب‌های پیش‌فرض"),PostingDefaults.objects.filter(company=company,receivable__isnull=False,
       payable__isnull=False,sales__isnull=False,purchases__isnull=False).exists() if company else False,
       "accounting:posting_settings",None)]
    return render(request,"accounting/setup.html",{"steps":steps,"complete":sum(bool(s[1]) for s in steps)})
