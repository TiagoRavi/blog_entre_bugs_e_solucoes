from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from blog.models import Category, Post, PostRedirect

User = get_user_model()


def make_post(category, **kwargs):
    defaults = {
        "title": f"Post {Post.objects.count()}",
        "content": "<p>Conteúdo</p>",
        "category": category,
        "status": Post.Status.PUBLISHED,
        "published_at": timezone.now() - timedelta(minutes=1),
    }
    defaults.update(kwargs)
    return Post.objects.create(**defaults)


class PostRedirectViewTest(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name="Python")
        self.target = make_post(self.category, title="Funções em Python", slug="funcoes-em-python")
        self.old = make_post(
            self.category, title="Funções com exemplos", slug="funcoes-em-python-exemplos"
        )

    def test_old_slug_redirects_301_even_while_old_post_is_published(self):
        PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)

        response = self.client.get("/posts/funcoes-em-python-exemplos/")

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/posts/funcoes-em-python/")

    def test_old_slug_of_deleted_post_still_redirects(self):
        PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)
        self.old.delete()

        response = self.client.get("/posts/funcoes-em-python-exemplos/")

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/posts/funcoes-em-python/")

    def test_cached_page_is_replaced_by_redirect(self):
        # A página antiga fica no cache_page; o redirect novo precisa valer na hora.
        self.assertEqual(self.client.get("/posts/funcoes-em-python-exemplos/").status_code, 200)

        with self.captureOnCommitCallbacks(execute=True):
            PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)

        self.assertEqual(self.client.get("/posts/funcoes-em-python-exemplos/").status_code, 301)

    def test_draft_target_does_not_redirect(self):
        self.target.status = Post.Status.DRAFT
        self.target.save()
        PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)

        response = self.client.get("/posts/funcoes-em-python-exemplos/")

        # Sem destino público, o endereço antigo segue o caminho normal.
        self.assertEqual(response.status_code, 200)

    def test_unknown_slug_is_404(self):
        self.assertEqual(self.client.get("/posts/nao-existe/").status_code, 404)

    def test_legacy_language_url_goes_straight_to_target(self):
        PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)
        self.old.delete()

        response = self.client.get("/en/posts/funcoes-em-python-exemplos/")

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/posts/funcoes-em-python/")

    def test_redirected_post_leaves_sitemap(self):
        PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)

        content = self.client.get("/sitemap.xml").content.decode()

        self.assertIn("/posts/funcoes-em-python/", content)
        self.assertNotIn("/posts/funcoes-em-python-exemplos/", content)

    @patch("blog.signals._submit_in_background")
    def test_indexnow_is_told_about_both_urls(self, submit):
        with self.captureOnCommitCallbacks(execute=True):
            PostRedirect.objects.create(old_slug=self.old.slug, post=self.target)

        submit.assert_called_once_with(
            ["/posts/funcoes-em-python-exemplos/", "/posts/funcoes-em-python/"]
        )


class PostRedirectValidationTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Python")
        self.a = make_post(self.category, slug="a")
        self.b = make_post(self.category, slug="b")
        self.c = make_post(self.category, slug="c")

    def test_cannot_point_to_itself(self):
        with self.assertRaises(ValidationError):
            PostRedirect(old_slug="a", post=self.a).full_clean()

    def test_cannot_point_to_a_redirected_post(self):
        PostRedirect.objects.create(old_slug="b", post=self.c)

        # a → b, mas b já vai para c: aponte direto para c.
        with self.assertRaises(ValidationError):
            PostRedirect(old_slug="a", post=self.b).full_clean()

    def test_cannot_redirect_a_slug_others_point_to(self):
        PostRedirect.objects.create(old_slug="a", post=self.b)

        # Tirar b do ar quebraria a → b.
        with self.assertRaises(ValidationError):
            PostRedirect(old_slug="b", post=self.c).full_clean()

    def test_valid_redirect_passes(self):
        PostRedirect(old_slug="a", post=self.b).full_clean()


class PostRedirectAdminTest(TestCase):
    def test_admin_pages_load(self):
        admin = User.objects.create_superuser("admin", "admin@example.com", "senha-forte-123")
        self.client.force_login(admin)

        self.assertEqual(
            self.client.get(reverse("admin:blog_postredirect_changelist")).status_code, 200
        )
        self.assertEqual(self.client.get(reverse("admin:blog_postredirect_add")).status_code, 200)


class RenamedCategoryRedirectTest(TestCase):
    def setUp(self):
        cache.clear()
        Category.objects.create(name="HTML, CSS e JavaScript", slug="html-css-e-javascript")

    def test_old_category_slug_redirects_keeping_query(self):
        response = self.client.get("/categoria/html-e-css/?page=2")

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/categoria/html-css-e-javascript/?page=2")

    def test_unknown_category_is_still_404(self):
        self.assertEqual(self.client.get("/categoria/django/").status_code, 404)


class SlugChangeRedirectTest(TestCase):
    def setUp(self):
        cache.clear()
        self.category = Category.objects.create(name="Python")

    def test_changing_slug_of_published_post_keeps_old_url_working(self):
        post = make_post(self.category, title="Funções", slug="funcoes-antigo")

        post.slug = "funcoes-em-python"
        post.save()

        response = self.client.get("/posts/funcoes-antigo/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/posts/funcoes-em-python/")
        self.assertEqual(self.client.get("/posts/funcoes-em-python/").status_code, 200)

    def test_changing_slug_of_draft_creates_no_redirect(self):
        post = make_post(self.category, slug="rascunho", status=Post.Status.DRAFT)

        post.slug = "rascunho-novo"
        post.save()

        self.assertFalse(PostRedirect.objects.exists())

    def test_renaming_back_reclaims_the_slug(self):
        post = make_post(self.category, slug="original")
        post.slug = "novo"
        post.save()

        post.slug = "original"
        post.save()

        # "original" é do artigo de novo (200); "novo" leva a ele.
        self.assertEqual(self.client.get("/posts/original/").status_code, 200)
        self.assertEqual(
            list(PostRedirect.objects.values_list("old_slug", flat=True)), ["novo"]
        )

    def test_two_renames_point_both_old_urls_to_the_final_one(self):
        post = make_post(self.category, slug="v1")
        post.slug = "v2"
        post.save()
        post.slug = "v3"
        post.save()

        for old in ("v1", "v2"):
            response = self.client.get(f"/posts/{old}/")
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response["Location"], "/posts/v3/")


class SimilarPostWarningTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Python")
        self.existing = make_post(
            self.category, title="Operadores Lógicos em Python: Aprenda and, or e not na Prática"
        )
        self.admin = User.objects.create_superuser("admin", "admin@example.com", "senha-forte-123")
        self.client.force_login(self.admin)

    def _create(self, title):
        return self.client.post(
            reverse("admin:blog_post_add"),
            {
                "title": title,
                "slug": slugify(title),
                "content": "<p>Texto</p>",
                "excerpt": "",
                "status": Post.Status.DRAFT,
                "category": self.category.pk,
                "author": self.admin.pk,
                "published_at_0": "",
                "published_at_1": "",
                "youtube_video_id": "",
                "featured_image": "",
                "faqs-TOTAL_FORMS": "0",
                "faqs-INITIAL_FORMS": "0",
                "Post_ctas-TOTAL_FORMS": "0",
                "Post_ctas-INITIAL_FORMS": "0",
            },
            follow=True,
        )

    def test_similar_title_shows_warning_but_saves(self):
        response = self._create("Operadores Lógicos: entenda AND, OR e NOT na programação")

        self.assertTrue(Post.objects.filter(title__startswith="Operadores Lógicos:").exists())
        self.assertContains(response, "já existe artigo com título parecido")

    def test_different_title_has_no_warning(self):
        response = self._create("Operadores Aritméticos em Python")

        self.assertTrue(Post.objects.filter(title="Operadores Aritméticos em Python").exists())
        self.assertNotContains(response, "já existe artigo com título parecido")


class TitleSimilarityTest(TestCase):
    def test_pairs(self):
        from blog.utils.similarity import titles_overlap

        self.assertTrue(
            titles_overlap(
                "Funções em Python: Guia Prático para Iniciantes",
                "Funções em Python: Exemplos Práticos do Básico ao Avançado",
            )
        )
        self.assertFalse(
            titles_overlap(
                "Criando um Sistema de Menus em Python com Funções, Listas",
                "Funções em Python: Guia Prático para Iniciantes",
            )
        )
        self.assertFalse(
            titles_overlap(
                "Operadores Aritméticos em Python: Guia Completo para Iniciantes",
                "Operadores Lógicos em Python: Aprenda and, or e not na Prática",
            )
        )


class CategorySitemapTest(TestCase):
    def test_empty_category_is_left_out(self):
        cache.clear()
        python = Category.objects.create(name="Python", slug="python")
        Category.objects.create(name="Django", slug="django")
        make_post(python)

        content = self.client.get("/sitemap.xml").content.decode()

        self.assertIn("/categoria/python/", content)
        self.assertNotIn("/categoria/django/", content)
