from django import template
from django.conf import settings

register = template.Library()


@register.inclusion_tag("includes/ad_slot.html")
def adsense_slot(slot_name, ad_format="auto", layout=""):
    """
    Renderiza um bloco de anúncio do AdSense.

    Só gera HTML se ADSENSE_CLIENT_ID e o ID do bloco
    (ADSENSE_SLOTS[slot_name]) estiverem configurados.

    Uso:
        {% load monetization %}
        {% adsense_slot "post_content" %}
        {% adsense_slot "post_content" ad_format="fluid" layout="in-article" %}
    """
    client_id = settings.ADSENSE_CLIENT_ID
    slot_id = settings.ADSENSE_SLOTS.get(slot_name, "")

    return {
        "enabled": bool(client_id and slot_id),
        "client_id": client_id,
        "slot_id": slot_id,
        "slot_name": slot_name,
        "ad_format": ad_format,
        "layout": layout,
    }
