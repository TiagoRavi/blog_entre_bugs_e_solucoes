from django import template
from django.utils.safestring import mark_safe

from blog.utils.content import prepare_content as _prepare_content

register = template.Library()


@register.filter
def prepare_content(html):
    """
    Prepara o HTML do artigo para exibição: marca links de afiliado
    e troca <h1> por <h2>. O conteúdo vem do admin (confiável).

    Uso: {% load content_tags %}{{ post.content|prepare_content }}
    """
    return mark_safe(_prepare_content(html or ""))
