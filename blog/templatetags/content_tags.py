from django import template
from django.utils.safestring import mark_safe

from blog.utils.content import prepare_content as _prepare_content
from blog.utils.content import sanitize_html
from blog.utils.text import make_excerpt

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


@register.filter
def meta_text(value, length=155):
    """
    Texto limpo para meta description, og e twitter.

    Remove as tags e converte códigos como &ccedil; em "ç". O
    striptags do Django só remove as tags: o código ficava no texto
    e o Google exibia "come&amp;ccedil;amos".

    Uso: {% load content_tags %}{{ post.excerpt|default:post.content|meta_text }}
    """
    return make_excerpt(str(value or ""), int(length))
