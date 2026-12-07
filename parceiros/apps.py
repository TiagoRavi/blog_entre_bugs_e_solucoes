from django.apps import AppConfig


class ParceirosConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "parceiros"
    verbose_name = "Parceiros (afiliados)"

    def ready(self):
        from . import signals  # noqa: F401
