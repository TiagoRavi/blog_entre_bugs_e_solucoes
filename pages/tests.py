from django.test import TestCase

from django.utils import timezone

from blog.models import Category, Post, PostTranslation

# Páginas exigidas pelo AdSense (sobre, contato, privacidade) e demais
# páginas institucionais.
PAGE_URLS = [
    "/sobre/",
    "/about-author/",
    "/contato/",
    "/politica-de-privacidade/",
    "/termos-de-uso/",
    "/disclaimer/",
]


class InstitutionalPagesTest(TestCase):
    def test_all_pages_render(self):
        for url in PAGE_URLS:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_privacy_policy_names_services_used(self):
        response = self.client.get("/politica-de-privacidade/")

        for service in [
            "Google AdSense",
            "Google Analytics",
            "Brevo",
            "Links de afiliado",
        ]:
            self.assertContains(response, service)

    def test_disclaimer_has_affiliate_disclosure(self):
        response = self.client.get("/disclaimer/")

        self.assertContains(response, "Links de afiliado")
        self.assertContains(response, "comissão")


class ErrorPagesTest(TestCase):
    def test_custom_404(self):
        response = self.client.get("/pagina-que-nao-existe/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "errors/404.html")


# ======================================================
# ENDEREÇOS ANTIGOS EM INGLÊS E ESPANHOL (traduções removidas)
# ======================================================
class LegacyLanguageRedirectTest(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Python", slug="python")
        self.post = Post.objects.create(
            title="Como corrigir erros em Python",
            content="<p>Conteúdo</p>",
            category=category,
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )
        PostTranslation.objects.create(
            post=self.post,
            language="en",
            title="How to fix Python errors",
            slug="how-to-fix-python-errors",
            content="<p>Content</p>",
        )

    def assertRedirect301(self, url, target):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 301, url)
        self.assertEqual(response["Location"], target)

    def test_home_redirects(self):
        self.assertRedirect301("/en/", "/")
        self.assertRedirect301("/es/", "/")

    def test_translated_post_goes_to_original(self):
        self.assertRedirect301(
            "/en/posts/how-to-fix-python-errors/", self.post.get_absolute_url()
        )

    def test_untranslated_post_with_prefix_goes_to_original(self):
        self.assertRedirect301(
            f"/es/posts/{self.post.slug}/", self.post.get_absolute_url()
        )

    def test_unknown_post_is_404(self):
        self.assertEqual(self.client.get("/en/posts/nao-existe/").status_code, 404)

    def test_unpublished_post_is_404(self):
        Post.objects.filter(pk=self.post.pk).update(status=Post.Status.DRAFT)
        response = self.client.get("/en/posts/how-to-fix-python-errors/")
        self.assertEqual(response.status_code, 404)

    def test_institutional_pages(self):
        self.assertRedirect301("/en/about/", "/sobre/")
        self.assertRedirect301("/en/privacy-policy/", "/politica-de-privacidade/")
        self.assertRedirect301("/es/contacto/", "/contato/")
        self.assertRedirect301("/es/descargo-de-responsabilidad/", "/disclaimer/")

    def test_listings_keep_path_and_query(self):
        self.assertRedirect301("/en/blog/?page=2", "/blog/?page=2")
        self.assertRedirect301("/es/categoria/python/", "/categoria/python/")

    def test_unknown_path_is_404(self):
        self.assertEqual(self.client.get("/en/qualquer-coisa/").status_code, 404)

    def test_site_has_no_language_switch_or_alternates(self):
        home = self.client.get("/")
        post = self.client.get(self.post.get_absolute_url())

        for response in (home, post):
            self.assertNotContains(response, "language-select")
            self.assertNotContains(response, "hreflang")

    def test_sitemap_lists_only_portuguese(self):
        response = self.client.get("/sitemap.xml")

        self.assertContains(response, self.post.get_absolute_url())
        self.assertNotContains(response, "/en/")
        self.assertNotContains(response, "/es/")
