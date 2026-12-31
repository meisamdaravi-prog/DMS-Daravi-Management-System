from identity.access import actor_reference_for_user
from .localization import tr_lazy
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from django.http import Http404
from .master_views import CATALOG
from .models import Account, FiscalYear, FiscalPeriod, Journal, FinancialDocument, DocumentEvent

@transaction.atomic
def delete_unused(key,pk,actor_reference=None):
    if actor_reference is None:
        from django.conf import settings
        if getattr(settings, "DMS_ENFORCE_ACCESS_CONTROL", True):
            raise ValueError("An authenticated actor reference is required.")
        actor_reference = "local-preview"
    if key not in CATALOG: raise Http404
    model,_,_=CATALOG[key]
    obj=model.objects.select_for_update().get(pk=pk)
    if key=="year":
        if obj.closed or Journal.objects.filter(year=obj).exists() or FinancialDocument.objects.filter(year=obj).exists():
            raise ValueError(tr_lazy("سال دارای سابقه قابل حذف نیست"))
        FiscalPeriod.objects.filter(year=obj).delete()
    if key=="period" and obj.year.closed:
        raise ValueError(tr_lazy("سال مالی بسته است"))
    if isinstance(obj,Account):
        from .chart_rules import account_delete_reasons
        reasons = account_delete_reasons(obj)
        if reasons:
            raise ValueError("حذف به دلیل " + "، ".join(map(str,reasons)) + " مجاز نیست.")
    if key=="detail":
        from .models import JournalLine
        if JournalLine.objects.filter(detail=obj).exists():
            raise ValueError(tr_lazy("تفصیلی دارای سابقه قابل حذف نیست."))
    label=str(obj)
    obj.delete()
    DocumentEvent.objects.create(object_type=key,object_id=pk,action="master_deleted",
                                 actor_reference=actor_reference,details={"name":label})

def confirm_delete(request,key,pk):
    if key not in CATALOG: raise Http404
    model,title,_=CATALOG[key]
    obj=get_object_or_404(model,pk=pk)
    error=None
    if request.method=="POST":
        try:
            delete_unused(key,pk,actor_reference_for_user(request.user))
            return redirect("accounting:catalog_list",key=key)
        except (ProtectedError,ValueError) as exc:
            error=str(exc)
    return render(request,"accounting/delete.html",{"object":obj,"title":title,"error":error})
