"""
Limpa resumos salvos com tags ou códigos HTML (ex.: "come&ccedil;amos").

Eles apareciam assim na meta description, no Google e nos cards.
Usa update() para não alterar o updated_at (o conteúdo não mudou).
A lógica fica copiada aqui para a migração não depender de código
que pode mudar no futuro.
"""

import re
from html import unescape

from django.db import migrations
from django.utils.html import strip_tags

BLOCK_TAGS = re.compile(
    r"</?(p|div|h[1-6]|li|ul|ol|br|hr|blockquote|pre|table|tr|td|th|section|figure|figcaption)\b[^>]*>",
    re.IGNORECASE,
)


def clean(text):
    text = unescape(strip_tags(BLOCK_TAGS.sub(" ", text)))
    return " ".join(text.split())


def clean_excerpts(apps, schema_editor):
    for name in ("Post", "PostTranslation"):
        model = apps.get_model("blog", name)
        dirty = model.objects.filter(excerpt__regex=r"[&<]")

        for pk, excerpt in dirty.values_list("pk", "excerpt"):
            cleaned = clean(excerpt)
            if cleaned != excerpt:
                model.objects.filter(pk=pk).update(excerpt=cleaned)


class Migration(migrations.Migration):
    dependencies = [
        ("blog", "0019_affiliate_fields"),
    ]

    operations = [
        migrations.RunPython(clean_excerpts, migrations.RunPython.noop),
    ]
