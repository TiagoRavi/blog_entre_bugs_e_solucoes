"""
Ajustes aplicados ao HTML do artigo na hora de exibir.

O conteúdo salvo no banco não é alterado. Assim, posts antigos
passam a sair corrigidos sem precisar editar um por um no admin.
"""

import re
from functools import lru_cache

from django.conf import settings

# ======================================================
# LINKS DE AFILIADO
# ======================================================
A_TAG = re.compile(r"<a\b[^>]*>", re.IGNORECASE)
HREF_ATTR = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
REL_ATTR = re.compile(r"""\srel\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)

AFFILIATE_REL = ["sponsored", "nofollow", "noopener"]


@lru_cache(maxsize=None)
def _compiled_patterns(patterns: tuple) -> list:
    return [re.compile(p, re.IGNORECASE) for p in patterns]


def is_affiliate_url(url: str) -> bool:
    """True se a URL bate com algum padrão de AFFILIATE_LINK_PATTERNS."""
    patterns = _compiled_patterns(tuple(getattr(settings, "AFFILIATE_LINK_PATTERNS", ())))
    url = (url or "").strip()
    return any(p.search(url) for p in patterns)


def _href(tag: str) -> str:
    match = HREF_ATTR.search(tag)
    if not match:
        return ""
    return next(g for g in match.groups() if g is not None)


def _mark_tag(tag: str) -> str:
    rel_match = REL_ATTR.search(tag)
    tokens = []

    if rel_match:
        tokens = next(g for g in rel_match.groups() if g is not None).split()

    lowered = [t.lower() for t in tokens]
    tokens += [t for t in AFFILIATE_REL if t not in lowered]
    rel = f' rel="{" ".join(tokens)}"'

    if rel_match:
        # Substitui no lugar, para que aplicar duas vezes dê o mesmo HTML.
        tag = tag[: rel_match.start()] + rel + tag[rel_match.end() :]
        extra = ""
    else:
        extra = rel

    if "data-affiliate" not in tag.lower():
        extra += ' data-affiliate="content"'

    if not extra:
        return tag

    # Insere antes do ">" final (ou do "/>").
    end = -2 if tag.endswith("/>") else -1
    return tag[:end].rstrip() + extra + tag[end:]


def mark_affiliate_links(html: str) -> str:
    """Adiciona rel="sponsored nofollow noopener" aos links de afiliado."""

    def replace(match):
        tag = match.group(0)
        return _mark_tag(tag) if is_affiliate_url(_href(tag)) else tag

    return A_TAG.sub(replace, html or "")


def contains_affiliate_links(html: str) -> bool:
    return any(is_affiliate_url(_href(m.group(0))) for m in A_TAG.finditer(html or ""))


# ======================================================
# TÍTULOS
# ======================================================
H1_OPEN = re.compile(r"<h1(\s[^>]*)?>", re.IGNORECASE)
H1_CLOSE = re.compile(r"</h1\s*>", re.IGNORECASE)


def demote_h1(html: str) -> str:
    """
    Troca <h1> do conteúdo por <h2>.

    O título do post já é o <h1> da página. Um segundo <h1> confunde
    buscadores e fica fora do sumário (post-toc.js lê só h2 e h3).
    """
    html = H1_OPEN.sub(lambda m: f"<h2{m.group(1) or ''}>", html or "")
    return H1_CLOSE.sub("</h2>", html)


# ======================================================
# BLOCOS DE CÓDIGO
# ======================================================
TRAILING_CODE_NEWLINES = re.compile(r"\s+(</code>\s*</pre>)", re.IGNORECASE)


def trim_code_blocks(html: str) -> str:
    """
    Remove a quebra de linha que o TinyMCE salva antes de </code></pre>.

    Com white-space: pre, ela aparece como uma linha vazia no fim do bloco.
    """
    return TRAILING_CODE_NEWLINES.sub(r"\1", html or "")


def prepare_content(html: str) -> str:
    return mark_affiliate_links(trim_code_blocks(demote_h1(html)))
