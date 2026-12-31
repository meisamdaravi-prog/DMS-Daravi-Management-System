from django import template
from accounting.appearance import theme_value
register=template.Library()

@register.simple_tag
def preview_theme():
    return theme_value("local-preview")

@register.simple_tag
def appearance_choices():
    from accounting.models import AppearancePreference
    return AppearancePreference.THEMES

@register.simple_tag
def preview_preferences():
    from accounting.appearance import preferences
    return preferences("local-preview")
