"""
Settings para a suíte de testes.

Usa SQLite em memória e cache local para rodar sem Postgres/Redis
(localmente ou em CI). Desliga integrações externas (IndexNow,
AdSense, Analytics) para que os testes nunca façam chamadas de rede.

Uso:
    python manage.py test --settings=config.settings.test
"""

from .base import *  # noqa: F401,F403

DEBUG = False

SECRET_KEY = "test-secret-key-apenas-para-testes"

ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": ":memory:",
    }
}

# DummyCache: cada teste recebe a página renderizada de verdade,
# sem herdar respostas cacheadas por testes anteriores.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.dummy.DummyCache",
    }
}

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.InMemoryStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

# Integrações externas desligadas
INDEXNOW_ENABLED = False
ADSENSE_CLIENT_ID = ""
GA_MEASUREMENT_ID = ""

# django-axes exige o request no authenticate(), e o client.login()
# dos testes não envia. Os testes do bloqueio ligam com override_settings.
AXES_ENABLED = False
