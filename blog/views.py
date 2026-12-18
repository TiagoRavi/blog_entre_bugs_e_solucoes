import json
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import HttpResponsePermanentRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe
from django.views.decorators.cache import cache_page
from django.views.generic import DetailView, ListView

from ebooks.selectors import get_published_ebooks

from .models import Category, Post
from parceiros.selectors import get_banners_for_post, get_carousel_banners

from .utils.content import contains_affiliate_links
from .utils.text import reading_minutes
from .selectors import (
    get_latest_published_posts,
    get_posts_by_category,
    get_post_redirect_url,
    get_published_posts,
    get_related_posts,
    get_related_video_posts,
)


# O blog é só em português (as traduções foram removidas em 12/2026;
# os endereços antigos /en/ e /es/ redirecionam em pages.legacy).
LANGUAGE = "pt-br"


# ======================================================
# PREPARAÇÃO DOS CARDS
# ======================================================

def prepare_post_cards(posts):
    """Título, resumo, tempo de leitura e URL de cada card."""
    posts = list(posts)

    for post in posts:
        post.card_title = post.title
        post.card_excerpt = post.excerpt
        post.reading_minutes = reading_minutes(post.content)
        post.card_url = reverse(
            "blog:post_detail",
            kwargs={"slug": post.slug},
        )

    return posts


# ======================================================
# DADOS ESTRUTURADOS (JSON-LD)
# ======================================================

def build_structured_data(post, canonical_url, site_url, language, faqs):
    """
    Monta o JSON-LD do artigo (BlogPosting) e, se houver, do FAQ.

    Retorna uma string segura para ser inserida em
    <script type="application/ld+json">.
    """
    author_name = "Entre Bugs e Soluções"

    if post.author:
        author_name = post.author.get_full_name() or post.author.username

    article = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post.title[:110],
        "description": post.excerpt or "",
        "inLanguage": language,
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        "url": canonical_url,
        "author": {
            "@type": "Person",
            "name": author_name,
            "url": f"{site_url}/about-author/",
        },
        "publisher": {
            "@type": "Organization",
            "name": "Entre Bugs e Soluções",
            "url": site_url,
            "logo": {
                "@type": "ImageObject",
                "url": f"{site_url}/static/img/logo.webp",
            },
        },
    }

    if post.published_at:
        article["datePublished"] = post.published_at.isoformat()

    if post.updated_at:
        article["dateModified"] = post.updated_at.isoformat()

    if post.category_id:
        article["articleSection"] = post.category.name

    if post.featured_image:
        article["image"] = post.featured_image.build_url(
            width=1200,
            height=630,
            crop="fill",
            secure=True,
        )

    graph = [article]

    if faqs:
        graph.append({
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": faq.question,
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": strip_tags(faq.answer),
                    },
                }
                for faq in faqs
            ],
        })

    data = json.dumps(graph, ensure_ascii=False)

    # Impede que o conteúdo feche a tag <script> antes da hora.
    data = (
        data.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )

    return mark_safe(data)


# ======================================================
# HOME
# ======================================================

@method_decorator(cache_page(60 * 15), name="dispatch")
class HomeView(ListView):
    """
    Página inicial do blog.
    Exibe os últimos posts publicados.
    """

    template_name = "blog/home.html"
    context_object_name = "posts"

    hero_ebooks_limit = 3

    def get_queryset(self):
        return get_latest_published_posts(limit=6)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["posts"] = prepare_post_cards(
            context["posts"],
        )

        # Capas dos ebooks mais recentes na hero (divulgação da biblioteca).
        ebooks = get_published_ebooks()
        total = ebooks.count()

        context["hero_ebooks"] = list(ebooks[: self.hero_ebooks_limit])
        context["hero_ebooks_more"] = max(total - self.hero_ebooks_limit, 0)

        # Carrossel de ofertas de parceiros, abaixo da hero.
        context["vitrine"] = get_carousel_banners(LANGUAGE)

        return context


# ======================================================
# LISTAGEM DO BLOG + BUSCA
# ======================================================

@method_decorator(cache_page(60 * 10), name="dispatch")
class BlogListView(ListView):
    """
    Página principal do blog com paginação e busca.
    """

    template_name = "blog/blog_list.html"
    context_object_name = "posts"
    paginate_by = 9

    def get_queryset(self):
        queryset = get_published_posts()

        q = self.request.GET.get("q", "").strip()

        if q:
            queryset = queryset.filter(
                Q(title__icontains=q)
                | Q(content__icontains=q)
                | Q(excerpt__icontains=q)
            )

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        # Resultados de busca não devem ser indexados (conteúdo duplicado
        # e páginas "finas", que também prejudicam a aprovação no AdSense).
        context["search_query"] = self.request.GET.get("q", "").strip()

        context["posts"] = prepare_post_cards(
            context["posts"],
        )

        context["vitrine"] = get_carousel_banners(LANGUAGE)

        return context


# ======================================================
# DETALHE DO POST
# ======================================================

@method_decorator(cache_page(60 * 15), name="dispatch")
class PostDetailView(DetailView):
    model = Post
    template_name = "blog/post_detail.html"
    context_object_name = "post"

    def get(self, request, *args, **kwargs):
        # Artigo juntado a outro: o endereço antigo leva ao novo (301).
        target = get_post_redirect_url(kwargs["slug"])
        if target:
            return HttpResponsePermanentRedirect(target)
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return (
            get_published_posts()
            .select_related("category", "author")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        post = self.object

        # Posts e vídeos relacionados.
        context["related_posts"] = prepare_post_cards(
            get_related_posts(
                post=post,
                limit=3,
            ),
        )

        context["related_videos"] = []

        if post.youtube_video_id:
            context["related_videos"] = prepare_post_cards(
                get_related_video_posts(
                    post=post,
                    limit=3,
                ),
            )

        context["is_post_detail"] = True

        faqs = list(post.faqs.all())
        context["faqs"] = faqs

        # Banners de afiliado (app parceiros): um por posição.
        context["banners"] = get_banners_for_post(post, LANGUAGE)

        # Aviso de transparência: marcado no admin, detectado no
        # conteúdo (AFFILIATE_LINK_PATTERNS), vindo de um CTA ou banner.
        context["show_affiliate_disclosure"] = (
            post.has_affiliate_links
            or bool(context["banners"])
            or contains_affiliate_links(post.content)
            or post.ctas.filter(is_active=True, is_affiliate=True).exists()
        )

        site_url = getattr(
            settings,
            "SITE_URL",
            "https://entrebugsesolucoes.com.br",
        ).rstrip("/")

        context["site_url"] = site_url

        canonical_url = f"{site_url}/posts/{post.slug}/"
        language_code = "pt-BR"

        context["canonical_url"] = canonical_url
        context["structured_data"] = build_structured_data(
            post=post,
            canonical_url=canonical_url,
            site_url=site_url,
            language=language_code,
            faqs=faqs,
        )

        return context


# ======================================================
# LISTAGEM POR CATEGORIA
# ======================================================

@method_decorator(cache_page(60 * 10), name="dispatch")
class CategoryPostListView(ListView):
    """
    Página de listagem de posts por categoria.
    """

    template_name = "blog/category_posts.html"
    context_object_name = "posts"
    paginate_by = 9

    # Categorias renomeadas: o endereço antigo (que o Google já conhece)
    # leva à categoria atual com 301.
    RENAMED = {
        "html-e-css": "html-css-e-javascript",
    }

    def get(self, request, *args, **kwargs):
        new_slug = self.RENAMED.get(kwargs["slug"])
        if new_slug:
            url = reverse("blog:category_posts", args=[new_slug])
            query = request.META.get("QUERY_STRING", "")
            return HttpResponsePermanentRedirect(url + (f"?{query}" if query else ""))
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        return get_posts_by_category(self.kwargs["slug"])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["category"] = get_object_or_404(
            Category,
            slug=self.kwargs["slug"],
        )

        context["posts"] = prepare_post_cards(
            context["posts"],
        )

        # Ofertas da categoria e as gerais.
        context["vitrine"] = get_carousel_banners(
            LANGUAGE,
            category=context["category"],
        )

        return context


# ======================================================
# PÁGINA DO AUTOR
# ======================================================

@method_decorator(cache_page(60 * 10), name="dispatch")
class AuthorDetailView(ListView):
    """
    Página pública do autor.
    Exibe artigos publicados, perfil público e paginação.
    """

    template_name = "blog/author_detail.html"
    context_object_name = "posts"
    paginate_by = 9

    def get_author(self):
        if not hasattr(self, "_author"):
            User = get_user_model()

            self._author = get_object_or_404(
                User,
                username=self.kwargs["username"],
            )

        return self._author

    def get_queryset(self):
        author = self.get_author()

        return (
            get_published_posts()
            .filter(author=author)
            .select_related("category", "author")
            .order_by("-published_at", "-pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        context["author"] = self.get_author()

        context["posts"] = prepare_post_cards(
            context["posts"],
        )

        return context