from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from blog.models import Category, Post
from blog.utils.text import html_to_text, legacy_excerpt, make_excerpt

CONTENT = "<h2>O erro</h2><p>Acontece quando o módulo não está no ambiente.</p><h2>A solução</h2><p>Ative o venv correto.</p>"


class HtmlToTextTest(SimpleTestCase):
    def test_blocks_are_separated_by_space(self):
        self.assertEqual(
            html_to_text(CONTENT),
            "O erro Acontece quando o módulo não está no ambiente. "
            "A solução Ative o venv correto.",
        )

    def test_inline_tags_do_not_split_words(self):
        self.assertEqual(html_to_text("<p>Py<strong>thon</strong> &amp; Django</p>"), "Python & Django")

    def test_excerpt_is_truncated(self):
        self.assertLessEqual(len(make_excerpt("<p>" + "palavra " * 100 + "</p>")), 155)


class PostExcerptTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Python")

    def create_post(self, **kwargs):
        defaults = {
            "title": "Post",
            "content": CONTENT,
            "category": self.category,
            "status": Post.Status.PUBLISHED,
            "published_at": timezone.now(),
        }
        defaults.update(kwargs)
        return Post.objects.create(**defaults)

    def test_auto_excerpt_has_no_glued_words(self):
        post = self.create_post()

        self.assertIn("O erro Acontece", post.excerpt)
        self.assertNotIn("erroAcontece", post.excerpt)

    def test_regenerate_command_dry_run_and_apply(self):
        post = self.create_post(title="Antigo")
        # Simula um resumo gerado pelo algoritmo antigo.
        Post.objects.filter(pk=post.pk).update(excerpt=legacy_excerpt(CONTENT))
        manual = self.create_post(title="Manual", excerpt="Resumo escrito à mão.")

        out = StringIO()
        call_command("regenerate_excerpts", stdout=out)
        post.refresh_from_db()
        self.assertIn("erroAcontece", post.excerpt)  # dry-run não grava
        self.assertIn("1 resumo(s) seriam atualizados", out.getvalue())

        call_command("regenerate_excerpts", "--apply", stdout=StringIO())
        post.refresh_from_db()
        manual.refresh_from_db()
        self.assertIn("O erro Acontece", post.excerpt)
        self.assertEqual(manual.excerpt, "Resumo escrito à mão.")
