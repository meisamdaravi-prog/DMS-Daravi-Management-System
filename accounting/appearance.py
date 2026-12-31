from .localization import tr_lazy
from django import forms
from django.shortcuts import redirect,render
from .models import AppearancePreference

def preferences(actor_reference):
    obj=AppearancePreference.objects.filter(actor_reference=actor_reference).first()
    return obj or AppearancePreference(actor_reference=actor_reference)

def theme_value(actor_reference):
    return preferences(actor_reference).theme

class AppearanceForm(forms.Form):
    theme=forms.ChoiceField(label=tr_lazy("تم"),choices=AppearancePreference.THEMES)
    font_size=forms.ChoiceField(label=tr_lazy("اندازه فونت"),choices=AppearancePreference._meta.get_field("font_size").choices)
    density=forms.ChoiceField(label=tr_lazy("تراکم جدول"),choices=AppearancePreference._meta.get_field("density").choices)

def save_preferences(actor_reference, data):
    if not isinstance(actor_reference,str) or not actor_reference.strip() or len(actor_reference)>120:
        raise ValueError(tr_lazy("شناسه معتبر لازم است"))
    form=AppearanceForm(data)
    if not form.is_valid():
        raise ValueError(form.errors.as_text())
    obj,_=AppearancePreference.objects.update_or_create(actor_reference=actor_reference,defaults=form.cleaned_data)
    return obj
def actor_reference_for_request(request):
    user=getattr(request,"user",None)
    if user is not None and getattr(user,"is_authenticated",False):
        return f"user:{user.pk}"
    return "local-preview"

def save_appearance(request):
    if request.method=="POST":
        data=request.POST.copy()
        data.setdefault("font_size","normal")
        data.setdefault("density","normal")
        form=AppearanceForm(data)
        if form.is_valid():
            save_preferences(actor_reference_for_request(request),form.cleaned_data)
        else:
            return render(request,"accounting/appearance.html",{"form":form},status=400)
    return redirect("accounting:dashboard")

def appearance_page(request):
    actor_reference=actor_reference_for_request(request)
    obj=preferences(actor_reference)
    form=AppearanceForm(initial={"theme":obj.theme,"font_size":obj.font_size,"density":obj.density})
    from .personal_settings import edit_days_for
    return render(request,"accounting/appearance.html",{"form":form,"edit_days":edit_days_for(actor_reference)})
