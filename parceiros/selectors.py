import random

from .models import Banner

# Nível de cada banner para a página (menor = mais específico).
PINNED, CATEGORY, GENERAL = 0, 1, 2

# Máximo de ofertas que passam no carrossel do topo.
MAX_SLIDES = 5


def _tier(banner: Banner, post=None, category_id=None) -> int | None:
    """
    Nível do banner para a página, ou None se não vale para ela.

    Artigo: fixado no post > categoria do post > geral.
    Categoria: banners da categoria > geral.
    Home e listagem do blog: só os gerais.
    """
    post_ids = {p.pk for p in banner.posts.all()}
    category_ids = {c.pk for c in banner.categories.all()}

    if post is not None:
        category_id = post.category_id
        if post.pk in post_ids:
            return PINNED

    if category_id is not None and category_id in category_ids:
        return CATEGORY
    if not post_ids and not category_ids:
        return GENERAL
    return None


def _ranked(language: str, positions, post=None, category_id=None) -> dict[str, list[Banner]]:
    """
    Banners válidos por posição, do mais indicado ao menos indicado.

    Ordem: nível (fixado > categoria > geral), maior prioridade e,
    nos empates, ordem sorteada. Como a página fica em cache, o
    sorteio vale por alguns minutos para todos os leitores.
    """
    banners = (
        Banner.objects.live()
        .filter(position__in=positions, language__in=["", (language or "").lower()])
        .prefetch_related("posts", "categories")
    )

    ranked: dict[str, list[tuple]] = {}

    for banner in banners:
        tier = _tier(banner, post=post, category_id=category_id)
        if tier is not None:
            ranked.setdefault(banner.position, []).append(
                ((tier, -banner.priority, random.random()), banner)
            )

    return {
        position: [banner for _, banner in sorted(items, key=lambda item: item[0])]
        for position, items in ranked.items()
    }


def get_banners_for_post(post, language: str) -> dict:
    """
    Banners do artigo.

    `post` é o artigo original (as traduções usam a categoria dele).
    Retorna "top" como lista (carrossel, até MAX_SLIDES) e "content"
    e "sidebar" como um banner cada. Posições sem banner ficam de fora.
    """
    ranked = _ranked(language, list(Banner.Position.values), post=post)
    chosen = {}

    if ranked.get(Banner.Position.TOP):
        chosen["top"] = ranked[Banner.Position.TOP][:MAX_SLIDES]

    for position in (Banner.Position.CONTENT, Banner.Position.SIDEBAR):
        if ranked.get(position):
            chosen[position.value] = ranked[position][0]

    return chosen


def get_carousel_banners(language: str, category=None) -> list[Banner]:
    """
    Carrossel das páginas de listagem (home, blog e categoria).

    Usa os banners de "Topo / carrossel": na categoria, os dela e os
    gerais; na home e no blog, só os gerais.
    """
    ranked = _ranked(
        language,
        [Banner.Position.TOP],
        category_id=category.pk if category is not None else None,
    )
    return ranked.get(Banner.Position.TOP, [])[:MAX_SLIDES]
