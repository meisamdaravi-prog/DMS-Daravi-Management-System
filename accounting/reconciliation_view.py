from django.shortcuts import render
from .models import FiscalYear
from .reconciliation import reconcile

def reconciliation_page(request):
    year=FiscalYear.objects.filter(pk=request.GET.get("year")).first() if request.GET.get("year","").isdigit() else None
    return render(request,"accounting/reconciliation.html",{"years":FiscalYear.objects.all(),
        "year":year,"issues":reconcile(year) if year else []})
