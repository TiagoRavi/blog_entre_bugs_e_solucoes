from django.db import transaction
from django.db.models.signals import m2m_changed, post_delete, post_save
from django.dispatch import receiver

from blog.signals import clear_public_cache

from .models import Banner


# ======================================================
# CACHE
# ======================================================
# Os banners saem no HTML dos artigos, que fica em cache.
@receiver(post_save, sender=Banner)
@receiver(post_delete, sender=Banner)
@receiver(m2m_changed, sender=Banner.categories.through)
@receiver(m2m_changed, sender=Banner.posts.through)
def invalidate_cache(sender, **kwargs):
    transaction.on_commit(clear_public_cache)
