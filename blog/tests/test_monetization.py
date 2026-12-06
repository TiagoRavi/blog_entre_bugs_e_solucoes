import json
import re

from django.test import TestCase, override_settings
from django.utils import timezone

from blog.models import CTA, FAQ, Category, Post

ADSENSE_ID = "ca-pub-1234567890"
GA_ID = "G-TESTE123"


def make_post(**kwargs):
    category = kwargs.pop("category", None) or Category.objects.create(
        name=f"Cat {Post.objects.count()}"
    )
    defaults = {
        "title": "Melhor teclado para programar",
        "content": "<p>Conteúdo do artigo</p>",
        "category": category,
        "status": Post.Status.PUBLISHED,
        "published_at": timezone.now(),
    }
    defaults.update(kwargs)
    return Post.objects.create(**defaults)


def extract_json_ld(html):
    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>',
        html,
        re.S,
    )
    return json.loads(match.group(1)) if match else None


# ======================================================
# SCRIPTS DE ANÚNCIO E ANALYTICS
# ======================================================
class AdsAndAnalyticsScriptsTest(TestCase):
    def test_no_ads_or_analytics_without_ids(self):
        response = self.client.get("/blog/")

        self.assertNotContains(response, "adsbygoogle.js")
        self.assertNotContains(response, "googletagmanager.com")

    @override_settings(ADSENSE_CLIENT_ID=ADSENSE_ID, GA_MEASUREMENT_ID=GA_ID)
    def test_scripts_loaded_when_ids_configured(self):
        response = self.client.get("/blog/")

        self.assertContains(response, f"adsbygoogle.js?client={ADSENSE_ID}")
        self.assertContains(response, f"gtag/js?id={GA_ID}")
        # Sem gtag('config') o GA4 não registra visualizações.
        # (escapejs troca "-" por -, que o JS lê como "-")
        self.assertContains(response, "gtag('config', 'G\\u002DTESTE123')")
        self.assertContains(response, "'consent', 'default'")


# ======================================================
# ADS.TXT
# ======================================================
class AdsTxtTest(TestCase):
    @override_settings(ADSENSE_CLIENT_ID=ADSENSE_ID)
    def test_ads_txt_uses_publisher_id(self):
        response = self.client.get("/ads.txt")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/plain")
        self.assertEqual(
            response.content.decode().strip(),
            "google.com, pub-1234567890, DIRECT, f08c47fec0942fa0",
        )

    def test_ads_txt_empty_without_client_id(self):
        response = self.client.get("/ads.txt")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"")


# ======================================================
# BLOCOS DE ANÚNCIO
# ======================================================
class AdSlotTest(TestCase):
    def setUp(self):
        self.post = make_post()

    @override_settings(
        ADSENSE_CLIENT_ID=ADSENSE_ID,
        ADSENSE_SLOTS={"post_content": "111", "post_sidebar": "", "post_list": ""},
    )
    def test_slot_rendered_only_when_configured(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, 'data-ad-slot="111"', count=1)
        self.assertContains(response, 'data-ad-layout="in-article"')
        self.assertNotContains(response, "ad-slot--post_sidebar")

    @override_settings(
        ADSENSE_CLIENT_ID="",
        ADSENSE_SLOTS={"post_content": "111", "post_sidebar": "222", "post_list": ""},
    )
    def test_no_slot_without_client_id(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertNotContains(response, "data-ad-slot")


# ======================================================
# AFILIADOS
# ======================================================
class AffiliateTest(TestCase):
    def test_disclosure_shown_only_when_flagged(self):
        with_links = make_post(title="Com afiliado", has_affiliate_links=True)
        without_links = make_post(title="Sem afiliado")

        response = self.client.get(with_links.get_absolute_url())
        self.assertContains(response, "affiliate-disclosure")

        response = self.client.get(without_links.get_absolute_url())
        self.assertNotContains(response, "affiliate-disclosure")

    def test_affiliate_cta_gets_sponsored_rel(self):
        post = make_post()
        cta = CTA.objects.create(
            title="Teclado recomendado",
            url="https://amzn.to/exemplo",
            anchor_text="Ver preço",
            is_affiliate=True,
        )
        post.ctas.add(cta)

        response = self.client.get(post.get_absolute_url())

        self.assertContains(
            response,
            'rel="sponsored nofollow noopener noreferrer"',
        )
        self.assertContains(response, 'data-affiliate="cta"')
        self.assertContains(response, "Link de afiliado")

    def test_regular_cta_is_not_sponsored(self):
        post = make_post()
        cta = CTA.objects.create(
            title="Leia também",
            url="https://entrebugsesolucoes.com.br/posts/outro/",
            anchor_text="Ler",
            open_in_new_tab=False,
        )
        post.ctas.add(cta)

        response = self.client.get(post.get_absolute_url())

        self.assertNotContains(response, "sponsored")

    def test_cta_link_rel_property(self):
        cta = CTA(is_affiliate=True, open_in_new_tab=False)
        self.assertEqual(cta.link_rel, "sponsored nofollow")

        cta = CTA(is_affiliate=False, open_in_new_tab=True)
        self.assertEqual(cta.link_rel, "noopener noreferrer")


# ======================================================
# DADOS ESTRUTURADOS
# ======================================================
class StructuredDataTest(TestCase):
    def test_blogposting_json_ld(self):
        post = make_post(excerpt="Resumo do artigo")

        response = self.client.get(post.get_absolute_url())
        data = extract_json_ld(response.content.decode())

        self.assertEqual(data[0]["@type"], "BlogPosting")
        self.assertEqual(data[0]["headline"], post.title)
        self.assertEqual(data[0]["description"], "Resumo do artigo")
        self.assertTrue(data[0]["url"].endswith(f"/posts/{post.slug}/"))
        self.assertIn("datePublished", data[0])

    def test_faq_json_ld_and_script_escape(self):
        post = make_post()
        FAQ.objects.create(
            post=post,
            question="Funciona?</script><script>alert(1)</script>",
            answer="<p>Sim</p>",
        )

        response = self.client.get(post.get_absolute_url())
        html = response.content.decode()
        data = extract_json_ld(html)

        self.assertEqual(data[1]["@type"], "FAQPage")
        self.assertEqual(data[1]["mainEntity"][0]["acceptedAnswer"]["text"], "Sim")
        self.assertNotIn("<script>alert(1)", html)


# ======================================================
# CACHE E PRIVACIDADE
# ======================================================
class CacheablePagesTest(TestCase):
    """
    Páginas públicas não podem conter token CSRF: ele faz a resposta
    variar por cookie (cache inútil) e vazava para a Brevo.
    """

    def test_public_pages_do_not_vary_on_cookie(self):
        post = make_post()

        for url in ["/", "/blog/", "/contato/", post.get_absolute_url()]:
            response = self.client.get(url)

            self.assertEqual(response.status_code, 200, url)
            self.assertNotIn("Cookie", response.get("Vary", ""), url)
            self.assertNotContains(response, "csrfmiddlewaretoken")

    def test_video_is_never_embedded_server_side(self):
        post = make_post(youtube_video_id="dQw4w9WgXcQ")
        self.client.cookies["cookie_consent"] = "accepted"

        response = self.client.get(post.get_absolute_url())

        self.assertNotContains(response, "<iframe")
        self.assertContains(response, 'data-video-id="dQw4w9WgXcQ"')
