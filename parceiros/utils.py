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
    Insere `snippet` no fim da seção em que cai o N-ésimo parágrafo.

    O banner entra logo antes do primeiro <h2> de primeiro nível que
    vem depois do N-ésimo parágrafo. Assim ele nunca separa uma frase
    do exemplo que ela apresenta ("como:" + bloco de código).

    Parágrafos dentro de listas, tabelas, citações ou blocos de código
    não contam. Sem <h2> depois do parágrafo, o banner entra logo após
    ele; com menos parágrafos, vai para o fim.
    """
    if not snippet:
        return html

    html = html or ""
    depth = 0
    count = 0
    after_paragraph = None

    for match in TAG.finditer(html):
        closing, name, self_closing = match.groups()

        if name is None:  # comentário
            continue

        name = name.lower()

        if name in VOID_TAGS or self_closing:
            continue

        if not closing:
            if name == "h2" and depth == 0 and after_paragraph is not None:
                return html[: match.start()] + snippet + html[match.start() :]
            depth += 1
            continue

        depth = max(depth - 1, 0)

        if name == "p" and depth == 0:
            count += 1
            if count == paragraph:
                after_paragraph = match.end()

    if after_paragraph is not None:
        return html[:after_paragraph] + snippet + html[after_paragraph:]

    return html + snippet
