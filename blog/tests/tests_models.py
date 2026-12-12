from django.test import TestCase
from django.contrib.auth import get_user_model
from django.utils import timezone

from blog.models import Post, Category
from blog.selectors import get_related_video_posts


User = get_user_model()


class PostModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            password="123456",
        )
        self.category = Category.objects.create(name="Django")

    def test_publish_sets_status_and_date(self):
        post = Post.objects.create(
            title="Meu Post",
            content="Conteúdo",
            author=self.user,
            category=self.category,
        )

        post.publish()

        self.assertEqual(post.status, Post.Status.PUBLISHED)
        self.assertIsNotNone(post.published_at)

    def test_unpublish_resets_status_and_date(self):
        post = Post.objects.create(
            title="Outro Post",
            content="Conteúdo",
            author=self.user,
            category=self.category,
            status=Post.Status.PUBLISHED,
        )

        post.unpublish()

        self.assertEqual(post.status, Post.Status.DRAFT)
        self.assertIsNone(post.published_at)


User = get_user_model()


class PostYouTubeTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="tiago",
            password="123456",
        )
        self.category = Category.objects.create(
            name="Python",
        )

    def test_youtube_url_is_normalized_to_id(self):
        post = Post.objects.create(
            title="Post com vídeo",
            author=self.user,
            category=self.category,
            content="<p>Conteúdo</p>",
            youtube_video_id="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        post.refresh_from_db()

        self.assertEqual(post.youtube_video_id, "dQw4w9WgXcQ")

    def test_invalid_youtube_url_results_in_null(self):
        post = Post.objects.create(
            title="Post inválido",
            author=self.user,
            category=self.category,
            content="<p>Conteúdo</p>",
            youtube_video_id="https://google.com",
        )

        post.refresh_from_db()

        self.assertIsNone(post.youtube_video_id)


User = get_user_model()


class RelatedVideoPostsSelectorTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="editor",
            password="123456",
        )
        self.category = Category.objects.create(name="Django")

        self.main_post = Post.objects.create(
            title="Post principal",
            author=self.user,
            category=self.category,
            content="<p>Main</p>",
            youtube_video_id="dQw4w9WgXcQ",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        self.related_post = Post.objects.create(
            title="Post relacionado",
            author=self.user,
            category=self.category,
            content="<p>Relacionado</p>",
            youtube_video_id="abc123xyz00",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        self.draft_post = Post.objects.create(
            title="Rascunho",
            author=self.user,
            category=self.category,
            content="<p>Draft</p>",
            youtube_video_id="draftvideo1",
            status=Post.Status.DRAFT,
        )

    def test_returns_only_published_posts_with_video(self):
        result = get_related_video_posts(self.main_post)

        self.assertIn(self.related_post, result)
        self.assertNotIn(self.main_post, result)
        self.assertNotIn(self.draft_post, result)

class FAQAdminInlineTest(TestCase):
    """FAQ preenchida junto com um artigo novo, como no admin."""

    def formset_data(self):
        return {
            "faqs-TOTAL_FORMS": "1",
            "faqs-INITIAL_FORMS": "0",
            "faqs-0-question": "Por que int('5.0') dá erro?",
            "faqs-0-answer": "Converta antes com float().",
            "faqs-0-order": "0",
        }

    def test_new_post_accepts_faq(self):
        from django.forms import inlineformset_factory

        from blog.models import FAQ, Category, Post

        FAQFormSet = inlineformset_factory(
            Post, FAQ, fk_name="post", fields=("question", "answer", "order")
        )
        post = Post(title="Novo", content="<p>x</p>", category=Category.objects.create(name="Python"))

        formset = FAQFormSet(self.formset_data(), instance=post, prefix="faqs")
        self.assertTrue(formset.is_valid(), formset.errors)

        post.save()
        formset.instance = post
        formset.save()
        self.assertEqual(post.faqs.count(), 1)

    def test_faq_cannot_belong_to_both(self):
        from django.core.exceptions import ValidationError

        from blog.models import FAQ, Category, Post, PostTranslation

        post = Post.objects.create(title="A", content="<p>x</p>", category=Category.objects.create(name="Web"))
        translation = PostTranslation.objects.create(
            post=post, language="en", title="A", slug="a-en", content="<p>x</p>"
        )
        faq = FAQ(post=post, translation=translation, question="q", answer="a")
        with self.assertRaises(ValidationError):
            faq.clean()
