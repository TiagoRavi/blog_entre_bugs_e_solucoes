from django.core.management.base import BaseCommand

from blog.signals import clear_public_cache


class Command(BaseCommand):
    """
    Limpa o cache das páginas públicas.

    Roda no entrypoint a cada deploy: sem isso, as páginas em cache
    (cache_page, 15 min) continuam mostrando o HTML da versão anterior.
    """

    help = "Limpa o cache das páginas públicas."

    def handle(self, *args, **options):
        clear_public_cache()
        self.stdout.write(self.style.SUCCESS("Cache limpo."))
