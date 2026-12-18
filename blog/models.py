
from cloudinary.models import CloudinaryField
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone, translation
from django.utils.text import slugify
from tinymce.models import HTMLField

from .utils.text import html_to_text, make_excerpt
from .utils.youtube import extract_youtube_id


# ======================================================
# CATEGORY
# ======================================================
class Category(models.Model):
    """
    Representa uma categoria de posts do blog.
    """

    name = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="Nome",
        help_text="Nome público da categoria.",
    )

    slug = models.SlugField(
        max_length=120,
        unique=True,
        verbose_name="Slug",
        help_text="URL da categoria. Gerada automaticamente a partir do nome.",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criado em",
    )

    class Meta:
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def get_absolute_url(self) -> str:
        return reverse("blog:category_posts", args=[self.slug])

    def save(self, *args, **kwargs) -> None:
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

# ======================================================
# CTA (SEO)
# ======================================================
class CTA(models.Model):
    """
    Call To Action reutilizável: link interno (SEO) ou de afiliado.
    """

    title = models.CharField(
        max_length=150,
        verbose_name="Título do CTA",
        help_text="Título exibido no box."
    )

    description = models.TextField(
        blank=True,
        verbose_name="Descrição",
        help_text="Texto opcional para reforçar o CTA."
    )

    url = models.URLField(
        verbose_name="Link"
    )

    anchor_text = models.CharField(
        max_length=150,
        verbose_name="Texto âncora (SEO)",
        help_text="Texto do link para SEO interno."
    )

    open_in_new_tab = models.BooleanField(
        default=True,
        verbose_name="Abrir em nova aba"
    )

    is_affiliate = models.BooleanField(
        default=False,
        verbose_name="Link de afiliado",
        help_text=(
            "Marque se o link gera comissão. O link recebe "
            'rel="sponsored nofollow" e um aviso visível.'
        ),
    )

    is_active = models.BooleanField(
        default=True,
        verbose_name="Ativo"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        verbose_name = "CTA (SEO)"
        verbose_name_plural = "CTAs (SEO)"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def link_rel(self) -> str:
        """Valor do atributo rel conforme o tipo de link."""
        rel = []

        if self.is_affiliate:
            rel += ["sponsored", "nofollow"]

        if self.open_in_new_tab:
            rel += ["noopener", "noreferrer"]

        return " ".join(rel)

# ======================================================
# QUERYSET
# ======================================================
class PostQuerySet(models.QuerySet):
    def published(self) -> models.QuerySet:
        return self.filter(
            status=Post.Status.PUBLISHED,
            published_at__lte=timezone.now(),
        )

# ======================================================
# POST
# ======================================================
class Post(models.Model):
    """
    Modelo principal do Blog.
    """

    # --------------------------
    # Status
    # --------------------------
    class Status(models.TextChoices):
        DRAFT = "draft", "Rascunho"
        PUBLISHED = "published", "Publicado"

    # --------------------------
    # Conteúdo
    # --------------------------
    title = models.CharField(
        max_length=200,
        verbose_name="Título",
    )

    slug = models.SlugField(
        max_length=220,
        unique=True,
        verbose_name="Slug",
        help_text="URL do post. Gerada automaticamente se deixada em branco.",
    )

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
        verbose_name="Autor",
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="posts",
        verbose_name="Categoria",
    )

    excerpt = models.CharField(
        max_length=160,
        blank=True,
        verbose_name="Resumo (SEO)",
        help_text="Gerado automaticamente se deixado em branco.",
    )

    content = HTMLField(
        verbose_name="Conteúdo",
        help_text="Conteúdo HTML gerado pelo editor.",
    )

    ctas = models.ManyToManyField(
        CTA,
        blank=True,
        related_name="posts",
        verbose_name="CTAs de SEO"
    )

    featured_image = CloudinaryField(
        verbose_name="Imagem de destaque",
        blank=True,
        null=True,
    )

    has_affiliate_links = models.BooleanField(
        default=False,
        verbose_name="Contém links de afiliado",
        help_text=(
            "Exibe no topo do artigo o aviso de que alguns links "
            "geram comissão (exigido por programas de afiliados e pela "
            "transparência com o leitor)."
        ),
    )

    # 🎥 YouTube
    youtube_video_id = models.CharField(
        max_length=50,
        blank=True,
        null=True,
        verbose_name="Vídeo do YouTube",
        help_text="Informe apenas o ID do vídeo (ex: dQw4w9WgXcQ)",
    )

    # --------------------------
    # Publicação
    # --------------------------
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
        db_index=True,
        verbose_name="Status",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criado em",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Atualizado em",
    )

    published_at = models.DateTimeField(
        blank=True,
        null=True,
        db_index=True,
        verbose_name="Publicado em",
    )


    # --------------------------
    # Manager
    # --------------------------
    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = "Post"
        verbose_name_plural = "Posts"
        ordering = ["-published_at"]
        indexes = [
            models.Index(fields=["status", "published_at"]),
        ]

    def __str__(self) -> str:
        return self.title

    # ==================================================
    # DOMÍNIO
    # ==================================================
    def publish(self) -> None:
        self.status = self.Status.PUBLISHED
        self.published_at = timezone.now()
        self.save(update_fields=["status", "published_at"])

    def unpublish(self) -> None:
        self.status = self.Status.DRAFT
        self.published_at = None
        self.save(update_fields=["status", "published_at"])

    def _generate_slug(self) -> None:
        if self.slug:
            return

        base_slug = slugify(self.title)
        slug = base_slug
        counter = 1

        while Post.objects.filter(slug=slug).exclude(pk=self.pk).exists():
            slug = f"{base_slug}-{counter}"
            counter += 1

        self.slug = slug

    def _generate_excerpt(self) -> None:
        if self.excerpt:
            # Resumo colado com tags ou códigos (&ccedil;) vira texto limpo.
            self.excerpt = html_to_text(self.excerpt)
            return

        if self.content:
            self.excerpt = make_excerpt(self.content)

    def _sync_publication(self) -> None:
        if self.status == self.Status.PUBLISHED and not self.published_at:
            self.published_at = timezone.now()

        elif self.status == self.Status.DRAFT:
            self.published_at = None

    def _normalize_youtube(self) -> None:
        if not self.youtube_video_id:   
            self.youtube_video_id = None
            return

        self.youtube_video_id = extract_youtube_id(self.youtube_video_id)

    # ==================================================
    # SAVE CENTRAL
    # ==================================================
    def save(self, *args, **kwargs) -> None:
        self._generate_slug()
        self._generate_excerpt()
        self._sync_publication()
        self._normalize_youtube()

        super().save(*args, **kwargs)

    
    # ==================================================
    # URL CANÔNICA
    # ==================================================
    def get_absolute_url(self) -> str:
        # O slug do Post é sempre o original em português. Sem o
        # override, um admin/robô com navegador em inglês geraria
        # /en/posts/<slug-pt>/ (404) no sitemap e no IndexNow.
        with translation.override(settings.LANGUAGE_CODE):
            return reverse("blog:post_detail", args=[self.slug])
    
    
# ======================================================
# FAQ
# ======================================================
class FAQ(models.Model):
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="faqs",
        null=True,
        blank=True,
    )

    translation = models.ForeignKey(
        "blog.PostTranslation",
        on_delete=models.CASCADE,
        related_name="faqs",
        null=True,
        blank=True,
        verbose_name="Tradução do artigo",
    )

    question = models.CharField(max_length=255)
    answer = models.TextField()
    order = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["order", "id"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        post__isnull=False,
                        translation__isnull=True,
                    )
                    | models.Q(
                        post__isnull=True,
                        translation__isnull=False,
                    )
                ),
                name="faq_post_or_translation",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        # Só barra os dois ao mesmo tempo. "Nenhum dos dois" não dá para
        # checar aqui: no admin, ao criar um artigo novo, a FAQ é validada
        # antes de o artigo ter id, e o vínculo só é preenchido ao salvar.
        # A CheckConstraint do banco continua impedindo FAQ sem dono.
        if self.post_id and self.translation_id:
            raise ValidationError(
                "A FAQ deve pertencer a um artigo original "
                "ou a uma tradução, mas não aos dois."
            )

    def __str__(self):
        return self.question


# ======================================================
# POST TRANSLATION
# ======================================================
class PostTranslation(models.Model):
    """
    Tradução de um artigo para inglês ou espanhol.
    O artigo original permanece no modelo Post.
    """

    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        SPANISH = "es", "Español"

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="translations",
        verbose_name="Artigo original",
    )

    language = models.CharField(
        max_length=5,
        choices=Language.choices,
        verbose_name="Idioma",
    )

    title = models.CharField(
        max_length=200,
        verbose_name="Título traduzido",
    )

    slug = models.SlugField(
        max_length=220,
        unique=True,
        verbose_name="Slug traduzido",
    )

    excerpt = models.CharField(
        max_length=160,
        blank=True,
        verbose_name="Resumo traduzido (SEO)",
    )

    content = HTMLField(
        verbose_name="Conteúdo traduzido",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="Criado em",
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="Atualizado em",
    )

    class Meta:
        verbose_name = "Tradução de artigo"
        verbose_name_plural = "Traduções de artigos"
        ordering = ["language", "title"]
        constraints = [
            models.UniqueConstraint(
                fields=["post", "language"],
                name="unique_post_translation_language",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.title} ({self.language})"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)

        if self.excerpt:
            self.excerpt = html_to_text(self.excerpt)

        super().save(*args, **kwargs)



# ======================================================
# POST REDIRECT
# ======================================================
class PostRedirect(models.Model):
    """
    Redirecionamento 301 de um endereço antigo de artigo para outro.

    Uso: ao juntar dois artigos sobre o mesmo assunto, cadastre o slug
    do artigo que vai sair apontando para o que fica. O endereço antigo
    passa a levar o leitor (e o Google) ao artigo novo, sem link
    quebrado. Depois, despublique ou apague o artigo antigo.

    O redirecionamento vale mesmo que ainda exista um artigo publicado
    com o slug antigo: assim a troca acontece de uma vez só.
    """

    old_slug = models.SlugField(
        max_length=220,
        unique=True,
        verbose_name="Endereço antigo (slug)",
        help_text=(
            "Só a parte do slug. Ex.: para /posts/funcoes-em-python-exemplos/ "
            "escreva funcoes-em-python-exemplos."
        ),
    )

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="redirects",
        verbose_name="Redirecionar para",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")

    class Meta:
        verbose_name = "Redirecionamento de artigo"
        verbose_name_plural = "Redirecionamentos de artigos"
        ordering = ["old_slug"]

    def clean(self):
        super().clean()

        if not self.post_id or not self.old_slug:
            return

        if self.old_slug == self.post.slug:
            raise ValidationError(
                {"old_slug": "O endereço antigo é o próprio artigo de destino."}
            )

        # Evita cadeia (A → B → C) e laço (A → B → A): o destino não
        # pode ser, ele mesmo, um endereço redirecionado.
        if PostRedirect.objects.filter(old_slug=self.post.slug).exclude(pk=self.pk).exists():
            raise ValidationError(
                {"post": "Este artigo também está redirecionado. Aponte para o destino final."}
            )

        # E nada pode já apontar para o endereço que agora vai sair.
        if PostRedirect.objects.filter(post__slug=self.old_slug).exclude(pk=self.pk).exists():
            raise ValidationError(
                {"old_slug": "Outros redirecionamentos apontam para este endereço. Mude-os primeiro."}
            )

    def __str__(self):
        return f"/posts/{self.old_slug}/ → {self.post.get_absolute_url()}"
