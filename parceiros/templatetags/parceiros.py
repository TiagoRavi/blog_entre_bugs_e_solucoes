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


@register.inclusion_tag("parceiros/carousel.html")
def partner_carousel(slides, placement="banner_top", extra_class=""):
    """
    Carrossel de ofertas (banners "Topo / carrossel").

    Com uma oferta fica parado; com várias, elas passam sozinhas.
    `placement` identifica a página no GA4 (link_placement).

    Uso: {% load parceiros %}{% partner_carousel banners.top %}
         {% partner_carousel vitrine "vitrine_home" "container" %}
    """
    slides = list(slides or [])

    return {
        "slides": slides,
        "placement": placement,
        "extra_class": extra_class,
        # Proporção de celular (8:5) só se todas as ofertas tiverem a imagem.
        "all_mobile": bool(slides) and all(b.image_mobile for b in slides),
    }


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
