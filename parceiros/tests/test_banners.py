from datetime import timedelta
from io import BytesIO
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from PIL import Image

from blog.models import Category, Post
from parceiros.models import Banner
from parceiros.selectors import MAX_SLIDES, get_banners_for_post, get_carousel_banners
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

    def test_goes_before_next_heading_not_mid_sentence(self):
        # Caso real: o 3º parágrafo termina em "como:" e o exemplo vem depois.
        html = (
            "<p>1</p><p>2</p><p>Comandos como:</p><pre><code>pwd</code></pre>"
            "<p>pareciam palavras.</p><h2>Próxima seção</h2><p>5</p>"
        )
        result = insert_after_paragraph(html, "[X]")

        self.assertIn("<p>pareciam palavras.</p>[X]<h2>Próxima seção</h2>", result)
        self.assertIn("<p>Comandos como:</p><pre>", result)

    def test_heading_before_third_paragraph_is_ignored(self):
        html = "<h2>Intro</h2><p>1</p><p>2</p><p>3</p><h2>Seção</h2>"
        self.assertIn("<p>3</p>[X]<h2>Seção</h2>", insert_after_paragraph(html, "[X]"))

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

        self.assertEqual(self.choose(), {"top": [top], "sidebar": side})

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

        self.assertContains(response, 'class="vitrine')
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


# ======================================================
# CARROSSEL (TOPO / VITRINE)
# ======================================================
def make_top(**kwargs):
    kwargs.setdefault("image", png(1500, 375))
    kwargs.setdefault("image_mobile", png(800, 500, "m.png"))
    return make_banner(position=Banner.Position.TOP, **kwargs)


class CarouselSelectionTest(TestCase):
    def setUp(self):
        self.python = Category.objects.create(name="Python")
        self.hardware = Category.objects.create(name="Hardware")

    def test_post_top_is_ordered_list_capped(self):
        post = make_post(self.python)
        pinned = make_top(name="Fixado", posts=[post])
        category = make_top(name="Categoria", categories=[self.python])
        for i in range(6):
            make_top(name=f"Geral {i}")

        top = get_banners_for_post(post, "pt-br")["top"]

        self.assertEqual(len(top), MAX_SLIDES)
        self.assertEqual(top[:2], [pinned, category])

    def test_list_pages_use_only_general_banners(self):
        general = make_top(name="Geral")
        make_top(name="Python", categories=[self.python])
        make_top(name="Fixado", posts=[make_post(self.python)])

        self.assertEqual(get_carousel_banners("pt-br"), [general])

    def test_category_page_gets_its_banners_first(self):
        general = make_top(name="Geral", priority=9)
        python = make_top(name="Python", categories=[self.python])
        make_top(name="Hardware", categories=[self.hardware])

        self.assertEqual(get_carousel_banners("pt-br", category=self.python), [python, general])

    def test_ratio_warnings(self):
        good = make_top()
        self.assertEqual(good.ratio_warnings(), [])

        wrong = make_top(image=png(728, 90), image_mobile=None)
        warnings = wrong.ratio_warnings()
        self.assertEqual(len(warnings), 2)
        self.assertIn("728×90", warnings[0])

        self.assertEqual(make_banner(image=png(728, 90)).ratio_warnings(), [])


class CarouselRenderingTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Python")
        self.post = make_post(self.category)

    def test_single_offer_has_no_controls(self):
        make_top()

        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, 'class="vitrine vitrine--mobile')
        self.assertNotContains(response, "data-vitrine-dot")
        self.assertNotContains(response, "vitrine.js")

    def test_several_offers_rotate(self):
        for i in range(3):
            make_top(name=f"Oferta {i}")

        response = self.client.get(self.post.get_absolute_url())

        self.assertContains(response, "data-vitrine-dot", count=3)
        self.assertContains(response, "vitrine.js")
        self.assertContains(response, 'data-affiliate="banner_top"', count=3)
        self.assertContains(response, 'loading="eager"', count=1)

    def test_no_mobile_class_when_an_offer_lacks_mobile_image(self):
        make_top(name="Com celular")
        make_top(name="Sem celular", image_mobile=None)

        response = self.client.get(self.post.get_absolute_url())

        self.assertNotContains(response, "vitrine--mobile")

    def test_list_pages_show_carousel(self):
        make_top(name="Geral")
        make_top(name="Da categoria", categories=[self.category])

        home = self.client.get("/")
        blog = self.client.get("/blog/")
        category = self.client.get(self.category.get_absolute_url())

        self.assertContains(home, 'data-affiliate="vitrine_home"', count=1)
        self.assertContains(blog, 'data-affiliate="vitrine_blog"', count=1)
        self.assertContains(category, 'data-affiliate="vitrine_categoria"', count=2)

        html = home.content.decode()
        self.assertLess(html.index("hero"), html.index('class="vitrine'))

    def test_no_carousel_markup_without_offers(self):
        for url in ["/", "/blog/", self.category.get_absolute_url()]:
            self.assertNotContains(self.client.get(url), "vitrine", msg_prefix=url)


# ======================================================
# IMAGENS RESPONSIVAS
# ======================================================
class ResponsiveImageTest(TestCase):
    URL = "https://res.cloudinary.com/demo/image/upload/v1/media/parceiros/x"

    def test_resize_url_adds_cloudinary_transform(self):
        from parceiros.templatetags.parceiros import resize_url

        self.assertEqual(
            resize_url(self.URL, 800),
            "https://res.cloudinary.com/demo/image/upload/c_limit,f_auto,q_auto,w_800/v1/media/parceiros/x",
        )

    def test_resize_url_keeps_local_media(self):
        from parceiros.templatetags.parceiros import resize_url

        self.assertEqual(resize_url("/media/parceiros/x.png", 800), "/media/parceiros/x.png")

    def test_srcset_stops_at_original_width(self):
        from types import SimpleNamespace

        from parceiros.templatetags.parceiros import image_srcset

        srcset = image_srcset(SimpleNamespace(url=self.URL), 1500)
        widths = [part.split()[-1] for part in srcset.split(", ")]
        self.assertEqual(widths, ["400w", "800w", "1200w", "1500w"])

        big = image_srcset(SimpleNamespace(url=self.URL), 3000)
        self.assertEqual(big.count("1600w"), 1)

    def test_srcset_empty_outside_cloudinary(self):
        from types import SimpleNamespace

        from parceiros.templatetags.parceiros import image_srcset

        self.assertEqual(image_srcset(SimpleNamespace(url="/media/x.png"), 1500), "")
