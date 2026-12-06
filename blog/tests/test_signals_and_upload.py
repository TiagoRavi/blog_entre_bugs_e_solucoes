from unittest import mock

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone, translation

from blog.models import Category, Post

User = get_user_model()


class SyncThread:
    """Substitui threading.Thread para rodar o alvo na hora."""

    def __init__(self, target, args=(), daemon=None):
        self.target = target
        self.args = args

    def start(self):
        self.target(*self.args)


# ======================================================
# INDEXNOW
# ======================================================
@mock.patch("blog.signals.threading.Thread", SyncThread)
@mock.patch("blog.signals.submit_to_indexnow")
class IndexNowSignalTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Web")

    def create_post(self, **kwargs):
        defaults = {
            "title": "Post",
            "content": "<p>x</p>",
            "category": self.category,
            "status": Post.Status.PUBLISHED,
            "published_at": timezone.now(),
        }
        defaults.update(kwargs)
        return Post.objects.create(**defaults)

    def test_disabled_in_tests_by_default(self, submit):
        with self.captureOnCommitCallbacks(execute=True):
            self.create_post()

        submit.assert_not_called()

    @override_settings(INDEXNOW_ENABLED=True)
    def test_published_post_is_submitted_after_commit(self, submit):
        with self.captureOnCommitCallbacks(execute=True):
            post = self.create_post(title="Novo post")

        submit.assert_called_once_with([f"/posts/{post.slug}/"])

    @override_settings(INDEXNOW_ENABLED=True)
    def test_url_ignores_active_language(self, submit):
        # Admin aberto com navegador em inglês não pode gerar /en/posts/<slug-pt>/
        with translation.override("en"):
            with self.captureOnCommitCallbacks(execute=True):
                post = self.create_post(title="Post em ingles")

        submit.assert_called_once_with([f"/posts/{post.slug}/"])

    @override_settings(INDEXNOW_ENABLED=True)
    def test_draft_is_not_submitted(self, submit):
        with self.captureOnCommitCallbacks(execute=True):
            self.create_post(status=Post.Status.DRAFT)

        submit.assert_not_called()


# ======================================================
# UPLOAD DO TINYMCE
# ======================================================
class TinyMCEUploadTest(TestCase):
    url = "/tinymce/upload/"

    def setUp(self):
        self.staff = User.objects.create_user(
            username="editor",
            password="senha-forte-123",
            is_staff=True,
        )
        self.reader = User.objects.create_user(
            username="leitor",
            password="senha-forte-123",
        )

    def image(self, content_type="image/png", size=10):
        return SimpleUploadedFile("foto.png", b"x" * size, content_type=content_type)

    def test_get_not_allowed(self):
        self.client.force_login(self.staff)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    def test_anonymous_forbidden(self):
        response = self.client.post(self.url, {"file": self.image()})

        self.assertEqual(response.status_code, 403)

    def test_non_staff_forbidden(self):
        self.client.force_login(self.reader)

        response = self.client.post(self.url, {"file": self.image()})

        self.assertEqual(response.status_code, 403)

    def test_rejects_non_image(self):
        self.client.force_login(self.staff)

        response = self.client.post(
            self.url,
            {"file": self.image(content_type="text/html")},
        )

        self.assertEqual(response.status_code, 400)

    @override_settings(MAX_UPLOAD_SIZE=5)
    def test_rejects_large_file(self):
        self.client.force_login(self.staff)

        response = self.client.post(self.url, {"file": self.image(size=10)})

        self.assertEqual(response.status_code, 400)

    @mock.patch("config.tinymce_upload.upload")
    def test_staff_upload_returns_location(self, upload):
        upload.return_value = {"secure_url": "https://res.cloudinary.com/x.png"}
        self.client.force_login(self.staff)

        response = self.client.post(self.url, {"file": self.image()})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"location": "https://res.cloudinary.com/x.png"}
        )

    @mock.patch("config.tinymce_upload.upload")
    def test_csrf_is_enforced(self, upload):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)

        response = client.post(self.url, {"file": self.image()})

        self.assertEqual(response.status_code, 403)
        upload.assert_not_called()
