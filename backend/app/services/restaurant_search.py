import re
import unicodedata
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session, selectinload

from app.models.models import Restaurante, Tags

STOPWORDS = {
    "a", "as", "o", "os", "e", "ou", "de", "da", "do", "das", "dos",
    "em", "na", "no", "nas", "nos", "para", "pra", "por", "com", "sem",
    "um", "uma", "uns", "umas", "que", "qual", "quais", "onde", "como",
    "quero", "queria", "gostaria", "preciso", "estou", "procurando",
    "comer", "beber", "jantar", "almocar", "almoco", "lanche", "hoje",
    "amanha", "agora", "aqui", "perto", "mim", "algo", "algum", "alguma",
    "bom", "boa", "bons", "boas", "melhor", "melhores", "top", "mais",
    "restaurante", "restaurantes", "lugar", "lugares", "opcao", "opcoes",
    "sugestao", "sugestoes", "indica", "indique", "recomenda", "recomende",
    "ola", "oi", "tudo", "bem", "favor",
}


def strip_accents(text: str) -> str:
    return "".join(
        ch
        for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)
    )


def extract_search_keywords(text: str | None, max_keywords: int = 6) -> list[str]:
    """Extrai palavras-chave relevantes de uma busca ou pergunta do usuario."""
    if not text:
        return []

    raw_tokens = re.findall(r"[0-9A-Za-zÀ-ÿ]+", text)
    keywords: list[str] = []
    seen_normalized: set[str] = set()

    for token in raw_tokens:
        norm = strip_accents(token.lower())
        if len(norm) < 3 or norm in STOPWORDS or norm in seen_normalized:
            continue
        seen_normalized.add(norm)
        keywords.append(token.lower())
        if len(keywords) >= max_keywords:
            break

    return keywords


def _keyword_filter(keyword: str):
    variants = {keyword}
    stripped = strip_accents(keyword)
    if stripped != keyword:
        variants.add(stripped)

    clauses = []
    for term in variants:
        pattern = f"%{term}%"
        clauses.append(Restaurante.Nome.ilike(pattern))
        clauses.append(Restaurante.Endereço.ilike(pattern))
        clauses.append(Restaurante.tags.any(Tags.NomeTag.ilike(pattern)))
    return or_(*clauses)


def _match_score(restaurante: Restaurante, keywords: list[str]) -> tuple[int, float]:
    haystack_parts = [
        restaurante.Nome or "",
        restaurante.Endereço or "",
        *(t.NomeTag for t in restaurante.tags if t.NomeTag),
    ]
    haystack = strip_accents(" ".join(haystack_parts).lower())
    hits = sum(1 for kw in keywords if strip_accents(kw) in haystack)
    rating = float(restaurante.NotaGoogle) if restaurante.NotaGoogle is not None else 0.0
    return (hits, rating)


def search_restaurants_in_db(
    db: Session,
    query_text: str | None,
    limit: int = 30,
    require_all_keywords: bool = False,
    fill_with_top_rated: bool = False,
) -> list[Restaurante]:
    """
    Busca restaurantes no PostgreSQL por palavras-chave (nome, endereco e tags),
    ordenados por relevancia e NotaGoogle.
    """
    keywords = extract_search_keywords(query_text)

    if not keywords:
        if not fill_with_top_rated:
            return []
        return (
            db.query(Restaurante)
            .options(selectinload(Restaurante.tags))
            .order_by(Restaurante.NotaGoogle.desc().nullslast(), Restaurante.RestauranteID.asc())
            .limit(limit)
            .all()
        )

    per_keyword_filters = [_keyword_filter(kw) for kw in keywords]
    combined_filter = (
        and_(*per_keyword_filters)
        if require_all_keywords
        else or_(*per_keyword_filters)
    )

    candidate_limit = limit if require_all_keywords else limit * 3
    candidates = (
        db.query(Restaurante)
        .options(selectinload(Restaurante.tags))
        .filter(combined_filter)
        .order_by(Restaurante.NotaGoogle.desc().nullslast(), Restaurante.RestauranteID.asc())
        .limit(candidate_limit)
        .all()
    )

    if not require_all_keywords and candidates:
        candidates.sort(key=lambda r: _match_score(r, keywords), reverse=True)

    selected = candidates[:limit]

    if fill_with_top_rated and len(selected) < limit:
        selected_ids = {r.RestauranteID for r in selected}
        top_up_query = (
            db.query(Restaurante)
            .options(selectinload(Restaurante.tags))
            .order_by(Restaurante.NotaGoogle.desc().nullslast(), Restaurante.RestauranteID.asc())
        )
        if selected_ids:
            top_up_query = top_up_query.filter(~Restaurante.RestauranteID.in_(selected_ids))
        selected.extend(top_up_query.limit(limit - len(selected)).all())

    return selected
