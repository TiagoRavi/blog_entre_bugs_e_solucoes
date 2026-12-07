from dotenv import load_dotenv
from pathlib import Path



BASE_DIR = Path(__file__).resolve().parent.parent.parent

load_dotenv(BASE_DIR / ".env")

from .base import *

import os
import logging
import dj_database_url
import cloudinary

# ======================================================
# LOGGING
# ======================================================

logging.basicConfig(level=logging.INFO)

# ======================================================
# CORE
# ======================================================

DEBUG = False

# ======================================================
# HOSTS
# ======================================================

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
    if host.strip()
]

if not ALLOWED_HOSTS:
    raise RuntimeError(
        "DJANGO_ALLOWED_HOSTS não configurado corretamente"
    )

# ======================================================
# SECURITY
# ======================================================

SECURE_SSL_REDIRECT = True

# Healthcheck interno (docker/monitoramento) responde sem redirecionar.
SECURE_REDIRECT_EXEMPT = [r"^health/$"]

SECURE_PROXY_SSL_HEADER = (
    "HTTP_X_FORWARDED_PROTO",
    "https",
)

SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

SESSION_COOKIE_HTTPONLY = True

SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True

X_FRAME_OPTIONS = "DENY"

SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True

CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get(
        "DJANGO_CSRF_TRUSTED_ORIGINS",
        "",
    ).split(",")
    if origin.strip()
]

if not CSRF_TRUSTED_ORIGINS:
    raise RuntimeError(
        "DJANGO_CSRF_TRUSTED_ORIGINS não configurado corretamente"
    )

# ======================================================
# DATABASE
# ======================================================

DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL não configurada")

DATABASES = {
    "default": dj_database_url.config(
        default=DATABASE_URL,
        conn_max_age=600,
        ssl_require=False,  # True se o provedor exigir SSL
    )
}

# ======================================================
# CACHE
# ======================================================

REDIS_URL = os.environ.get("REDIS_URL")

if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.redis.RedisCache"
            ),
            "LOCATION": REDIS_URL,
        }
    }
else:
    CACHES = {
        "default": {
            "BACKEND": (
                "django.core.cache.backends.locmem.LocMemCache"
            ),
            "LOCATION": "fallback-cache",
        }
    }

# ======================================================
# CLOUDINARY
# ======================================================

CLOUDINARY_STORAGE = {
    "CLOUD_NAME": os.getenv("CLOUDINARY_CLOUD_NAME"),
    "API_KEY": os.getenv("CLOUDINARY_API_KEY"),
    "API_SECRET": os.getenv("CLOUDINARY_API_SECRET"),
    "SECURE": True,
}

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_CLOUD_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True,
)

CLOUDINARY_URL = (
    f"cloudinary://{os.getenv('CLOUDINARY_API_KEY')}:"
    f"{os.getenv('CLOUDINARY_API_SECRET')}@"
    f"{os.getenv('CLOUDINARY_CLOUD_NAME')}?secure=true"
)

STORAGES["default"] = {
    "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
}

# ======================================================
# E-MAIL E ALERTAS (opcional)
# ======================================================
# Liga só se as variáveis existirem no .env. Ex. com o SMTP da Brevo:
#   EMAIL_HOST=smtp-relay.brevo.com  EMAIL_PORT=587
#   EMAIL_HOST_USER=...  EMAIL_HOST_PASSWORD=...
#   DJANGO_ADMINS=voce@exemplo.com  (vários: separados por vírgula)
#   SERVER_EMAIL=alertas@entrebugsesolucoes.com.br (remetente validado)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "")

if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() == "true"
    EMAIL_TIMEOUT = 10
    SERVER_EMAIL = os.environ.get("SERVER_EMAIL", EMAIL_HOST_USER)
    DEFAULT_FROM_EMAIL = SERVER_EMAIL

ADMINS = [
    ("Admin", email.strip())
    for email in os.environ.get("DJANGO_ADMINS", "").split(",")
    if email.strip()
]

ALERTS_ENABLED = bool(EMAIL_HOST and ADMINS)

# ======================================================
# LOGGING DJANGO
# ======================================================
# Tudo vai para o console (docker logs). Com ALERTS_ENABLED, também
# chega e-mail para: erros 500 e bloqueios de login do django-axes.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "axes_lockout_only": {"()": "config.security.LockoutOnlyFilter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
        },
        "mail_admins": {
            "class": "django.utils.log.AdminEmailHandler",
            "level": "ERROR",
        },
        "mail_lockouts": {
            "class": "django.utils.log.AdminEmailHandler",
            "level": "WARNING",
            "filters": ["axes_lockout_only"],
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django.request": {
            "handlers": ["console"] + (["mail_admins"] if ALERTS_ENABLED else []),
            "level": "ERROR",
            "propagate": False,
        },
        "axes": {
            "handlers": ["console"] + (["mail_lockouts"] if ALERTS_ENABLED else []),
            "level": "INFO",
            "propagate": False,
        },
        "seguranca": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
    },
}
