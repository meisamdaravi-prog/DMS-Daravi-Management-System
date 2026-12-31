from .localization import tr_lazy
from django.shortcuts import get_object_or_404, render
from django.db.models import Sum
from .models import Journal, FinancialDocument

def journal_print(request,pk):
    journal=get_object_or_404(Journal.objects.select_related("branch__company","year","source"),pk=pk)
    lines=journal.lines.select_related("account","detail")
    totals=lines.aggregate(debit=Sum("debit"),credit=Sum("credit"))
    return render(request,"accounting/print.html",{"journal":journal,"lines":lines,"totals":totals,
                  "branch":journal.branch,"company":journal.branch.company,"year":journal.year,
                  "date":journal.financial_date,"title":tr_lazy("سند حسابداری")})

def operation_print(request,pk):
    doc=get_object_or_404(FinancialDocument.objects.select_related("branch__company","year","party"),pk=pk)
    return render(request,"accounting/print.html",{"doc":doc,"items":doc.items.select_related("item"),
                  "journals":doc.journals.all(),"branch":doc.branch,"company":doc.branch.company,
                  "year":doc.year,"date":doc.financial_date,"title":tr_lazy("برگه عملیات مالی")})
