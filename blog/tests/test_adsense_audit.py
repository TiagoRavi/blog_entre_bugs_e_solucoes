"""Correções da auditoria antes de pedir a revisão do AdSense."""

from django.test import SimpleTestCase, TestCase, override_settings

from blog.models import CTA, Category, Post
from blog.utils.content import (
    trim_code_blocks,
    contains_affiliate_links,
    demote_h1,
    is_affiliate_url,
    mark_affiliate_links,
)
from ebooks.models import EbookCategory

from .test_seo import make_post


# ======================================================
# LINKS DE AFILIADO NO CONTEÚDO
# ======================================================
class AffiliateUrlTest(SimpleTestCase):
    def test_known_affiliate_urls(self):
        for url in [
            "https://amzn.to/3abc",
            "https://link.amazon/0abc",
            "https://www.amazon.com.br/dp/B0?tag=blog-20",
            "https://go.hotmart.com/Q104840286K",
            "https://pay.hotmart.com/X1",
            "https://s.shopee.com.br/abc",
            "https://mercadolivre.com/sec/abc",
        ]:
            self.assertTrue(is_affiliate_url(url), url)

    def test_regular_urls_are_not_affiliate(self):
        for url in [
            "https://aws.amazon.com/pt/lambda/",
            "https://www.amazon.com.br/dp/B0",  # sem tag de afiliado
            "https://docs.djangoproject.com/",
            "https://hotmart.com/pt-br",
            "/posts/outro-post/",
            "",
        ]:
            self.assertFalse(is_affiliate_url(url), url)


class MarkAffiliateLinksTest(SimpleTestCase):
    def test_existing_rel_is_merged(self):
        html = '<a title="Ebook" href="https://go.hotmart.com/Q1" target="_blank" rel="noopener">x</a>'

        result = mark_affiliate_links(html)

        self.assertIn('rel="noopener sponsored nofollow"', result)
        self.assertIn('data-affiliate="content"', result)
        self.assertEqual(result.count("rel="), 1)
        self.assertTrue(result.endswith(">x</a>"))

    def test_link_without_rel(self):
        result = mark_affiliate_links("<a href='https://amzn.to/1'>x</a>")

        self.assertIn('rel="sponsored nofollow noopener"', result)

    def test_regular_link_untouched(self):
        html = '<a href="https://aws.amazon.com/" rel="noopener">AWS</a>'

        self.assertEqual(mark_affiliate_links(html), html)
        self.assertFalse(contains_affiliate_links(html))

    def test_marking_is_idempotent(self):
        once = mark_affiliate_links('<a href="https://amzn.to/1">x</a>')

        self.assertEqual(mark_affiliate_links(once), once)


class DemoteH1Test(SimpleTestCase):
    def test_h1_becomes_h2_keeping_attributes(self):
        self.assertEqual(
            demote_h1('<H1 id="intro" class="t">Oi</H1><h2>Ok</h2>'),
            '<h2 id="intro" class="t">Oi</h2><h2>Ok</h2>',
        )

    def test_other_tags_untouched(self):
        html = "<h10>x</h10><header>y</header>"

        self.assertEqual(demote_h1(html), html)


class PostContentRenderingTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Finanças")

    def test_affiliate_link_in_content_gets_rel_and_disclosure(self):
        post = make_post(
            self.category,
            content='<h1>Título extra</h1><p><a href="https://go.hotmart.com/Q1" rel="noopener">Ebook</a></p>',
        )

        response = self.client.get(post.get_absolute_url())

        self.assertContains(response, 'rel="noopener sponsored nofollow"')
        self.assertContains(response, "affiliate-disclosure")
        self.assertContains(response, "<h1", count=1)
        self.assertContains(response, "<h2>Título extra</h2>")

    def test_affiliate_cta_shows_disclosure(self):
        post = make_post(self.category)
        post.ctas.add(
            CTA.objects.create(
                title="Curso", url="https://exemplo.com/", anchor_text="Ver", is_affiliate=True
            )
        )

        response = self.client.get(post.get_absolute_url())

        self.assertContains(response, "affiliate-disclosure")

    def test_regular_post_has_no_disclosure(self):
        post = make_post(self.category, content='<p><a href="https://aws.amazon.com/">AWS</a></p>')

        response = self.client.get(post.get_absolute_url())

        self.assertNotContains(response, "affiliate-disclosure")
        self.assertNotContains(response, "sponsored")


# ======================================================
# WWW → DOMÍNIO CANÔNICO
# ======================================================
@override_settings(
    SITE_URL="https://entrebugsesolucoes.com.br",
    ALLOWED_HOSTS=["entrebugsesolucoes.com.br", "www.entrebugsesolucoes.com.br"],
)
class CanonicalDomainTest(TestCase):
    def test_www_redirects_permanently_keeping_path(self):
        response = self.client.get(
            "/blog/?page=2", HTTP_HOST="www.entrebugsesolucoes.com.br"
        )

        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "https://entrebugsesolucoes.com.br/blog/?page=2")

    def test_canonical_host_is_served(self):
        response = self.client.get("/robots.txt", HTTP_HOST="entrebugsesolucoes.com.br")

        self.assertEqual(response.status_code, 200)


# ======================================================
# META DESCRIPTION
# ======================================================
class MetaDescriptionTest(TestCase):
    GENERIC = 'content="Blog sobre programação e soluções reais"'

    def test_legal_pages_have_own_description(self):
        for url in ["/politica-de-privacidade/", "/termos-de-uso/", "/disclaimer/"]:
            response = self.client.get(url)

            self.assertEqual(response.status_code, 200, url)
            self.assertNotContains(response, self.GENERIC)

    def test_ebook_category_description(self):
        EbookCategory.objects.create(name="Programação", slug="programacao", is_active=True)

        response = self.client.get("/ebooks/programacao/")

        self.assertNotContains(response, self.GENERIC)
        self.assertContains(response, "Ebooks de Programação do Entre Bugs")


# ======================================================
# SITEMAP
# ======================================================
class MainPagesSitemapTest(TestCase):
    def test_sitemap_has_home_blog_and_ebooks(self):
        response = self.client.get("/sitemap.xml")
        body = response.content.decode()

        for path in ["/</loc>", "/blog/</loc>", "/ebooks/</loc>"]:
            self.assertIn(path, body)
        self.assertIn("<priority>1.0</priority>", body)


class EbooksIndexDescriptionTest(TestCase):
    def test_ebooks_index_has_own_description(self):
        response = self.client.get("/ebooks/")

        self.assertNotContains(response, MetaDescriptionTest.GENERIC)
        self.assertContains(response, "Biblioteca de ebooks de programação")


class ClearCacheCommandTest(SimpleTestCase):
    def test_command_clears_cache(self):
        from io import StringIO
        from unittest import mock

        from django.core.management import call_command

        with mock.patch("django.core.cache.cache.clear") as clear:
            out = StringIO()
            call_command("clear_cache", stdout=out)

        clear.assert_called_once()
        self.assertIn("Cache limpo", out.getvalue())


class TrimCodeBlocksTest(SimpleTestCase):
    def test_trailing_newline_removed(self):
        html = '<pre><code class="language-python">x = 1\nprint(x)\n</code></pre>'

        self.assertEqual(
            trim_code_blocks(html),
            '<pre><code class="language-python">x = 1\nprint(x)</code></pre>',
        )

    def test_inner_blank_lines_kept(self):
        html = "<pre><code>a\n\nb</code></pre>"

        self.assertEqual(trim_code_blocks(html), html)


class EmptyHeadingTest(TestCase):
    def test_image_only_heading_becomes_paragraph(self):
        from blog.utils.content import prepare_content

        html = prepare_content(
            '<h2><a href="/ebooks/x/"><img src="https://res.cloudinary.com/a.webp" alt="Banner"></a></h2>'
            "<h2>Título de verdade</h2><h3>&nbsp;</h3>"
        )

        self.assertIn('<p><a href="/ebooks/x/"><img', html)
        self.assertIn("<h2>Título de verdade</h2>", html)
        self.assertNotIn("<h3>", html)
        self.assertEqual(html.count("<h2"), 1)
