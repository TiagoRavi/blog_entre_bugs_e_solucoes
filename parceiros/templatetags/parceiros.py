from django import template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe

from parceiros.utils import insert_after_paragraph

register = template.Library()

# ======================================================
# IMAGENS RESPONSIVAS
# ======================================================
CLOUDINARY_UPLOAD = "/image/upload/"
SRCSET_WIDTHS = (400, 800, 1200, 1600)


def resize_url(url, width):
    """
    URL do Cloudinary com largura máxima, formato e qualidade automáticos.

    Fora do Cloudinary (ex.: media/ local) devolve a URL sem mudar.
    """
    if "res.cloudinary.com" not in url or CLOUDINARY_UPLOAD not in url:
        return url

    transform = f"c_limit,f_auto,q_auto,w_{width}/"
    return url.replace(CLOUDINARY_UPLOAD, CLOUDINARY_UPLOAD + transform, 1)


@register.simple_tag
def image_srcset(image, width):
    """
    srcset em várias larguras (até a largura original da imagem).

    Vazio fora do Cloudinary: aí o template usa só o src.
    Uso: {% image_srcset banner.image banner.image_width %}
    """
    if not image:
        return ""

    url = image.url

    if "res.cloudinary.com" not in url:
        return ""

    width = width or SRCSET_WIDTHS[-1]
    widths = [w for w in SRCSET_WIDTHS if w < width]

    if width <= SRCSET_WIDTHS[-1]:
        widths.append(width)

    return ", ".join(f"{resize_url(url, w)} {w}w" for w in widths)


@register.simple_tag
def image_url(image, width):
    """URL única já comprimida (src de reserva do <img>)."""
    return resize_url(image.url, width) if image else ""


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
