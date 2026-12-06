from decimal import Decimal

from django.test import TestCase

from ebooks.models import Ebook, EbookCategory


class EbookTestMixin:
    def setUp(self):
        self.category = EbookCategory.objects.create(
            name="Python",
            slug="python",
        )
        self.free = Ebook.objects.create(
            category=self.category,
            title="Python do zero",
            slug="python-do-zero",
            short_description="Guia gratuito de Python.",
            cover="ebooks/covers/python.png",
            google_drive_url="https://drive.google.com/file/d/abc/view",
            is_published=True,
        )
        self.paid = Ebook.objects.create(
            category=self.category,
            title="Django avançado",
            slug="django-avancado",
            short_description="Ebook pago.",
            cover="ebooks/covers/django.png",
            original_price=Decimal("100.00"),
            sale_price=Decimal("75.00"),
            purchase_url="https://go.hotmart.com/exemplo",
            purchase_is_affiliate=True,
            is_published=True,
        )
        self.draft = Ebook.objects.create(
            category=self.category,
            title="Rascunho",
            slug="rascunho",
            short_description="Não publicado.",
            cover="ebooks/covers/x.png",
        )


class EbookModelTest(EbookTestMixin, TestCase):
    def test_discount(self):
        self.assertTrue(self.paid.has_discount)
        self.assertEqual(self.paid.discount_percentage, 25)
        self.assertFalse(self.free.has_discount)
        self.assertEqual(self.free.discount_percentage, 0)

    def test_absolute_url(self):
        self.assertEqual(
            self.free.get_absolute_url(),
            "/ebooks/python/python-do-zero/",
        )


class EbookViewsTest(EbookTestMixin, TestCase):
    def test_index_lists_published_only(self):
        response = self.client.get("/ebooks/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Python do zero")
        self.assertNotContains(response, "Rascunho")

    def test_category_page(self):
        response = self.client.get("/ebooks/python/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Django avançado")

    def test_inactive_category_returns_404(self):
        self.category.is_active = False
        self.category.save()

        self.assertEqual(self.client.get("/ebooks/python/").status_code, 404)
        self.assertEqual(
            self.client.get(self.free.get_absolute_url()).status_code,
            404,
        )

    def test_draft_returns_404(self):
        response = self.client.get(self.draft.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_detail_has_meta_description(self):
        response = self.client.get(self.free.get_absolute_url())

        self.assertContains(
            response,
            '<meta\n        name="description"\n        content="Guia gratuito de Python."',
        )
        self.assertContains(response, 'data-ebook-download="python-do-zero"')

    def test_affiliate_purchase_link_is_sponsored(self):
        response = self.client.get(self.paid.get_absolute_url())

        self.assertContains(response, 'rel="sponsored nofollow noopener noreferrer"')
        self.assertContains(response, "Link de afiliado")

    def test_own_purchase_link_is_not_sponsored(self):
        self.paid.purchase_is_affiliate = False
        self.paid.save()

        response = self.client.get(self.paid.get_absolute_url())

        self.assertNotContains(response, "sponsored")

    def test_download_redirects_to_drive(self):
        response = self.client.get("/ebooks/python/python-do-zero/download/")

        self.assertRedirects(
            response,
            self.free.google_drive_url,
            fetch_redirect_response=False,
        )

    def test_download_without_drive_url_goes_back_to_detail(self):
        response = self.client.get("/ebooks/python/django-avancado/download/")

        self.assertRedirects(
            response,
            self.paid.get_absolute_url(),
            fetch_redirect_response=False,
        )
