"""
Ajustes aplicados ao HTML do artigo na hora de exibir.

O conteúdo salvo no banco não é alterado. Assim, posts antigos
passam a sair corrigidos sem precisar editar um por um no admin.
"""

import re
from html import unescape
from functools import lru_cache

import nh3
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


HEADING = re.compile(r"<h([2-6])(?:\s[^>]*)?>(.*?)</h\1\s*>", re.IGNORECASE | re.DOTALL)
TAGS = re.compile(r"<[^>]+>")


def unwrap_empty_headings(html: str) -> str:
    """
    Troca por <p> os títulos (h2 a h6) sem texto, só com imagem ou link.

    O editor às vezes deixa um banner dentro de um <h2>. Para o Google e
    para leitores de tela isso é um título vazio, e o sumário do post
    (post-toc.js) ganha um item em branco. A imagem continua no lugar.
    """

    def replace(match):
        text = unescape(TAGS.sub("", match.group(2))).replace("\xa0", " ").strip()
        return match.group(0) if text else f"<p>{match.group(2)}</p>"

    return HEADING.sub(replace, html or "")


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


# ======================================================
# SANITIZAÇÃO
# ======================================================
# Só o staff escreve posts, mas uma conta de admin invadida poderia
# inserir <script> que roda para todos os leitores. A lista abaixo
# cobre o que o TinyMCE gera; o resto (script, onclick, javascript:)
# é removido.
ALLOWED_TAGS = {
    "a", "abbr", "b", "blockquote", "br", "caption", "cite", "code", "col",
    "colgroup", "dd", "del", "details", "div", "dl", "dt", "em", "figcaption",
    "figure", "h2", "h3", "h4", "h5", "h6", "header", "hr", "i", "iframe", "img", "ins",
    "kbd", "li", "mark", "ol", "p", "pre", "s", "section", "small", "span",
    "strong", "sub", "summary", "sup", "table", "tbody", "td", "tfoot", "th",
    "thead", "tr", "u", "ul",
}

ALLOWED_ATTRIBUTES = {
    "*": {"class", "id", "style", "title", "lang", "dir", "role", "tabindex"},
    "a": {"href", "rel", "target", "hreflang"},
    "img": {"src", "alt", "width", "height", "loading", "decoding", "srcset", "sizes"},
    "iframe": {"src", "width", "height", "title", "allow", "allowfullscreen", "loading"},
    "td": {"colspan", "rowspan", "headers"},
    "th": {"colspan", "rowspan", "headers", "scope"},
    "col": {"span"},
    "colgroup": {"span"},
    "ol": {"start", "reversed", "type"},
    "li": {"value"},
    "blockquote": {"cite"},
    "details": {"open"},
}

# Estilos que o TinyMCE usa (alinhamento, recuo, cor, tabelas).
ALLOWED_STYLES = {
    "text-align", "padding-left", "margin-left", "color", "background-color",
    "font-weight", "font-style", "text-decoration", "list-style-type",
    "width", "height", "vertical-align", "border-collapse",
}

# <iframe> só para vídeos do YouTube.
IFRAME_SRC = re.compile(
    r"^https://(www\.)?(youtube\.com|youtube-nocookie\.com)/embed/", re.IGNORECASE
)


def _filter_attribute(tag, attribute, value):
    if tag == "iframe" and attribute == "src" and not IFRAME_SRC.match(value):
        return None
    return value


def sanitize_html(html: str) -> str:
    """Remove do HTML o que pode executar código (script, on*, javascript:)."""
    return nh3.clean(
        html or "",
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        attribute_filter=_filter_attribute,
        generic_attribute_prefixes={"aria-"},
        filter_style_properties=ALLOWED_STYLES,
        # Mantém o rel do autor; o rel de afiliado é posto depois.
        link_rel=None,
        url_schemes={"http", "https", "mailto", "tel"},
    )


def prepare_content(html: str) -> str:
    # demote_h1 antes: <h1> não está na lista e perderia a tag.
    return mark_affiliate_links(
        trim_code_blocks(unwrap_empty_headings(sanitize_html(demote_h1(html))))
    )
