from datetime import timedelta
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from PIL import Image

from blog.models import Category, Post, PostTranslation
from parceiros.models import Banner
from parceiros.selectors import get_banners_for_post
from parceiros.utils import insert_after_paragraph

CONTENT = "".join(f"<p>Parágrafo {i}</p>" for i in range(1, 6))


def png(width=728, height=90, name="b.png"):
    buffer = BytesIO()
    Image.new("RGB", (width, height), "orange").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def make_banner(**kwargs):
    categories = kwargs.pop("categories", [])
    posts = kwargs.pop("posts", [])
    defaults = {
        "name": "Banner",
        "image": png(),
        "alt_text": "Oferta",
        "url": "https://amzn.to/abc",
        "position": Banner.Position.CONTENT,
    }
    defaults.update(kwargs)
    banner = Banner.objects.create(**defaults)
    banner.categories.set(categories)
    banner.posts.set(posts)
    return banner


def make_post(category, **kwargs):
    defaults = {
        "title": f"Post {Post.objects.count()}",
        "content": CONTENT,
        "category": category,
        "status": Post.Status.PUBLISHED,
        "published_at": timezone.now(),
    }
    defaults.update(kwargs)
    return Post.objects.create(**defaults)


# ======================================================
# INSERÇÃO NO MEIO DO TEXTO
# ======================================================
class InsertAfterParagraphTest(SimpleTestCase):
    def test_inserted_after_third_paragraph(self):
        result = insert_after_paragraph(CONTENT, "[X]")

        self.assertIn("<p>Parágrafo 3</p>[X]<p>Parágrafo 4</p>", result)

    def test_nested_paragraphs_do_not_count(self):
        html = (
            "<p>1</p><blockquote><p>citação</p></blockquote>"
            "<ul><li><p>item</p></li></ul><p>2</p><p>3</p><p>4</p>"
        )

        result = insert_after_paragraph(html, "[X]")

        self.assertIn("<p>3</p>[X]<p>4</p>", result)

    def test_void_tags_and_comments_are_ignored(self):
        html = '<p>1<br>a<img src="x"></p><!-- <p> --><p>2</p><p>3</p><p>4</p>'

        self.assertIn("<p>3</p>[X]", insert_after_paragraph(html, "[X]"))

    def test_short_text_gets_banner_at_end(self):
        self.assertEqual(insert_after_paragraph("<p>1</p>", "[X]"), "<p>1</p>[X]")

    def test_no_snippet_keeps_html(self):
        self.assertEqual(insert_after_paragraph(CONTENT, ""), CONTENT)


# ======================================================
# ESCOLHA DO BANNER
# ======================================================
class BannerSelectionTest(TestCase):
    def setUp(self):
        self.python = Category.objects.create(name="Python")
        self.hardware = Category.objects.create(name="Hardware")
        self.post = make_post(self.python)

    def choose(self, language="pt-br"):
        return get_banners_for_post(self.post, language)

    def test_image_dimensions_are_saved(self):
        banner = make_banner(image=png(300, 250))

        self.assertEqual((banner.image_width, banner.image_height), (300, 250))

    def test_pinned_beats_category_beats_general(self):
        general = make_banner(name="Geral", priority=9)
        category = make_banner(name="Categoria", categories=[self.python])
        self.assertEqual(self.choose()["content"], category)

        pinned = make_banner(name="Fixado", posts=[self.post])
        self.assertEqual(self.choose()["content"], pinned)

        category.delete()
        pinned.delete()
        self.assertEqual(self.choose()["content"], general)

    def test_other_category_and_other_post_are_ignored(self):
        make_banner(categories=[self.hardware])
        make_banner(posts=[make_post(self.hardware)])

        self.assertEqual(self.choose(), {})

    def test_priority_breaks_ties(self):
        make_banner(name="Baixa", priority=1)
        high = make_banner(name="Alta", priority=5)

        self.assertEqual(self.choose()["content"], high)

    def test_one_banner_per_position(self):
        top = make_banner(position=Banner.Position.TOP)
        side = make_banner(position=Banner.Position.SIDEBAR)

        self.assertEqual(self.choose(), {"top": top, "sidebar": side})

    def test_inactive_and_out_of_period_are_hidden(self):
        now = timezone.now()
        make_banner(is_active=False)
        make_banner(starts_at=now + timedelta(days=1))
        make_banner(ends_at=now - timedelta(days=1))

        self.assertEqual(self.choose(), {})

        current = make_banner(starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1))
        self.assertEqual(self.choose()["content"], current)

    def test_language_filter(self):
        pt = make_banner(name="Amazon BR", language="pt-br")

        self.assertEqual(self.choose("pt-br")["content"], pt)
        self.assertEqual(self.choose("en"), {})

        everywhere = make_banner(name="Todos")
        self.assertEqual(self.choose("en")["content"], everywhere)


# ======================================================
# EXIBIÇÃO NO ARTIGO
# ======================================================
class BannerRenderingTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Python")
        self.post = make_post(self.category)

    def test_three_positions_rendered(self):
        make_banner(name="Topo", position=Banner.Position.TOP, alt_text="Topo X")
        make_banner(name="Meio", position=Banner.Position.CONTENT, alt_text="Meio X")
        make_banner(
            name="Lateral", position=Banner.Position.SIDEBAR, alt_text="Lateral X", image=png(300, 600)
        )

        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, "recomendacao--top")
        self.assertContains(response, "recomendacao--sidebar")
        self.assertRegex(response.content.decode(), r'width="300"\s+height="600"')
        self.assertContains(response, 'rel="sponsored nofollow noopener"', count=3)
        self.assertContains(response, 'data-affiliate="banner_content"')
        self.assertContains(response, 'data-partner="meio"')
        self.assertContains(response, "affiliate-disclosure")

        html = response.content.decode()
        middle = html.index("recomendacao--content")
        self.assertLess(html.index("<p>Parágrafo 3</p>"), middle)
        self.assertLess(middle, html.index("<p>Parágrafo 4</p>"))

    def test_mobile_image_uses_picture_source(self):
        make_banner(image_mobile=png(320, 100, "m.png"))

        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, '<source\n                media="(max-width: 767px)"')
        self.assertContains(response, 'width="320"')

    def test_no_banner_no_markup(self):
        response = self.client.get(self.post.get_absolute_url())

        self.assertNotContains(response, "recomendacao")
        self.assertNotContains(response, "affiliate-disclosure")

    def test_translation_uses_original_category(self):
        PostTranslation.objects.create(
            post=self.post, language="en", title="Hi", slug="hi", content=CONTENT
        )
        make_banner(name="Global", categories=[self.category], language="en")

        response = self.client.get("/en/posts/hi/")

        self.assertContains(response, "recomendacao--content")


# ======================================================
# CACHE E ADMIN
# ======================================================
class BannerCacheAndAdminTest(TestCase):
    def test_saving_banner_clears_cache(self):
        with mock.patch("blog.signals.cache.clear") as clear:
            with self.captureOnCommitCallbacks(execute=True):
                make_banner()

        self.assertTrue(clear.called)

    def test_admin_pages_load(self):
        admin = get_user_model().objects.create_superuser("adm", "adm@example.com", "x")
        self.client.force_login(admin)
        banner = make_banner(categories=[Category.objects.create(name="Python")])

        for url in [
            "/admin/parceiros/banner/",
            "/admin/parceiros/banner/add/",
            f"/admin/parceiros/banner/{banner.pk}/change/",
        ]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_admin_warns_when_banner_is_not_live(self):
        admin = get_user_model().objects.create_superuser("adm2", "adm2@example.com", "x")
        self.client.force_login(admin)
        banner = make_banner(name="Expirado")
        past = timezone.localtime(timezone.now() - timedelta(days=1))

        response = self.client.post(
            f"/admin/parceiros/banner/{banner.pk}/change/",
            {
                "name": "Expirado",
                "platform": "amazon",
                "is_active": "on",
                "alt_text": "Oferta",
                "url": "https://amzn.to/abc",
                "position": "content",
                "language": "",
                "priority": "0",
                "ends_at_0": past.strftime("%d/%m/%Y"),
                "ends_at_1": past.strftime("%H:%M:%S"),
            },
            follow=True,
        )

        self.assertContains(response, "não aparece no site agora")

    def test_end_before_start_is_invalid(self):
        from django.core.exceptions import ValidationError

        now = timezone.now()
        banner = Banner(starts_at=now, ends_at=now - timedelta(hours=1))

        with self.assertRaises(ValidationError):
            banner.clean()
