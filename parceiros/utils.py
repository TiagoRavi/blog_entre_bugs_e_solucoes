import re

# Abertura/fechamento de tags e comentários.
TAG = re.compile(r"<!--.*?-->|<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(/?)>", re.S)

VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

# O banner entra depois deste parágrafo. Antes disso o leitor
# ainda está entrando no assunto.
PARAGRAPH = 3


def insert_after_paragraph(html: str, snippet: str, paragraph: int = PARAGRAPH) -> str:
    """
    Insere `snippet` depois do N-ésimo parágrafo de primeiro nível.

    Parágrafos dentro de listas, tabelas, citações ou blocos de código
    não contam, para o banner não cair no meio deles. Se o texto tiver
    menos parágrafos, o banner vai para o fim.
    """
    if not snippet:
        return html

    depth = 0
    count = 0

    for match in TAG.finditer(html or ""):
        closing, name, self_closing = match.groups()

        if name is None:  # comentário
            continue

        name = name.lower()

        if name in VOID_TAGS or self_closing:
            continue

        if not closing:
            depth += 1
            continue

        depth = max(depth - 1, 0)

        if name == "p" and depth == 0:
            count += 1
            if count == paragraph:
                return html[: match.end()] + snippet + html[match.end() :]

    return (html or "") + snippet
