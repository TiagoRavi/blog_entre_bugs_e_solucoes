from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


# ======================================================
# QUERYSET
# ======================================================
class BannerQuerySet(models.QuerySet):
    def live(self, now=None) -> models.QuerySet:
        """Ativos e dentro do período de exibição (se houver)."""
        now = now or timezone.now()

        return self.filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now),
            Q(ends_at__isnull=True) | Q(ends_at__gte=now),
            is_active=True,
        )


# ======================================================
# BANNER
# ======================================================
class Banner(models.Model):
    """
    Banner de afiliado exibido nos artigos.

    Onde aparece:
    - posts escolhidos em "Fixar nestes posts" têm prioridade máxima;
    - depois, posts das categorias marcadas;
    - sem posts nem categorias, vale para o blog todo (banner geral).
    """

    class Position(models.TextChoices):
        TOP = "top", "Topo / carrossel"
        CONTENT = "content", "Meio do conteúdo"
        SIDEBAR = "sidebar", "Barra lateral"

    class Platform(models.TextChoices):
        AMAZON = "amazon", "Amazon"
        HOTMART = "hotmart", "Hotmart"
        SHOPEE = "shopee", "Shopee"
        MERCADO_LIVRE = "mercadolivre", "Mercado Livre"
        ALIEXPRESS = "aliexpress", "AliExpress"
        AWIN = "awin", "Awin"
        KIWIFY = "kiwify", "Kiwify"
        EDUZZ = "eduzz", "Eduzz"
        OTHER = "other", "Outra"

    class Language(models.TextChoices):
        ALL = "", "Todos os idiomas"
        PT_BR = "pt-br", "Português"
        EN = "en", "Inglês"
        ES = "es", "Espanhol"

    # --------------------------
    # Identificação
    # --------------------------
    name = models.CharField(
        max_length=120,
        verbose_name="Nome interno",
        help_text="Só aparece no admin e nos relatórios do GA4 (ex.: Acer Aspire 5 - Amazon).",
    )

    platform = models.CharField(
        max_length=20,
        choices=Platform.choices,
        default=Platform.AMAZON,
        verbose_name="Plataforma",
    )

    # --------------------------
    # Criativo
    # --------------------------
    image = models.ImageField(
        upload_to="parceiros/",
        width_field="image_width",
        height_field="image_height",
        verbose_name="Imagem",
        help_text=(
            "Tamanhos: topo/carrossel 1500×375 (proporção 4:1, igual para todos "
            "os banners do carrossel); meio do conteúdo 728×90 ou 336×280; "
            "barra lateral 300×250 ou 300×600."
        ),
    )
    image_width = models.PositiveIntegerField(null=True, editable=False)
    image_height = models.PositiveIntegerField(null=True, editable=False)

    image_mobile = models.ImageField(
        upload_to="parceiros/",
        width_field="image_mobile_width",
        height_field="image_mobile_height",
        blank=True,
        null=True,
        verbose_name="Imagem para celular",
        help_text=(
            "Opcional. Usada em telas de até 767px. Topo/carrossel: 800×500 "
            "(proporção 8:5). Meio do conteúdo: 320×100 ou 300×250."
        ),
    )
    image_mobile_width = models.PositiveIntegerField(null=True, editable=False)
    image_mobile_height = models.PositiveIntegerField(null=True, editable=False)

    alt_text = models.CharField(
        max_length=150,
        verbose_name="Texto alternativo",
        help_text="Descreve a oferta para leitores de tela e para o Google (ex.: Notebook Acer Aspire 5 na Amazon).",
    )

    url = models.URLField(
        max_length=1000,
        verbose_name="Link de afiliado",
    )

    # --------------------------
    # Onde exibir
    # --------------------------
    position = models.CharField(
        max_length=10,
        choices=Position.choices,
        default=Position.CONTENT,
        db_index=True,
        verbose_name="Posição",
    )

    categories = models.ManyToManyField(
        "blog.Category",
        blank=True,
        related_name="banners",
        verbose_name="Categorias",
        help_text="Deixe vazio (e sem posts fixados) para exibir no blog todo.",
    )

    posts = models.ManyToManyField(
        "blog.Post",
        blank=True,
        related_name="banners",
        verbose_name="Fixar nestes posts",
        help_text="Tem prioridade sobre os banners de categoria e os gerais.",
    )

    language = models.CharField(
        max_length=5,
        choices=Language.choices,
        default=Language.ALL,
        blank=True,
        verbose_name="Idioma",
        help_text="Use quando o link só serve para um público (ex.: Amazon Brasil → Português).",
    )

    priority = models.PositiveSmallIntegerField(
        default=0,
        verbose_name="Prioridade",
        help_text="Entre banners do mesmo nível, o de maior prioridade vence. Empates se revezam.",
    )

    # --------------------------
    # Período
    # --------------------------
    is_active = models.BooleanField(default=True, verbose_name="Ativo")

    starts_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Exibir a partir de",
        help_text="Deixe em branco para começar já.",
    )

    ends_at = models.DateTimeField(
        blank=True,
        null=True,
        verbose_name="Exibir até",
        help_text="Deixe em branco para exibir sem prazo. Útil para promoções (ex.: Black Friday).",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualizado em")

    objects = BannerQuerySet.as_manager()

    class Meta:
        verbose_name = "Banner de afiliado"
        verbose_name_plural = "Banners de afiliado"
        ordering = ["position", "-priority", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.get_position_display()})"

    # Proporções esperadas no carrossel (largura / altura).
    CAROUSEL_RATIO = 4.0
    CAROUSEL_MOBILE_RATIO = 1.6

    def ratio_warnings(self) -> list[str]:
        """Avisos quando a imagem do carrossel foge da proporção."""
        if self.position != self.Position.TOP:
            return []

        warnings = []
        checks = [
            ("imagem", self.image_width, self.image_height, self.CAROUSEL_RATIO, "1500×375"),
            (
                "imagem para celular",
                self.image_mobile_width,
                self.image_mobile_height,
                self.CAROUSEL_MOBILE_RATIO,
                "800×500",
            ),
        ]

        for label, width, height, expected, example in checks:
            if width and height and abs(width / height - expected) / expected > 0.1:
                warnings.append(
                    f"A {label} tem {width}×{height}px; no carrossel o ideal é {example}. "
                    "Ela aparece inteira, mas com faixas nas laterais ou em cima e embaixo."
                )

        if not self.image_mobile:
            warnings.append(
                "Sem imagem para celular, o carrossel usa a imagem larga (4:1) também no "
                "celular, onde o texto fica pequeno. Recomendado: 800×500."
            )

        return warnings

    def clean(self):
        if self.starts_at and self.ends_at and self.ends_at <= self.starts_at:
            raise ValidationError({"ends_at": "A data final deve ser depois da inicial."})
