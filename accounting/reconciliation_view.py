from django.shortcuts import render
from .models import FiscalYear
from .reconciliation import reconcile
from identity.access import request_active_branch

def reconciliation_page(request):
    year=FiscalYear.objects.filter(pk=request.GET.get("year")).first() if request.GET.get("year","").isdigit() else None
    branch=request_active_branch(request)
    return render(request,"accounting/reconciliation.html",{"years":FiscalYear.objects.all(),
        "year":year,"issues":reconcile(year, branch=branch) if year else []})
