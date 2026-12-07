import re
from html import unescape

from django.utils.html import strip_tags
from django.utils.text import Truncator

EXCERPT_LENGTH = 155

# Palavras por minuto de um leitor médio em texto técnico.
WORDS_PER_MINUTE = 200

# Tags de bloco: viram espaço ao remover o HTML, para que
# "<h2>O erro</h2><p>Acontece" vire "O erro Acontece" e não "O erroAcontece".
# Tags inline (<strong>, <a>, <code>) não ganham espaço, para não separar palavras.
BLOCK_TAGS = re.compile(
    r"</?(p|div|h[1-6]|li|ul|ol|br|hr|blockquote|pre|table|tr|td|th|section|figure|figcaption)\b[^>]*>",
    re.IGNORECASE,
)


def html_to_text(html: str) -> str:
    """Converte HTML em texto corrido, preservando a separação entre blocos."""
    text = BLOCK_TAGS.sub(" ", html or "")
    text = unescape(strip_tags(text))
    return " ".join(text.split())


def make_excerpt(html: str, length: int = EXCERPT_LENGTH) -> str:
    """Resumo (meta description) gerado a partir do conteúdo HTML."""
    return Truncator(html_to_text(html)).chars(length)


def legacy_excerpt(html: str, length: int = EXCERPT_LENGTH) -> str:
    """
    Resumo como era gerado antes (palavras grudadas entre blocos).

    Usado só pelo comando regenerate_excerpts para reconhecer resumos
    automáticos antigos e não sobrescrever resumos escritos à mão.
    """
    return Truncator(unescape(strip_tags(html or ""))).chars(length)


def reading_minutes(html: str) -> int:
    """Tempo estimado de leitura em minutos (mínimo 1)."""
    words = len(html_to_text(html).split())
    return max(1, round(words / WORDS_PER_MINUTE))
