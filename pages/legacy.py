"""
Redirecionamentos dos endereços antigos em inglês (/en/) e espanhol (/es/).

O blog teve versões traduzidas até 12/2026. Elas foram removidas: o
conteúdo existe só em português. Para não deixar links quebrados nem
perder o que o Google já indexou, cada endereço antigo responde 301
para a página equivalente em português.
"""

import re

from django.http import Http404, HttpResponsePermanentRedirect
from django.utils import timezone

from blog.models import Post, PostTranslation
from blog.selectors import get_post_redirect_url

# Páginas institucionais tinham caminhos próprios em cada idioma.
PAGES = {
    "about": "/sobre/",
    "about-author": "/about-author/",
    "contact": "/contato/",
    "privacy-policy": "/politica-de-privacidade/",
    "terms-of-use": "/termos-de-uso/",
    "disclaimer": "/disclaimer/",
    "acerca-de": "/sobre/",
    "sobre-el-autor": "/about-author/",
    "contacto": "/contato/",
    "politica-de-privacidad": "/politica-de-privacidade/",
    "terminos-de-uso": "/termos-de-uso/",
    "descargo-de-responsabilidad": "/disclaimer/",
}

# Rotas do blog que eram iguais nos três idiomas (só mudava o prefixo).
SAME_PATH = re.compile(r"(blog/|categoria/[-\w]+/|autor/[^/]+/)")

POST = re.compile(r"posts/(?P<slug>[-\w]+)/?")


def _translated_post_url(language, slug):
    """URL do artigo original de uma tradução, se ele estiver publicado."""
    translation = (
        PostTranslation.objects.filter(
            language=language,
            slug=slug,
            post__status=Post.Status.PUBLISHED,
            post__published_at__lte=timezone.now(),
        )
        .select_related("post")
        .first()
    )

    if translation:
        return translation.post.get_absolute_url()

    # Artigo que nunca foi traduzido, acessado com o prefixo do idioma.
    # Se ele foi juntado a outro, vai direto ao destino (um salto só).
    redirect_url = get_post_redirect_url(slug)
    if redirect_url:
        return redirect_url

    post = Post.objects.published().filter(slug=slug).first()
    return post.get_absolute_url() if post else None


def legacy_language_redirect(request, language, rest=""):
    rest = rest.lstrip("/")

    if rest == "":
        return HttpResponsePermanentRedirect("/")

    page = PAGES.get(rest.strip("/"))
    if page:
        return HttpResponsePermanentRedirect(page)

    match = POST.fullmatch(rest)
    if match:
        url = _translated_post_url(language, match.group("slug"))
        if url:
            return HttpResponsePermanentRedirect(url)
        raise Http404("Artigo não encontrado.")

    if SAME_PATH.fullmatch(rest):
        query = request.META.get("QUERY_STRING", "")
        return HttpResponsePermanentRedirect(f"/{rest}" + (f"?{query}" if query else ""))

    raise Http404("Página não encontrada.")
