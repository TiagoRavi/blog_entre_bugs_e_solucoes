from django.apps import AppConfig


class BlogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "blog"

    def ready(self):
        # O Cloudinary é configurado em config/settings/prod.py.
        import blog.signals  # noqa: F401

        # Log de login (config/security.py).
        import config.security  # noqa: F401
