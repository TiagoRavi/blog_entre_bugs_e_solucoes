from django.core.cache import cache
from django.core.management.base import BaseCommand

from blog.models import Post
from blog.utils.text import legacy_excerpt, make_excerpt


class Command(BaseCommand):
    help = (
        "Regera os resumos automáticos que ficaram com palavras grudadas "
        '(ex.: "O erroAcontece"). Resumos escritos à mão não são alterados. '
        "Sem --apply, só mostra o que mudaria."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Grava as alterações (sem isso, apenas lista).",
        )

    def handle(self, *args, **options):
        apply = options["apply"]
        changed = 0

        for post in Post.objects.only("pk", "title", "excerpt", "content"):
            # Só mexe em resumos idênticos ao que o algoritmo antigo gerou.
            if not post.excerpt or post.excerpt != legacy_excerpt(post.content):
                continue

            new_excerpt = make_excerpt(post.content)

            if new_excerpt == post.excerpt:
                continue

            changed += 1
            self.stdout.write(f"- {post.title}")
            self.stdout.write(f"    antes:  {post.excerpt}")
            self.stdout.write(f"    depois: {new_excerpt}")

            if apply:
                # update() evita signals: sem IndexNow e sem limpar cache a cada post.
                Post.objects.filter(pk=post.pk).update(excerpt=new_excerpt)

        if apply and changed:
            cache.clear()

        verb = "atualizados" if apply else "seriam atualizados (use --apply)"
        self.stdout.write(self.style.SUCCESS(f"{changed} resumo(s) {verb}."))
