from datetime import timedelta
from pathlib import Path
from os import getenv

# ======================================================
# BASE DIR
# ======================================================
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ======================================================
# CORE
# ======================================================
SECRET_KEY = getenv("DJANGO_SECRET_KEY")

# ======================================================
# APPLICATIONS
# ======================================================
INSTALLED_APPS = [
    # Django core
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sites",
    "django.contrib.sitemaps",

    # Third-party
    "cloudinary",
    "cloudinary_storage",

    # Terceiros
    "tinymce",
    "axes",  # bloqueia tentativas repetidas de login (admin)

    # Apps locais
    "blog.apps.BlogConfig",
    "pages",
    "ebooks",
    "newsletter.apps.NewsletterConfig",
    "parceiros.apps.ParceirosConfig",
]

SITE_ID = 2

SITE_URL = "https://entrebugsesolucoes.com.br"

# Links no conteúdo dos posts que batem com estes padrões recebem
# rel="sponsored nofollow" e acionam o aviso de transparência.
# Seja conservador: aws.amazon.com, por exemplo, não é afiliado.
AFFILIATE_LINK_PATTERNS = [
    r"^https?://(www\.)?amzn\.(to|eu)/",
    r"^https?://link\.amazon/",
    r"^https?://(www\.)?amazon\.[a-z.]+/.*[?&]tag=",
    r"^https?://(go|pay)\.hotmart\.com/",
    r"^https?://s\.shopee\.com\.br/",
    r"^https?://shope\.ee/",
    r"^https?://(www\.)?mercadolivre\.com/sec/",
    r"^https?://s\.click\.aliexpress\.com/",
    r"^https?://(www\.)?awin1\.com/",
]

# ======================================================
# MONETIZAÇÃO E ANALYTICS
# ======================================================
# Os valores padrão são os de produção. dev.py e test.py zeram estes
# valores para que anúncios e Analytics nunca carreguem localmente
# (impressões próprias violam as políticas do AdSense).
ADSENSE_CLIENT_ID = getenv("ADSENSE_CLIENT_ID", "ca-pub-5960956644380983")
GA_MEASUREMENT_ID = getenv("GA_MEASUREMENT_ID", "G-Z2V7ET28GR")

# IDs dos blocos de anúncio criados no painel do AdSense
# (Anúncios > Por bloco de anúncios). Bloco sem ID não é renderizado;
# nesse caso só os anúncios automáticos aparecem.
ADSENSE_SLOTS = {
    "post_content": getenv("ADSENSE_SLOT_POST_CONTENT", ""),
    "post_sidebar": getenv("ADSENSE_SLOT_POST_SIDEBAR", ""),
    "post_list": getenv("ADSENSE_SLOT_POST_LIST", ""),
}

# Notifica buscadores (Bing, Yandex...) quando um post é publicado.
INDEXNOW_ENABLED = getenv("INDEXNOW_ENABLED", "true").lower() == "true"

# ======================================================
# MIDDLEWARE
# ======================================================
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",

    # CSP e Permissions-Policy (config/middleware.py)
    "config.middleware.SecurityHeadersMiddleware",

    # Redireciona www.<domínio> para o domínio canônico (301)
    "config.middleware.CanonicalDomainMiddleware",

    # WhiteNoise deve vir logo após SecurityMiddleware
    "whitenoise.middleware.WhiteNoiseMiddleware",

    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",  # NOVO
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",

    # django-axes: precisa ser o último
    "axes.middleware.AxesMiddleware",
]

# ======================================================
# LOGIN: LIMITE DE TENTATIVAS (django-axes)
# ======================================================
# O backend do axes vem primeiro: ele recusa o login de quem está
# bloqueado antes de conferir a senha.
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = timedelta(minutes=30)
# Bloqueia a combinação usuário + IP. Assim um atacante não consegue
# trancar o dono do blog só errando a senha dele de outro lugar.
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_RESET_ON_SUCCESS = True
# Atrás do Nginx, o IP real vem do X-Forwarded-For (config/security.py).
AXES_CLIENT_IP_CALLABLE = "config.security.client_ip"

# ======================================================
# URLS / WSGI
# ======================================================
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# ======================================================
# TEMPLATES
# ======================================================
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",

                "blog.context_processors.categories_menu",
                "blog.context_processors.seo",
                "blog.context_processors.monetization",
            ],
        },
    },
]

# ======================================================
# PASSWORD VALIDATORS
# ======================================================
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]


# ======================================================
# I18N / TIMEZONE
# ======================================================
LANGUAGE_CODE = "pt-br"

LANGUAGES = [
    ("pt-br", "Português"),
    ("en", "English"),
    ("es", "Español"),
]

LOCALE_PATHS = [
    BASE_DIR / "locale",
]

TIME_ZONE = "America/Sao_Paulo"

USE_I18N = True
USE_TZ = True


# ======================================================
# STATIC FILES (WhiteNoise)
# ======================================================

STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

STATICFILES_DIRS = [
    BASE_DIR / "static",
]

STATICFILES_FINDERS = [
    "django.contrib.staticfiles.finders.FileSystemFinder",
    "django.contrib.staticfiles.finders.AppDirectoriesFinder",
]

# ======================================================
# MEDIA / CLOUDINARY
# ======================================================

CLOUDINARY_URL = getenv("CLOUDINARY_URL")

STORAGES = {
    "default": {
        "BACKEND": (
            "cloudinary_storage.storage.MediaCloudinaryStorage"
            if CLOUDINARY_URL
            else "django.core.files.storage.FileSystemStorage"
        ),
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

if not CLOUDINARY_URL:
    MEDIA_URL = "/media/"
    MEDIA_ROOT = BASE_DIR / "media"

# ======================================================
# TinyMCE
# ======================================================

TINYMCE_DEFAULT_CONFIG = {
    "height": 550,
    "menubar": False,
    "branding": False,

    "plugins": (
        "advlist autolink lists link image charmap preview "
        "searchreplace visualblocks code fullscreen "
        "insertdatetime media table help wordcount"
    ),

    "toolbar": (
        "undo redo | "
        "blocks | bold italic underline | "
        "alignleft aligncenter alignright | "
        "bullist numlist outdent indent | "
        "link image | code | removeformat"
    ),

    # Opções de "rel" no diálogo de link. Links de afiliado precisam
    # de rel="sponsored" (exigência do Google para links pagos).
    "rel_list": [
        {"title": "Nenhum", "value": ""},
        {"title": "Afiliado (sponsored nofollow)", "value": "sponsored nofollow noopener"},
        {"title": "Externo sem endosso (nofollow)", "value": "nofollow noopener"},
    ],
    "link_target_list": [
        {"title": "Mesma aba", "value": ""},
        {"title": "Nova aba", "value": "_blank"},
    ],

    # Endpoint padrão do django-tinymce
    "images_upload_url": "/tinymce/upload/",

    # 🔐 Handler com CSRF
    "images_upload_handler": """
        function (blobInfo, progress) {
            return new Promise(function (resolve, reject) {
                const xhr = new XMLHttpRequest();
                xhr.withCredentials = true;
                xhr.open('POST', '/tinymce/upload/');

                // CSRF token do cookie
                const csrftoken = document.cookie
                    .split('; ')
                    .find(row => row.startsWith('csrftoken='))
                    ?.split('=')[1];

                xhr.setRequestHeader('X-CSRFToken', csrftoken);

                xhr.onload = function () {
                    if (xhr.status !== 200) {
                        reject('HTTP Error: ' + xhr.status);
                        return;
                    }

                    const json = JSON.parse(xhr.responseText);
                    if (!json || typeof json.location !== 'string') {
                        reject('Resposta inválida do servidor');
                        return;
                    }

                    resolve(json.location);
                };

                xhr.onerror = function () {
                    reject('Erro de rede');
                };

                const formData = new FormData();
                formData.append('file', blobInfo.blob(), blobInfo.filename());

                xhr.send(formData);
            });
        }
    """,

    "content_style": """
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto;
            font-size: 16px;
        }
        img { max-width: 100%; height: auto; }
    """,
}

MAX_UPLOAD_SIZE = 5 * 1024 * 1024

FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_SIZE

# ======================================================
# DEFAULTS
# ======================================================
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# O editor (TinyMCE) lê o token CSRF do cookie para enviar imagens.
# A documentação do Django confirma que HttpOnly no cookie CSRF não
# traz proteção prática; o que protege é o token ser validado.
CSRF_COOKIE_HTTPONLY = False

SESSION_COOKIE_HTTPONLY = True

SECURE_CONTENT_TYPE_NOSNIFF = True


