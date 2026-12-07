from django import template

register = template.Library()


def _build(resource, width, height, crop):
    """
    URL do Cloudinary no tamanho pedido.

    crop="fill": preenche e corta o excesso (bom para foto).
    crop="pad": encaixa a imagem inteira e completa o espaço com a cor
    da borda dela (bom para arte com texto, que não pode ser cortada).
    """
    options = {
        "width": width,
        "height": height,
        "crop": crop,
        "quality": "auto",
        "fetch_format": "auto",
        "secure": True,
    }

    if crop == "pad":
        options["background"] = "auto"
    else:
        options["gravity"] = "auto"

    return resource.build_url(**options)


@register.simple_tag
def cloudinary_image(resource, width, height, crop="fill"):
    if not resource:
        return ""

    return _build(resource, width, height, crop)


@register.simple_tag
def cloudinary_srcset(resource, widths="480,768,1200", aspect_ratio="1.905", crop="fill"):
    """
    Gera um srcset para Cloudinary.

    Exemplo:
        {% cloudinary_srcset post.featured_image "400,800" "1.5" "pad" as srcset %}
    """

    if not resource:
        return ""

    entries = []

    for w in [int(x.strip()) for x in widths.split(",")]:
        h = round(w / float(aspect_ratio))
        entries.append(f"{_build(resource, w, h, crop)} {w}w")

    return ", ".join(entries)
