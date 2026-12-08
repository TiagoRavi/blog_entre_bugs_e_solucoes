from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from blog.models import Category, Post, PostTranslation

User = get_user_model()


def make_post(category, **kwargs):
    defaults = {
        "title": f"Post {Post.objects.count()}",
        "content": "<p>Conteúdo</p>",
        "category": category,
        "status": Post.Status.PUBLISHED,
        "published_at": timezone.now(),
    }
    defaults.update(kwargs)
    return Post.objects.create(**defaults)


class SearchTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Django")

        for i in range(12):
            make_post(self.category, title=f"Django dica {i}")

    def test_search_results_are_noindex(self):
        response = self.client.get("/blog/", {"q": "Django"})

        self.assertContains(response, '<meta name="robots" content="noindex, follow">')
        self.assertContains(response, "Resultados para")

    def test_listing_without_search_is_indexable(self):
        response = self.client.get("/blog/")

        self.assertNotContains(response, "noindex")

    def test_pagination_keeps_search_query(self):
        response = self.client.get("/blog/", {"q": "Django"})

        self.assertContains(response, 'href="?q=Django&amp;page=2"')

    def test_empty_search_message(self):
        response = self.client.get("/blog/", {"q": "inexistente"})

        self.assertContains(response, "Nenhum artigo encontrado")

    def test_paginated_canonical_is_self_referencing(self):
        response = self.client.get("/blog/", {"page": 2})

        self.assertContains(
            response,
            'href="https://entrebugsesolucoes.com.br/blog/?page=2"',
        )


class CategoryPageTest(TestCase):
    def test_category_page_has_own_title_and_h1(self):
        category = Category.objects.create(name="Carreira")
        make_post(category)

        response = self.client.get(category.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "blog/category_posts.html")
        self.assertContains(response, "<title>\nCarreira | Entre Bugs e Soluções")
        self.assertContains(response, "Artigos sobre Carreira")


class AuthorPageTest(TestCase):
    def test_author_page_lists_posts(self):
        author = User.objects.create_user(username="tiago", first_name="Tiago")
        category = Category.objects.create(name="Python")
        post = make_post(category, title="Post do autor", author=author)

        response = self.client.get("/autor/tiago/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Post do autor")

        # O cabeçalho do post linka para a página do autor.
        response = self.client.get(post.get_absolute_url())
        self.assertContains(response, 'href="/autor/tiago/"')

    def test_unknown_author_returns_404(self):
        response = self.client.get("/autor/ninguem/")

        self.assertEqual(response.status_code, 404)


class TranslationSeoTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Web")
        self.post = make_post(self.category, title="Artigo principal")
        self.related = make_post(self.category, title="Artigo relacionado")

        PostTranslation.objects.create(
            post=self.post,
            language="en",
            title="Main article",
            slug="main-article",
            content="<p>Content</p>",
        )
        PostTranslation.objects.create(
            post=self.related,
            language="en",
            title="Related article",
            slug="related-article",
            content="<p>Content</p>",
        )

    def test_related_posts_use_translated_title_and_url(self):
        response = self.client.get("/en/posts/main-article/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Related article")
        self.assertContains(response, 'href="/en/posts/related-article/"')

    def test_hreflang_alternates(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, 'hreflang="en"')
        self.assertContains(response, 'hreflang="x-default"')


class LanguageSwitchTest(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Web")
        self.post = make_post(category, title="Artigo", slug="artigo")
        PostTranslation.objects.create(
            post=self.post,
            language="es",
            title="Artículo",
            slug="articulo",
            content="<p>Contenido</p>",
        )

    def test_get_switches_post_language(self):
        response = self.client.get(
            "/i18n/switch/",
            {"language": "es", "current_path": "/posts/artigo/"},
        )

        self.assertRedirects(
            response,
            "/es/posts/articulo/",
            fetch_redirect_response=False,
        )

    def test_get_switches_institutional_page(self):
        response = self.client.get(
            "/i18n/switch/",
            {"language": "en", "current_path": "/contato/"},
        )

        self.assertRedirects(response, "/en/contact/", fetch_redirect_response=False)

    def test_post_still_supported(self):
        response = self.client.post(
            "/i18n/switch/",
            {"language": "pt-br", "current_path": "/es/posts/articulo/"},
        )

        self.assertRedirects(response, "/posts/artigo/", fetch_redirect_response=False)

    def test_without_language_goes_home(self):
        response = self.client.get("/i18n/switch/")

        self.assertRedirects(response, "/", fetch_redirect_response=False)


class SiteChromeTest(TestCase):
    def test_footer_shows_current_year(self):
        response = self.client.get("/blog/")

        self.assertContains(response, f"© {timezone.now().year} Entre Bugs")

    def test_og_image_fallback_is_absolute(self):
        response = self.client.get("/blog/")

        self.assertContains(
            response,
            'content="https://entrebugsesolucoes.com.br/static/img/logo.webp"',
        )

    def test_robots_txt(self):
        response = self.client.get("/robots.txt")

        self.assertContains(response, "Disallow: /admin/")
        self.assertContains(response, "Disallow: /ebooks/*/download/")
        self.assertContains(
            response,
            "Sitemap: https://entrebugsesolucoes.com.br/sitemap.xml",
        )


class MetaDescriptionTest(TestCase):
    """Códigos HTML (&ccedil;) não podem chegar à meta description."""

    def setUp(self):
        self.category = Category.objects.create(name="Python")

    def test_meta_tags_clean_even_with_dirty_excerpt(self):
        post = make_post(self.category, title="Operadores")
        # Simula resumo antigo salvo direto no banco, sem passar pelo save().
        Post.objects.filter(pk=post.pk).update(
            excerpt="Quando come&ccedil;amos a programar, decis&otilde;es"
        )

        response = self.client.get(post.get_absolute_url())

        self.assertContains(
            response,
            'content="Quando começamos a programar, decisões"',
            count=3,  # description, og e twitter
        )

    def test_migration_cleans_saved_excerpts(self):
        from importlib import import_module

        from django.apps import apps

        post = make_post(self.category)
        Post.objects.filter(pk=post.pk).update(excerpt="<p>Decis&otilde;es</p>")
        before = Post.objects.get(pk=post.pk).updated_at

        migration = import_module("blog.migrations.0020_clean_excerpt_entities")
        migration.clean_excerpts(apps, None)

        post.refresh_from_db()
        self.assertEqual(post.excerpt, "Decisões")
        self.assertEqual(post.updated_at, before)

    def test_save_cleans_excerpt(self):
        post = make_post(
            self.category, excerpt="<p>Tipos de vari&aacute;veis</p>"
        )
        self.assertEqual(post.excerpt, "Tipos de variáveis")

    def test_translation_save_cleans_excerpt(self):
        post = make_post(self.category)
        translation = PostTranslation.objects.create(
            post=post,
            language="es",
            title="Artículo",
            slug="articulo",
            excerpt="Programaci&oacute;n",
            content="<p>Contenido</p>",
        )
        self.assertEqual(translation.excerpt, "Programación")

    def test_filter_truncates(self):
        from blog.templatetags.content_tags import meta_text

        self.assertLessEqual(len(meta_text("<p>" + "palavra " * 60 + "</p>")), 155)


class HomeHreflangTest(TestCase):
    def test_home_lists_language_versions(self):
        response = self.client.get("/")

        for language in ("pt-BR", "en", "es", "x-default"):
            self.assertContains(response, f'hreflang="{language}"')
        self.assertContains(response, '/en/"')
