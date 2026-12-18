from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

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
