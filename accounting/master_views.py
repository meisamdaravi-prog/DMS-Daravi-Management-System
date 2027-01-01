from identity.access import actor_reference_for_user
from .localization import tr_lazy
from django.db import transaction
from django import forms
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.shortcuts import render, redirect, get_object_or_404
from .calendar import JalaliDateField, jalali_text
from .models import Company, Branch, FiscalYear, FiscalPeriod, Account, Detail, Party, Unit, Item, DocumentEvent

CATALOG = {
    "company":(Company,tr_lazy("شرکت"),["name","address"]),
    "branch":(Branch,tr_lazy("شعبه"),["company","code","name","active"]),
    "year":(FiscalYear,tr_lazy("سال مالی"),["name","starts_on","ends_on"]),
    "period":(FiscalPeriod,"دوره مالی",["year","name","starts_on","ends_on"]),
    "account":(Account,tr_lazy("حساب"),["code","name","level","parent","category","is_treasury","active"]),
    "detail":(Detail,tr_lazy("تفصیلی"),["name","accounts","active"]),
    "party":(Party,tr_lazy("طرف حساب"),["code","name","active"]),
    "unit":(Unit,tr_lazy("واحد"),["name","active"]),
    "item":(Item,tr_lazy("کالا و خدمت"),["code","name","unit","active"]),
}
LABELS = {"name":tr_lazy("نام"),"code":tr_lazy("کد"),"address":tr_lazy("نشانی"),"company":tr_lazy("شرکت"),"active":tr_lazy("فعال"),
          "year":tr_lazy("سال مالی"),"starts_on":tr_lazy("تاریخ شروع"),"ends_on":tr_lazy("تاریخ پایان"),"closed":tr_lazy("بسته"),
          "is_treasury":tr_lazy("حساب صندوق یا بانک"),"level":tr_lazy("سطح"),"parent":tr_lazy("حساب والد"),"category":tr_lazy("طبقه مالی"),"accounts":tr_lazy("حساب‌های مرتبط"),
          "detail":tr_lazy("تفصیلی"),"unit":tr_lazy("واحد"),"branch":tr_lazy("شعبه")}

def model_form(key):
    model, _, fields = CATALOG[key]
    class MasterForm(forms.ModelForm):
        class Meta:
            model = CATALOG[key][0]
            fields = CATALOG[key][2]
            labels = LABELS
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            for name in ("starts_on","ends_on"):
                if name in self.fields:
                    self.fields[name] = JalaliDateField(label=LABELS[name],
                        initial=jalali_text(getattr(self.instance,name,None)))
        def clean(self):
            data = super().clean()
            start, end = data.get("starts_on"), data.get("ends_on")
            if start and end and start > end:
                raise forms.ValidationError(tr_lazy("پایان باید پس از شروع باشد."))
            if key == "year" and start and end:
                overlaps = FiscalYear.objects.filter(starts_on__lte=end, ends_on__gte=start).exclude(pk=self.instance.pk)
                if overlaps.exists():
                    raise forms.ValidationError(tr_lazy("سال مالی با سال دیگری هم‌پوشانی دارد."))
            if key == "period" and start and end and data.get("year"):
                year = data["year"]
                if start < year.starts_on or end > year.ends_on:
                    raise forms.ValidationError(tr_lazy("دوره باید در محدوده سال مالی باشد."))
                if FiscalPeriod.objects.filter(year=year,starts_on__lte=end,ends_on__gte=start).exclude(pk=self.instance.pk).exists():
                    raise forms.ValidationError(tr_lazy("دوره‌ها نباید هم‌پوشانی داشته باشند."))
            if key == "company" and not self.instance.pk and Company.objects.exists():
                raise forms.ValidationError(tr_lazy("این سامانه برای یک شرکت تعریف شده است."))
            if key == "year" and data.get("closed") and self.instance.pk:
                from .models import Journal
                if Journal.objects.filter(year=self.instance).exclude(status__in=["final","void"]).exists():
                    raise forms.ValidationError(tr_lazy("پیش از بستن سال، همه اسناد باید قطعی یا باطل شوند."))
            if key == "period" and data.get("closed") and self.instance.pk:
                from .models import Journal
                if Journal.objects.filter(period=self.instance).exclude(status__in=["final","void"]).exists():
                    raise forms.ValidationError(tr_lazy("پیش از بستن دوره، همه اسناد باید قطعی یا باطل شوند."))
            from .chart_rules import validate_account_change, validate_detail_change
            if key == "account":
                validate_account_change(self.instance, data)
            if key == "detail":
                validate_detail_change(self.instance, data)
            if key == "item" and data.get("unit") and not data["unit"].active:
                raise forms.ValidationError(tr_lazy("واحد غیرفعال برای ثبت کالای جدید قابل انتخاب نیست."))
            if key == "party" and self.instance.pk and data.get("active"):
                if self.instance.detail_id and not self.instance.detail.active:
                    raise forms.ValidationError(tr_lazy("تفصیلی طرف حساب غیرفعال است."))
            return data
    return MasterForm

def catalog_home(request):
    return render(request,"accounting/catalog.html",{"catalog": [(k,v[1]) for k,v in CATALOG.items()]})

def catalog_list(request, key):
    if key not in CATALOG:
        from django.http import Http404
        raise Http404
    if key == "account":
        from .chart_rules import chart_tree
        query = request.GET.get("q","").strip()
        return render(request,"accounting/chart_tree.html",{"nodes":chart_tree(query),"query":query})
    model, title, _ = CATALOG[key]
    return render(request,"accounting/catalog_list.html",{"rows":model.objects.order_by("pk"),
                    "title":title,"key":key})

@transaction.atomic
def catalog_edit(request, key, pk=None):
    if key not in CATALOG:
        from django.http import Http404
        raise Http404
    model, title, _ = CATALOG[key]
    queryset = model.objects.select_for_update() if request.method == "POST" else model.objects
    instance = get_object_or_404(queryset,pk=pk) if pk else None
    from .chart_rules import account_snapshot, detail_snapshot
    snapshot = account_snapshot if key == "account" else detail_snapshot if key == "detail" else None
    before = snapshot(instance) if snapshot and instance else None
    if instance and ((key == "year" and instance.closed) or (key == "period" and instance.year.closed)):
        return render(request,"accounting/error.html",{"message":tr_lazy("سال مالی بسته است")},status=400)
    form = model_form(key)(request.POST if request.method == "POST" else None, instance=instance)
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        DocumentEvent.objects.create(object_type=key,object_id=obj.pk,action="master_saved",actor_reference=actor_reference_for_user(request.user),
            details={"before":before,"after":snapshot(obj)} if snapshot else {})
        return redirect("accounting:catalog_list",key=key)
    return render(request,"accounting/form.html",{"form":form,"title":title})
