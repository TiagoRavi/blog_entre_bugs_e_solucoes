from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.conf.urls.i18n import i18n_patterns
from django.views.generic import TemplateView
from django.http import HttpResponse, HttpResponsePermanentRedirect, JsonResponse
from django.contrib.sitemaps.views import sitemap
from django.contrib.staticfiles.storage import staticfiles_storage
from pages.language import switch_language

from blog.sitemaps import (
    PostSitemap,
    PostTranslationSitemap,
    CategorySitemap,
    EbookCategorySitemap,
    EbookSitemap,
    StaticPagesSitemap,
    MainPagesSitemap,
)

from config.tinymce_upload import tinymce_upload


# =========================================================
# HEALTHCHECK
# =========================================================

def healthcheck(_request):
    return JsonResponse({"status": "ok"})


# =========================================================
# INDEXNOW
# =========================================================

def indexnow_key(_request):
    return HttpResponse(
        "b7360389d77240f3940b63ae081517d9",
        content_type="text/plain",
    )


def favicon(_request):
    """
    Redireciona para o favicon versionado.

    A URL é calculada na requisição, não na importação do módulo:
    em produção ela depende do manifest do collectstatic, e calcular
    na importação quebrava qualquer comando (ex.: migrate) rodado
    antes do collectstatic.
    """
    return HttpResponsePermanentRedirect(staticfiles_storage.url("favicon.ico"))


def ads_txt(_request):
    """
    ads.txt gerado a partir de ADSENSE_CLIENT_ID (ca-pub-XXXX → pub-XXXX).
    """
    publisher_id = settings.ADSENSE_CLIENT_ID.removeprefix("ca-")

    if not publisher_id:
        return HttpResponse("", content_type="text/plain")

    return HttpResponse(
        f"google.com, {publisher_id}, DIRECT, f08c47fec0942fa0\n",
        content_type="text/plain",
    )


# =========================================================
# SITEMAPS
# =========================================================

sitemaps = {
    "main": MainPagesSitemap,
    "posts": PostSitemap,
    "post_translations": PostTranslationSitemap,
    "categories": CategorySitemap,
    "ebook_categories": EbookCategorySitemap,
    "ebooks": EbookSitemap,
    "static_pages": StaticPagesSitemap,
}


# =========================================================
# URLS SEM PREFIXO DE IDIOMA
# =========================================================

urlpatterns = [
    # ADMIN
    path("admin/", admin.site.urls),

    # INTERNACIONALIZAÇÃO
    path("i18n/switch/", switch_language, name="switch_language"),
    path("i18n/", include("django.conf.urls.i18n")),

    # HEALTHCHECK
    path("health/", healthcheck, name="healthcheck"),

    # INDEXNOW
    path(
        "b7360389d77240f3940b63ae081517d9.txt",
        indexnow_key,
        name="indexnow-key",
    ),

    # ADS.TXT
    path("ads.txt", ads_txt, name="ads-txt"),

    # ROBOTS
    path(
        "robots.txt",
        TemplateView.as_view(
            template_name="robots.txt",
            content_type="text/plain",
        ),
        name="robots-txt",
    ),

    # SITEMAP
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": sitemaps},
        name="sitemap",
    ),

    # TINYMCE
    path("tinymce/upload/", tinymce_upload, name="tinymce-upload"),
    path("tinymce/", include("tinymce.urls")),

    # EBOOKS E NEWSLETTER MANTIDOS SEM PREFIXO DE IDIOMA
    path("ebooks/", include("ebooks.urls")),
    path("newsletter/", include("newsletter.urls")),

    # FAVICON
    path("favicon.ico", favicon, name="favicon"),
]


# =========================================================
# ROTAS PÚBLICAS
# =========================================================

# Páginas institucionais com caminhos explícitos por idioma
urlpatterns += [
    path("", include("pages.urls")),
]

# Blog internacionalizado:
# Português sem prefixo; inglês com /en/; espanhol com /es/
urlpatterns += i18n_patterns(
    path("", include("blog.urls")),
    prefix_default_language=False,
)


# =========================================================
# MEDIA FILES (DEV ONLY)
# =========================================================

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )


# =========================================================
# CUSTOM ERROR HANDLERS
# =========================================================

handler404 = "pages.views.handler404"
handler500 = "pages.views.handler500"
