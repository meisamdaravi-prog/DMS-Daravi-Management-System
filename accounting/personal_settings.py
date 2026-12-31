from .localization import tr_lazy
"""Preferences indexed by the actor reference supplied by the application."""
from django.db import transaction
from .models import EditingPreference, DocumentEvent
from .appearance import preferences

DEFAULT_EDIT_DAYS = 3

def edit_days_for(actor_reference):
    value = EditingPreference.objects.filter(actor_reference=actor_reference).values_list("days",flat=True).first()
    return DEFAULT_EDIT_DAYS if value is None else value

@transaction.atomic
def set_edit_days(actor_reference, days, changed_by):
    if not isinstance(actor_reference,str) or not actor_reference.strip() or len(actor_reference)>120:
        raise ValueError(tr_lazy("شناسه معتبر لازم است"))
    if type(days) is not int or not 0 <= days <= 45:
        raise ValueError(tr_lazy("مهلت باید بین صفر و ۴۵ روز باشد"))
    obj, _ = EditingPreference.objects.get_or_create(actor_reference=actor_reference)
    obj = EditingPreference.objects.select_for_update().get(pk=obj.pk)
    old = obj.days
    obj.days = days
    obj.save(update_fields=["days"])
    DocumentEvent.objects.create(object_type="editing_preference",object_id=obj.pk,
        action="updated",actor_reference=changed_by,details={"actor":actor_reference,"before":old,"after":days})
    return obj
