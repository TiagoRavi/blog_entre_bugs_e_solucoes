import random

from .models import Banner

# Nível de cada banner para um post (menor = mais específico).
PINNED, CATEGORY, GENERAL = 0, 1, 2


def _tier(banner: Banner, post) -> int | None:
    """Nível do banner para o post, ou None se não vale para ele."""
    post_ids = {p.pk for p in banner.posts.all()}
    category_ids = {c.pk for c in banner.categories.all()}

    if post.pk in post_ids:
        return PINNED
    if post.category_id in category_ids:
        return CATEGORY
    if not post_ids and not category_ids:
        return GENERAL
    return None


def get_banners_for_post(post, language: str) -> dict[str, Banner]:
    """
    Escolhe um banner por posição para o artigo.

    `post` é o artigo original (as traduções usam a categoria dele).
    Ordem: fixado no post > da categoria > geral; depois, maior
    prioridade. Empates são sorteados. Como a página fica em cache,
    o sorteio vale por alguns minutos para todos os leitores.
    """
    language = (language or "").lower()

    banners = (
        Banner.objects.live()
        .filter(language__in=["", language])
        .prefetch_related("posts", "categories")
    )

    candidates: dict[str, list[tuple[int, int, Banner]]] = {}

    for banner in banners:
        tier = _tier(banner, post)
        if tier is not None:
            candidates.setdefault(banner.position, []).append(
                (tier, -banner.priority, banner)
            )

    chosen = {}

    for position, items in candidates.items():
        best = min((tier, priority) for tier, priority, _ in items)
        tied = [b for tier, priority, b in items if (tier, priority) == best]
        chosen[position] = random.choice(tied)

    return chosen
