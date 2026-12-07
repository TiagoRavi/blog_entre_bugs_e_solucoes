import cloudinary
from cloudinary import CloudinaryResource
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from blog.models import Category, Post
from blog.templatetags.cloudinary_extras import cloudinary_image, cloudinary_srcset
from blog.utils.text import reading_minutes


class ReadingMinutesTest(SimpleTestCase):
    def test_minimum_is_one_minute(self):
        self.assertEqual(reading_minutes("<p>curto</p>"), 1)

    def test_counts_words_without_html(self):
        html = "<p>" + "palavra " * 1000 + "</p>"

        self.assertEqual(reading_minutes(html), 5)


class CloudinaryPadTest(SimpleTestCase):
    def setUp(self):
        config = cloudinary.config()
        previous = config.cloud_name
        config.cloud_name = "demo"
        self.addCleanup(setattr, config, "cloud_name", previous)
        self.resource = CloudinaryResource("arte")

    def test_pad_keeps_whole_image(self):
        url = cloudinary_image(self.resource, 480, 320, "pad")

        self.assertIn("c_pad", url)
        self.assertIn("b_auto", url)
        self.assertNotIn("g_auto", url)

    def test_fill_still_default(self):
        url = cloudinary_image(self.resource, 1200, 630)

        self.assertIn("c_fill", url)
        self.assertIn("g_auto", url)

    def test_srcset_uses_ratio(self):
        srcset = cloudinary_srcset(self.resource, "480,800", "1.5", "pad")

        self.assertIn("h_320", srcset)
        self.assertIn("h_533", srcset)
        self.assertIn("800w", srcset)


class PostCardTest(TestCase):
    def test_card_meta_shows_category_date_and_reading_time(self):
        category = Category.objects.create(name="Python")
        Post.objects.create(
            title="Card",
            content="<p>" + "palavra " * 600 + "</p>",
            category=category,
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        response = self.client.get("/blog/")

        self.assertContains(response, '<span class="post-card-category">Python</span>')
        self.assertContains(response, "3 min de leitura")
        self.assertContains(response, '<h2 class="post-card-title">Card</h2>')
