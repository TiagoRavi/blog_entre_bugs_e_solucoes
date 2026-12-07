from django import template
from django.utils.safestring import mark_safe

from blog.utils.content import prepare_content as _prepare_content
from blog.utils.content import sanitize_html

register = template.Library()


@register.filter
def prepare_content(html):
    """
    Prepara o HTML do artigo para exibição: sanitiza, troca <h1> por
    <h2> e marca links de afiliado.

    Uso: {% load content_tags %}{{ post.content|prepare_content }}
    """
    return mark_safe(_prepare_content(html or ""))


@register.filter
def safe_html(html):
    """
    HTML do admin já sanitizado (ex.: resposta do FAQ).

    Uso: {% load content_tags %}{{ faq.answer|safe_html }}
    """
    return mark_safe(sanitize_html(html or ""))
