from django import template
from accounting.localization import tr
register = template.Library()

@register.simple_tag
def dms_tr(text):
    return tr(text)
