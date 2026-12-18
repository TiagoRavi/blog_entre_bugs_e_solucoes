"""
Detecta títulos de artigos parecidos, para evitar dois posts com a mesma
intenção de busca (eles disputam a mesma pesquisa e enfraquecem um ao
outro no Google).

É uma comparação simples de palavras, não de sentido: serve de aviso no
admin, não de bloqueio.
"""

import re
import unicodedata

# Palavras que aparecem em quase todo título e não dizem o assunto.
STOPWORDS = {
    "a", "o", "as", "os", "um", "uma", "uns", "umas", "de", "do", "da", "dos",
    "das", "em", "no", "na", "nos", "nas", "e", "ou", "com", "sem", "por",
    "para", "pra", "que", "como", "qual", "quais", "se", "seu", "sua", "seus",
    "suas", "voce", "eu", "meu", "minha", "ao", "aos", "mais", "menos", "ja",
    "nao", "sim", "ser", "sao", "e", "the", "vs", "x",
    # genéricas de título
    "guia", "completo", "completa", "pratico", "pratica", "praticos",
    "praticas", "iniciante", "iniciantes", "entenda", "aprenda", "aprendendo",
    "aprender", "basico", "basicos", "avancado", "exemplo", "exemplos",
    "passo", "simples", "explicacao", "dicas", "tudo", "sobre", "vale", "pena",
    "criando", "criar", "programacao", "linguagem",
    # o assunto do blog inteiro: quase todo título tem
    "python",
}

MIN_OVERLAP = 0.5


def title_keywords(title: str) -> set[str]:
    """Palavras que dizem o assunto do título, sem acento e sem as genéricas."""
    text = unicodedata.normalize("NFKD", title.lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    words = re.findall(r"[a-z0-9]+", text)
    return {w for w in words if w not in STOPWORDS}


def titles_overlap(a: str, b: str) -> bool:
    """
    True quando os títulos falam do mesmo assunto: as palavras em comum
    são pelo menos metade das palavras do título mais longo.
    """
    ka, kb = title_keywords(a), title_keywords(b)
    if not ka or not kb:
        return False
    shared = len(ka & kb)
    return shared / max(len(ka), len(kb)) >= MIN_OVERLAP
