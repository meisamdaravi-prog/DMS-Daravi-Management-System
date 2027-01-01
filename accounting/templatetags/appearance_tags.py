from django import template
from accounting.appearance import actor_reference_for_request, theme_value

register=template.Library()

@register.simple_tag(takes_context=True)
def preview_theme(context):
    request=context.get("request")
    return theme_value(actor_reference_for_request(request)) if request else theme_value("local-preview")

@register.simple_tag
def appearance_choices():
    from accounting.models import AppearancePreference
    return AppearancePreference.THEMES

@register.simple_tag(takes_context=True)
def preview_preferences(context):
    from accounting.appearance import preferences
    request=context.get("request")
    return preferences(actor_reference_for_request(request)) if request else preferences("local-preview")
