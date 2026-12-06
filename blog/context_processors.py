from .models import Category
from django.conf import settings
from django.core.cache import cache

def categories_menu(request):
    categories = cache.get("menu_categories")
    if not categories:
        categories = Category.objects.only("id", "name", "slug")
        cache.set("menu_categories", categories, 60 * 60)

    return {"menu_categories": categories}


def seo(request):
    path = request.path
    if not path.endswith("/"):
        path = f"{path}/"

    canonical = f"{settings.SITE_URL}{path}"

    # Páginas 2+ de uma listagem são canônicas de si mesmas
    # (recomendação do Google para paginação).
    page = request.GET.get("page", "")
    if page.isdigit() and int(page) > 1:
        canonical = f"{canonical}?page={int(page)}"

    return {
        "SITE_URL": settings.SITE_URL,
        "CANONICAL_URL": canonical,
    }



def monetization(request):
    """
    Expõe IDs de AdSense/Analytics e o ano atual para os templates.

    Em dev/test os IDs ficam vazios e nenhum script de anúncio
    ou Analytics é carregado.
    """
    from django.utils import timezone

    return {
        "ADSENSE_CLIENT_ID": settings.ADSENSE_CLIENT_ID,
        "ADSENSE_SLOTS": settings.ADSENSE_SLOTS,
        "GA_MEASUREMENT_ID": settings.GA_MEASUREMENT_ID,
        "current_year": timezone.now().year,
    }
