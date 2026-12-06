from unittest import mock

from django.test import TestCase
from django.utils import translation

from ebooks.models import Ebook, EbookCategory


def make_ebook(category, slug, **kwargs):
    defaults = {
        "category": category,
        "title": slug.replace("-", " ").title(),
        "slug": slug,
        "short_description": "Descrição",
        "cover": f"ebooks/covers/{slug}.png",
        "is_published": True,
    }
    defaults.update(kwargs)
    return Ebook.objects.create(**defaults)


class HomeHeroTest(TestCase):
    def setUp(self):
        self.category = EbookCategory.objects.create(name="Python", slug="python")

    def test_hero_promotes_ebook_library(self):
        response = self.client.get("/")

        self.assertContains(response, 'href="/ebooks/"')
        self.assertContains(response, 'data-cta="hero_ebooks"')
        self.assertContains(response, "Biblioteca de ebooks")

    def test_hero_shows_latest_covers_and_remaining_count(self):
        for i in range(5):
            make_ebook(self.category, f"ebook-{i}")
        make_ebook(self.category, "rascunho", is_published=False)

        response = self.client.get("/")

        self.assertEqual(len(response.context["hero_ebooks"]), 3)
        self.assertContains(response, 'class="hero-ebook"', count=3)
        self.assertContains(response, "+2")
        self.assertNotContains(response, "/ebooks/python/rascunho/")

    def test_hero_without_ebooks_keeps_button(self):
        response = self.client.get("/")

        self.assertNotContains(response, 'class="hero-ebooks"')
        self.assertContains(response, "Ver biblioteca de ebooks")

    def test_hero_translated_in_english(self):
        response = self.client.get("/en/")

        self.assertContains(response, "Browse the ebook library")
        self.assertContains(response, "Learn programming")

    def test_old_ebooks_section_removed_from_home(self):
        response = self.client.get("/")

        self.assertNotContains(response, "home-ebooks-cta")


class EbookCacheInvalidationTest(TestCase):
    @mock.patch("blog.signals.clear_public_cache")
    def test_saving_ebook_clears_public_cache(self, clear):
        category = EbookCategory.objects.create(name="Django", slug="django")

        with self.captureOnCommitCallbacks(execute=True):
            make_ebook(category, "novo-ebook")

        self.assertTrue(clear.called)

    def tearDown(self):
        translation.activate("pt-br")
