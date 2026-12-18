from django.contrib import admin, messages
from django.urls import reverse
from django.utils.html import format_html, format_html_join
from .models import (
    Post,
    PostRedirect,
    Category,
    FAQ,
    CTA,
)
from .selectors import get_similar_posts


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

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)

        # Aviso (não bloqueia): dois artigos com a mesma intenção
        # disputam a mesma busca e enfraquecem um ao outro.
        similar = get_similar_posts(obj.title, exclude_pk=obj.pk)
        if similar:
            links = format_html_join(
                ", ",
                '<a href="{}">{}</a> ({})',
                (
                    (
                        reverse("admin:blog_post_change", args=[post.pk]),
                        post.title,
                        post.get_status_display(),
                    )
                    for post in similar
                ),
            )
            self.message_user(
                request,
                format_html(
                    "Atenção: já existe artigo com título parecido: {}. "
                    "Se for o mesmo assunto, melhore o artigo existente em vez "
                    "de publicar outro, ou junte os dois em "
                    "Redirecionamentos de artigos.",
                    links,
                ),
                level=messages.WARNING,
            )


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
# POST REDIRECT ADMIN
# ======================================================
@admin.register(PostRedirect)
class PostRedirectAdmin(admin.ModelAdmin):
    """
    Junta artigos: o endereço antigo responde 301 para o artigo que fica.
    Depois de salvar, despublique (ou apague) o artigo antigo.
    """

    list_display = ("old_slug", "post", "created_at")
    search_fields = ("old_slug", "post__title", "post__slug")
    autocomplete_fields = ("post",)
    ordering = ("old_slug",)
