from django import template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from parceiros.utils import insert_after_paragraph

register = template.Library()


@register.inclusion_tag("parceiros/banner.html")
def partner_banner(banners, position):
    """
    Renderiza o banner escolhido para a posição (ou nada).

    Uso: {% load parceiros %}{% partner_banner banners "top" %}
    """
    return {"banner": (banners or {}).get(position), "position": position}


@register.filter
def with_partner_banner(html, banners):
    """
    Insere o banner "content" no meio do artigo.

    Uso: {{ post.content|prepare_content|with_partner_banner:banners }}
    """
    banner = (banners or {}).get("content")

    if not banner:
        return html

    snippet = render_to_string(
        "parceiros/banner.html", {"banner": banner, "position": "content"}
    )
    return mark_safe(insert_after_paragraph(str(html), snippet))
