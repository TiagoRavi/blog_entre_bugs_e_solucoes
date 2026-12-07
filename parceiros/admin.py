from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from .models import Banner


@admin.register(Banner)
class BannerAdmin(admin.ModelAdmin):
    list_display = (
        "preview",
        "name",
        "position",
        "platform",
        "target",
        "language",
        "priority",
        "is_active",
        "starts_at",
        "ends_at",
    )
    list_display_links = ("preview", "name")
    list_editable = ("priority", "is_active")
    list_filter = ("position", "platform", "is_active", "language", "categories")
    search_fields = ("name", "alt_text", "url")
    filter_horizontal = ("categories",)
    autocomplete_fields = ("posts",)
    readonly_fields = ("preview_large", "dimensions", "created_at", "updated_at")

    fieldsets = (
        (None, {"fields": ("name", "platform", "is_active")}),
        (
            "Criativo",
            {
                "fields": (
                    "image",
                    "preview_large",
                    "dimensions",
                    "image_mobile",
                    "alt_text",
                    "url",
                ),
            },
        ),
        (
            "Onde exibir",
            {
                "fields": ("position", "categories", "posts", "language", "priority"),
                "description": (
                    "Em cada artigo aparece no máximo um banner por posição: primeiro "
                    "o fixado no post, depois o da categoria, depois o geral (sem "
                    "categorias nem posts)."
                ),
            },
        ),
        (
            "Período (opcional)",
            {
                "fields": ("starts_at", "ends_at"),
                "description": "Com as datas em branco, o banner aparece sempre enquanto estiver ativo.",
            },
        ),
        ("Registro", {"fields": ("created_at", "updated_at"), "classes": ("collapse",)}),
    )

    @admin.display(description="Imagem")
    def preview(self, obj):
        if not obj.image:
            return "—"
        return format_html(
            '<img src="{}" alt="" style="max-height:40px;max-width:120px;">', obj.image.url
        )

    @admin.display(description="Pré-visualização")
    def preview_large(self, obj):
        if not obj.image:
            return "—"
        return format_html('<img src="{}" alt="" style="max-width:100%;">', obj.image.url)

    @admin.display(description="Tamanho")
    def dimensions(self, obj):
        if not obj.image_width:
            return "—"
        text = f"{obj.image_width}×{obj.image_height}px"
        if obj.image_mobile_width:
            text += f" · celular {obj.image_mobile_width}×{obj.image_mobile_height}px"
        return text

    @admin.display(description="Exibe em")
    def target(self, obj):
        posts = obj.posts.count()
        categories = ", ".join(c.name for c in obj.categories.all())
        parts = []
        if posts:
            parts.append(f"{posts} post(s) fixado(s)")
        if categories:
            parts.append(categories)
        return " · ".join(parts) or "Blog todo"

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        # Avisa quando o banner foi salvo mas não vai aparecer no site.
        now = timezone.now()
        reason = None

        if not obj.is_active:
            reason = "está desativado"
        elif obj.ends_at and obj.ends_at < now:
            reason = f"o período terminou em {timezone.localtime(obj.ends_at):%d/%m/%Y %H:%M}"
        elif obj.starts_at and obj.starts_at > now:
            reason = f"só começa em {timezone.localtime(obj.starts_at):%d/%m/%Y %H:%M}"

        for warning in obj.ratio_warnings():
            messages.warning(request, f"“{obj.name}”: {warning}")

        if reason:
            messages.warning(
                request,
                f"O banner “{obj.name}” foi salvo, mas não aparece no site agora: {reason}. "
                "Para exibir sempre, deixe as datas em branco.",
            )

    def get_queryset(self, request):
        return super().get_queryset(request).prefetch_related("categories")
