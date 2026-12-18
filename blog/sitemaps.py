from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Category, Post, PostRedirect
from ebooks.models import Ebook, EbookCategory


class PostSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        # Endereços redirecionados não entram: o Google veria um 301.
        return Post.objects.published().exclude(
            slug__in=PostRedirect.objects.values("old_slug"),
        )

    def lastmod(self, obj):
        return obj.updated_at


class CategorySitemap(Sitemap):
    protocol = "https"
    changefreq = "monthly"
    priority = 0.5

    def items(self):
        # Categoria vazia é página fina: fica fora do sitemap.
        published = Post.objects.published().values("category_id")
        return Category.objects.filter(pk__in=published).order_by("name")


class EbookCategorySitemap(Sitemap):
    protocol = "https"
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return EbookCategory.objects.filter(
            is_active=True,
        )

    def lastmod(self, obj):
        return None


class EbookSitemap(Sitemap):
    protocol = "https"
    changefreq = "weekly"
    priority = 0.8

    def items(self):
        return Ebook.objects.filter(
            is_published=True,
            category__is_active=True,
        ).select_related("category")

    def lastmod(self, obj):
        return obj.updated_at


class MainPagesSitemap(Sitemap):
    """Home, listagem do blog e biblioteca de ebooks."""

    protocol = "https"
    changefreq = "daily"

    def items(self):
        return ["blog:home", "blog:post_list", "ebooks:index"]

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return 1.0 if item == "blog:home" else 0.9


class StaticPagesSitemap(Sitemap):
    protocol = "https"
    changefreq = "yearly"
    priority = 0.3

    def items(self):
        return [
            "pages:about",
            "pages:about_author",
            "pages:contact",
            "pages:privacy",
            "pages:terms",
            "pages:disclaimer",
        ]

    def location(self, item):
        return reverse(item)
