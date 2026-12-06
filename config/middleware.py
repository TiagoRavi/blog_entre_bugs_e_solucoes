from urllib.parse import urlsplit

from django.conf import settings
from django.http import HttpResponsePermanentRedirect


# ======================================================
# DOMÍNIO CANÔNICO
# ======================================================
class CanonicalDomainMiddleware:
    """
    Redireciona www.<domínio> para o domínio de SITE_URL com 301.

    Sem isso as duas versões respondem 200 e o Google as trata como
    sites duplicados (o AdSense também verifica o domínio).
    """

    def __init__(self, get_response):
        self.get_response = get_response
        site = urlsplit(settings.SITE_URL)
        self.scheme = site.scheme or "https"
        self.canonical_host = (site.hostname or "").lower()

    def __call__(self, request):
        # Lê o cabeçalho cru: get_host() validaria ALLOWED_HOSTS antes.
        host = request.META.get("HTTP_HOST", "").split(":")[0].lower()

        if self.canonical_host and host == f"www.{self.canonical_host}":
            return HttpResponsePermanentRedirect(
                f"{self.scheme}://{self.canonical_host}{request.get_full_path()}"
            )

        return self.get_response(request)
