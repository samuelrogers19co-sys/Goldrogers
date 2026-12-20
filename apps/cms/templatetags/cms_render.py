from django import template
from apps.cms.models import MenuItem

register = template.Library()


@register.filter
def menu_url(item, whatsapp_number="254708207599"):
    if isinstance(item, MenuItem):
        return item.get_url(whatsapp_number)
    if isinstance(item, dict):
        return item.get("url", "#")
    return "#"
