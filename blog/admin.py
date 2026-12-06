from django.contrib import admin
from .models import (
    Post,
    PostTranslation,
    Category,
    FAQ,
    CTA,
)


# ======================================================
# CATEGORY ADMIN
# ======================================================
@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """
    Admin simples e objetivo para categorias.
    """

    fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)
    list_display = ("name", "slug")

# ======================================================
# FAQ INLINE
# ======================================================
class FAQInline(admin.TabularInline):
    model = FAQ
    extra = 1
    ordering = ("order",)
    fields = ("question", "answer", "order")


# ======================================================
# FAQ INLINE DAS TRADUÇÕES
# ======================================================
class TranslationFAQInline(admin.TabularInline):
    model = FAQ
    fk_name = "translation"
    extra = 1
    ordering = ("order",)
    fields = ("question", "answer", "order")

# ======================================================
# CTA INLINE (SEO)
# ======================================================
class CTAInline(admin.TabularInline):
    model = Post.ctas.through
    extra = 1
    verbose_name = "CTA de SEO"
    verbose_name_plural = "CTAs de SEO"



# ======================================================
# POST ADMIN (WordPress-like)
# ======================================================
@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    """
    Admin do Post inspirado no WordPress.
    """
    inlines = [FAQInline, CTAInline]
    
    exclude = ("ctas",)


    list_display = (
        "title",
        "status",
        "category",
        "published_at",
        "has_affiliate_links",
    )
    list_filter = ("status", "category", "has_affiliate_links")
    date_hierarchy = "published_at"
    search_fields = ("title", "excerpt")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("-created_at",)

    fieldsets = (
        (
            "Conteúdo",
            {
                "fields": (
                    "title",
                    "slug",
                    "content",
                )
            },
        ),
        (
            "Imagem de destaque",
            {
                "fields": ("featured_image",),
                "description": (
                    "Cole aqui a URL da imagem de destaque "
                    "(Cloudinary/CDN). Não utilize upload local."
                ),
            },
        ),
        (
            "Vídeo do YouTube",
            {
                "fields": ("youtube_video_id",),
                "description": (
                    "Informe apenas o ID do vídeo "
                    "(ex: dQw4w9WgXcQ). O vídeo aparecerá no post automaticamente."
                ),
            },
        ),
        (
            "SEO",
            {
                "fields": ("excerpt",),
            },
        ),
        (
            "Monetização",
            {
                "fields": ("has_affiliate_links",),
                "description": (
                    "Marque se o artigo tem links de afiliado (no texto ou "
                    "nos CTAs). Nos links do texto, use Inserir link → "
                    'Rel → "Afiliado (sponsored nofollow)".'
                ),
            },
        ),
        (
            "Publicação",
            {
                "fields": (
                    "status",
                    "category",
                    "author",
                    "published_at",
                ),
                "description": (
                    "Deixe a data em branco para publicar agora. "
                    "Uma data futura agenda o post: ele só aparece "
                    "no site a partir desse momento."
                ),
            },
        ),
    )


# ======================================================
# CTA ADMIN
# ======================================================
@admin.register(CTA)
class CTAAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "anchor_text",
        "url",
        "is_affiliate",
        "is_active",
        "created_at",
    )

    list_filter = ("is_active", "is_affiliate")
    search_fields = ("title", "anchor_text", "url")
    ordering = ("-created_at",)


# ======================================================
# POST TRANSLATION ADMIN
# ======================================================
@admin.register(PostTranslation)
class PostTranslationAdmin(admin.ModelAdmin):
    inlines = [TranslationFAQInline]

    list_display = (
        "title",
        "post",
        "language",
        "slug",
        "updated_at",
    )

    list_filter = ("language",)
    search_fields = (
        "title",
        "slug",
        "post__title",
    )

    autocomplete_fields = ("post",)

    fields = (
        "post",
        "language",
        "title",
        "slug",
        "excerpt",
        "content",
    )

    prepopulated_fields = {"slug": ("title",)}