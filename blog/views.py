import json
from copy import copy

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe
from django.utils.translation import get_language
from django.views.decorators.cache import cache_page
from django.views.generic import DetailView, ListView

from ebooks.selectors import get_published_ebooks

from .models import Category, Post, PostTranslation
from parceiros.selectors import get_banners_for_post, get_carousel_banners

from .utils.content import contains_affiliate_links
from .utils.text import reading_minutes
from .selectors import (
    get_latest_published_posts,
    get_posts_by_category,
    get_published_posts,
    get_related_posts,
    get_related_video_posts,
    get_post_translation_by_slug,
)


# ======================================================
# PREPARAÇÃO DOS CARDS POR IDIOMA
# ======================================================

def prepare_post_cards(posts, language=None):
    """
    Prepara títulos, resumos e URLs dos cards conforme o idioma.

    Se houver tradução, utiliza os dados traduzidos.
    Se não houver tradução, direciona para a listagem
    de artigos do idioma selecionado.
    """
    posts = list(posts)
    language = (language or get_language() or "pt-br").lower()

    # Valores padrão: dados do artigo original.
    for post in posts:
        post.card_title = post.title
        post.card_excerpt = post.excerpt
        post.reading_minutes = reading_minutes(post.content)
        post.card_url = reverse(
            "blog:post_detail",
            kwargs={"slug": post.slug},
        )

    # Em português, utiliza os artigos originais.
    if language == "pt-br" or language not in {"en", "es"}:
        return posts

    post_ids = [post.pk for post in posts]

    if not post_ids:
        return posts

    translations = PostTranslation.objects.filter(
        post_id__in=post_ids,
        language=language,
        post__status=Post.Status.PUBLISHED,
        post__published_at__lte=timezone.now(),
    )

    translations_by_post_id = {
        translation.post_id: translation
        for translation in translations
    }

    # Destino alternativo para artigos ainda não traduzidos.
    fallback_url = reverse("blog:post_list")

    for post in posts:
        translation = translations_by_post_id.get(post.pk)

        if translation:
            post.card_title = translation.title
            post.card_excerpt = translation.excerpt
            post.reading_minutes = reading_minutes(translation.content)
            post.card_url = reverse(
                "blog:post_detail",
                kwargs={"slug": translation.slug},
            )
        else:
            post.card_url = fallback_url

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
            get_language(),
        )

        # Capas dos ebooks mais recentes na hero (divulgação da biblioteca).
        ebooks = get_published_ebooks()
        total = ebooks.count()

        context["hero_ebooks"] = list(ebooks[: self.hero_ebooks_limit])
        context["hero_ebooks_more"] = max(total - self.hero_ebooks_limit, 0)

        # Carrossel de ofertas de parceiros, abaixo da hero.
        context["vitrine"] = get_carousel_banners(get_language())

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
            get_language(),
        )

        context["vitrine"] = get_carousel_banners(get_language())

        return context


# ======================================================
# DETALHE DO POST
# ======================================================

@method_decorator(cache_page(60 * 15), name="dispatch")
class PostDetailView(DetailView):
    model = Post
    template_name = "blog/post_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        return (
            get_published_posts()
            .select_related("category", "author")
        )

    def get_object(self, queryset=None):
        language = (get_language() or "pt-br").lower()
        slug = self.kwargs["slug"]

        self.translation = None
        self.original_post = None

        if language == "pt-br":
            post = get_object_or_404(
                self.get_queryset(),
                slug=slug,
            )

            self.original_post = post
            return post

        if language not in {"en", "es"}:
            raise Http404("Idioma não suportado.")

        translation = get_post_translation_by_slug(
            slug=slug,
            language=language,
        )

        if translation is None:
            raise Http404("Artigo traduzido não encontrado.")

        original_post = translation.post
        self.original_post = original_post

        # Copia o objeto para não sobrescrever os campos originais.
        post = copy(original_post)
        post.title = translation.title
        post.slug = translation.slug
        post.excerpt = translation.excerpt
        post.content = translation.content

        self.translation = translation

        return post

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        post = self.object
        original_post = self.original_post or post
        language = get_language()

        # Conteúdo relacionado baseado no artigo original.
        context["related_posts"] = prepare_post_cards(
            get_related_posts(
                post=original_post,
                limit=3,
            ),
            language,
        )

        context["related_videos"] = []

        if original_post.youtube_video_id:
            context["related_videos"] = prepare_post_cards(
                get_related_video_posts(
                    post=original_post,
                    limit=3,
                ),
                language,
            )

        context["is_post_detail"] = True
        context["translation"] = self.translation
        context["original_post"] = original_post

        if self.translation:
            faqs = list(self.translation.faqs.all())
        else:
            faqs = list(original_post.faqs.all())

        context["faqs"] = faqs

        # Banners de afiliado (app parceiros): um por posição.
        context["banners"] = get_banners_for_post(original_post, language)

        # Aviso de transparência: marcado no admin, detectado no
        # conteúdo (AFFILIATE_LINK_PATTERNS), vindo de um CTA ou banner.
        context["show_affiliate_disclosure"] = (
            original_post.has_affiliate_links
            or bool(context["banners"])
            or contains_affiliate_links(post.content)
            or original_post.ctas.filter(is_active=True, is_affiliate=True).exists()
        )

        site_url = getattr(
            settings,
            "SITE_URL",
            "https://entrebugsesolucoes.com.br",
        ).rstrip("/")

        language_alternates = [
            {
                "language": "pt-BR",
                "url": f"{site_url}/posts/{original_post.slug}/",
            }
        ]

        for item in original_post.translations.all():
            if item.language not in {"en", "es"}:
                continue

            language_alternates.append({
                "language": item.language,
                "url": (
                    f"{site_url}/{item.language}/posts/"
                    f"{item.slug}/"
                ),
            })

        context["language_alternates"] = language_alternates
        context["site_url"] = site_url

        if self.translation:
            canonical_url = (
                f"{site_url}/{self.translation.language}/posts/"
                f"{self.translation.slug}/"
            )
            language_code = self.translation.language
        else:
            canonical_url = f"{site_url}/posts/{original_post.slug}/"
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
            get_language(),
        )

        # Ofertas da categoria e as gerais.
        context["vitrine"] = get_carousel_banners(
            get_language(),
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
            get_language(),
        )

        return context