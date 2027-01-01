from identity.access import actor_reference_for_user
from django.shortcuts import render,redirect,get_object_or_404
from .models import FiscalYear,FiscalPeriod
from .period_closing import close_year,close_period

def close(request,kind,pk):
    if kind not in ("year","period"):
        from django.http import Http404
        raise Http404
    obj=get_object_or_404(FiscalYear if kind=="year" else FiscalPeriod,pk=pk)
    error=None
    if request.method=="POST":
        try:
            (close_year if kind=="year" else close_period)(pk,actor_reference_for_user(request.user))
            return redirect("accounting:catalog_list",key=kind)
        except ValueError as exc:
            error=str(exc)
    return render(request,"accounting/close.html",{"object":obj,"error":error})
