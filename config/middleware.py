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


# ======================================================
# CABEÇALHOS DE SEGURANÇA
# ======================================================
# CSP só com diretivas que não bloqueiam scripts: AdSense, GA4 e o
# consentimento do Google carregam scripts de muitos domínios que mudam
# sem aviso. Mesmo assim ela impede:
# - <base> apontando para outro site (base-uri);
# - plugins como Flash/<object> (object-src);
# - formulários enviando dados para sites estranhos (form-action);
# - o site dentro de um <iframe> de outro domínio (frame-ancestors);
# - recursos em http:// numa página https (upgrade-insecure-requests,
#   só fora do DEBUG: o runserver local não tem https).
CSP_DIRECTIVES = [
    "base-uri 'self'",
    "object-src 'none'",
    # Newsletter envia para a Brevo (sibforms.com).
    "form-action 'self' https://*.sibforms.com",
    "frame-ancestors 'none'",
]

# Recursos do navegador que o site nunca usa. Os recursos de anúncios
# (ex.: attribution-reporting) ficam liberados para o AdSense.
PERMISSIONS_POLICY = ", ".join(
    [
        "camera=()",
        "microphone=()",
        "geolocation=()",
        "usb=()",
        "magnetometer=()",
        "gyroscope=()",
        "accelerometer=()",
    ]
)


class SecurityHeadersMiddleware:
    """Envia Content-Security-Policy e Permissions-Policy em toda resposta."""

    def __init__(self, get_response):
        self.get_response = get_response
        directives = list(CSP_DIRECTIVES)

        if not settings.DEBUG:
            directives.append("upgrade-insecure-requests")

        self.csp = "; ".join(directives)

    def __call__(self, request):
        response = self.get_response(request)
        response.headers.setdefault("Content-Security-Policy", self.csp)
        response.headers.setdefault("Permissions-Policy", PERMISSIONS_POLICY)
        return response
