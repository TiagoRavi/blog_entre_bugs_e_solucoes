from django.test import TestCase

from .language import PAGE_ROUTES

# Páginas exigidas pelo AdSense (sobre, contato, privacidade) e demais
# páginas institucionais, nos três idiomas.
PAGE_URLS = [
    "/sobre/",
    "/about-author/",
    "/contato/",
    "/politica-de-privacidade/",
    "/termos-de-uso/",
    "/disclaimer/",
    "/en/about/",
    "/en/about-author/",
    "/en/contact/",
    "/en/privacy-policy/",
    "/en/terms-of-use/",
    "/en/disclaimer/",
    "/es/acerca-de/",
    "/es/sobre-el-autor/",
    "/es/contacto/",
    "/es/politica-de-privacidad/",
    "/es/terminos-de-uso/",
    "/es/descargo-de-responsabilidad/",
]


class InstitutionalPagesTest(TestCase):
    def test_all_pages_render(self):
        for url in PAGE_URLS:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_every_page_has_route_in_three_languages(self):
        for name, routes in PAGE_ROUTES.items():
            with self.subTest(page=name):
                self.assertEqual(set(routes), {"pt-br", "en", "es"})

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
