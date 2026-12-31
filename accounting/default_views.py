from identity.access import actor_reference_for_user
from .localization import tr_lazy
from django import forms
from django.shortcuts import render,redirect
from .models import Company,Account,PostingDefaults,DocumentEvent
from .chart_template import install_chart, GROUPS, GENERALS, SUBS

FIELDS=["receivable","payable","sales","purchases","input_tax","output_tax","expense"]
LABELS={"receivable":tr_lazy("دریافتنی"),"payable":tr_lazy("پرداختنی"),"sales":tr_lazy("درآمد فروش"),"purchases":tr_lazy("خرید"),
        "input_tax":tr_lazy("مالیات خرید"),"output_tax":tr_lazy("مالیات فروش"),"expense":tr_lazy("هزینه")}

class DefaultsForm(forms.ModelForm):
    class Meta:
        model=PostingDefaults
        fields=FIELDS
        labels=LABELS
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        for key in FIELDS:
            self.fields[key].queryset=Account.objects.filter(level=3,active=True)

def posting_settings(request):
    company=Company.objects.first()
    if not company:
        return render(request,"accounting/error.html",{"message":tr_lazy("ابتدا شرکت را تعریف کنید")},status=400)
    config=PostingDefaults.objects.filter(company=company).first()
    form=DefaultsForm(request.POST if request.method=="POST" else None,instance=config)
    if request.method=="POST" and form.is_valid():
        defaults=form.save(commit=False)
        defaults.company=company
        defaults.save()
        form.save_m2m()
        DocumentEvent.objects.create(object_type="posting_defaults",object_id=defaults.pk,
            action="created" if config is None else "updated",
            actor_reference=actor_reference_for_user(request.user))
        return redirect("accounting:posting_settings")
    return render(request,"accounting/form.html",{"form":form,"title":tr_lazy("حساب‌های پیش‌فرض عملیات")})

def chart_install(request):
    error=None
    if request.method=="POST":
        try:
            install_chart()
            return redirect("accounting:catalog_list",key="account")
        except ValueError as exc:
            error=str(exc)
    tree=[]
    for code,name,category in GROUPS:
        children=[]
        for general,title,parent in GENERALS:
            if parent == code:
                children.append({"code":general,"name":title,"subs":[
                    {"code":c,"name":n} for c,n,p,_,_ in SUBS if p==general]})
        tree.append({"code":code,"name":name,"children":children})
    return render(request,"accounting/chart_install.html",{"error":error,"tree":tree})
