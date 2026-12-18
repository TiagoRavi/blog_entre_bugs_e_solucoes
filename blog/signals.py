import threading

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_delete, post_save, pre_save
from django.dispatch import receiver

from ebooks.models import Ebook, EbookCategory

from .indexnow import submit_to_indexnow
from .models import Category, Post, PostRedirect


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
@receiver(post_save, sender=Category)
@receiver(post_delete, sender=Category)
@receiver(post_save, sender=Ebook)
@receiver(post_delete, sender=Ebook)
@receiver(post_save, sender=EbookCategory)
@receiver(post_delete, sender=EbookCategory)
@receiver(post_save, sender=PostRedirect)
@receiver(post_delete, sender=PostRedirect)
def invalidate_cache(sender, **kwargs):
    transaction.on_commit(clear_public_cache)


# ======================================================
# INDEXNOW
# ======================================================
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

    urls = [instance.get_absolute_url()]
    transaction.on_commit(lambda: _submit_in_background(urls))


@receiver(post_delete, sender=Post)
def indexnow_on_delete(sender, instance: Post, **kwargs):
    # Só avisa sobre URLs que estavam públicas.
    if instance.status != Post.Status.PUBLISHED:
        return

    urls = [instance.get_absolute_url()]
    transaction.on_commit(lambda: _submit_in_background(urls))


@receiver(post_save, sender=PostRedirect)
def indexnow_on_redirect(sender, instance: PostRedirect, **kwargs):
    # Avisa que o endereço antigo mudou (agora é 301) e o destino.
    urls = [f"/posts/{instance.old_slug}/", instance.post.get_absolute_url()]
    transaction.on_commit(lambda: _submit_in_background(urls))



# ======================================================
# SLUG ALTERADO → REDIRECIONAMENTO AUTOMÁTICO
# ======================================================
@receiver(pre_save, sender=Post)
def remember_old_slug(sender, instance: Post, **kwargs):
    instance._old_slug = None
    if instance.pk:
        old = Post.objects.filter(pk=instance.pk).values("slug", "status").first()
        if old and old["status"] == Post.Status.PUBLISHED:
            instance._old_slug = old["slug"]


@receiver(post_save, sender=Post)
def redirect_old_slug(sender, instance: Post, created, **kwargs):
    """
    Trocar o slug de um artigo publicado quebraria o endereço que o Google
    e os leitores já conhecem. O endereço antigo passa a redirecionar (301)
    para o novo. Se o novo slug era um endereço redirecionado, ele volta a
    ser deste artigo.
    """
    old_slug = getattr(instance, "_old_slug", None)

    PostRedirect.objects.filter(old_slug=instance.slug).delete()

    if old_slug and old_slug != instance.slug:
        PostRedirect.objects.update_or_create(
            old_slug=old_slug,
            defaults={"post": instance},
        )
