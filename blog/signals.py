import threading

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from ebooks.models import Ebook, EbookCategory

from .indexnow import submit_to_indexnow
from .models import Category, Post, PostTranslation


# ======================================================
# CACHE
# ======================================================
def clear_public_cache() -> None:
    """
    Limpa o cache das páginas públicas.

    As chaves do `cache_page` são hashes da URL, então não dá para
    apagar por padrão (ex.: "*posts/slug*"). Como o conteúdo muda
    poucas vezes por dia, limpar tudo é simples e correto.
    """
    cache.clear()


@receiver(post_save, sender=Post)
@receiver(post_delete, sender=Post)
@receiver(post_save, sender=PostTranslation)
@receiver(post_delete, sender=PostTranslation)
@receiver(post_save, sender=Category)
@receiver(post_delete, sender=Category)
@receiver(post_save, sender=Ebook)
@receiver(post_delete, sender=Ebook)
@receiver(post_save, sender=EbookCategory)
@receiver(post_delete, sender=EbookCategory)
def invalidate_cache(sender, **kwargs):
    transaction.on_commit(clear_public_cache)


# ======================================================
# INDEXNOW
# ======================================================
def _post_urls(post: Post) -> list[str]:
    """URLs públicas do artigo original e de suas traduções."""
    urls = [post.get_absolute_url()]

    for translation in post.translations.all():
        urls.append(f"/{translation.language}/posts/{translation.slug}/")

    return urls


def _submit_in_background(urls: list[str]) -> None:
    """
    Envia ao IndexNow sem bloquear o save no admin
    (a requisição pode levar até 10 s).
    """
    if not settings.INDEXNOW_ENABLED or not urls:
        return

    thread = threading.Thread(
        target=submit_to_indexnow,
        args=(urls,),
        daemon=True,
    )
    thread.start()


@receiver(post_save, sender=Post)
def indexnow_on_save(sender, instance: Post, **kwargs):
    if instance.status != Post.Status.PUBLISHED:
        return

    urls = _post_urls(instance)
    transaction.on_commit(lambda: _submit_in_background(urls))


@receiver(post_save, sender=PostTranslation)
def indexnow_on_translation_save(sender, instance: PostTranslation, **kwargs):
    if instance.post.status != Post.Status.PUBLISHED:
        return

    url = f"/{instance.language}/posts/{instance.slug}/"
    transaction.on_commit(lambda: _submit_in_background([url]))


@receiver(post_delete, sender=Post)
def indexnow_on_delete(sender, instance: Post, **kwargs):
    # Só avisa sobre URLs que estavam públicas.
    if instance.status != Post.Status.PUBLISHED:
        return

    urls = [instance.get_absolute_url()]
    transaction.on_commit(lambda: _submit_in_background(urls))
