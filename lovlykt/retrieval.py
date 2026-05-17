from __future__ import annotations

import re
from collections.abc import Sequence

import psycopg

from lovlykt.models import SearchResult
from lovlykt.parser import detect_reference_query


def search(
    conn: psycopg.Connection,
    query: str,
    embedding: Sequence[float] | None = None,
    limit: int = 8,
) -> list[SearchResult]:
    exact_results = _exact_reference_search(conn, query, limit=limit)
    keyword_results = _keyword_search(conn, query, limit=limit * 2)
    vector_results = _vector_search(conn, embedding, limit=limit * 2) if embedding else []
    return _fuse_results(exact_results, keyword_results, vector_results, limit)


def _exact_reference_search(conn: psycopg.Connection, query: str, limit: int) -> list[dict]:
    title, paragraph = detect_reference_query(query)
    if not paragraph:
        return []
    title_clause = ""
    params: list[object] = [paragraph, paragraph.replace("§", "§ ")]
    if title:
        title_clause = "AND lower(d.title || ' ' || d.short_title) LIKE %s"
        params.append(f"%{title}%")
    params.append(limit)
    with conn.cursor() as cur:
        cur.execute(
            f"""
            SELECT la.*, d.title AS document_title, d.short_title, d.dok_id
            FROM legal_articles la
            JOIN documents d ON d.id = la.document_id
            WHERE (la.paragraph_name = %s OR la.heading ILIKE '%%' || %s || '%%')
            {title_clause}
            ORDER BY length(la.heading), la.id
            LIMIT %s
            """,
            params,
        )
        return [dict(row, _score=100.0, _reason="exact") for row in cur.fetchall()]


def _keyword_search(conn: psycopg.Connection, query: str, limit: int) -> list[dict]:
    ts_query = _keyword_tsquery(query)
    domain_boost, topic_boost = _keyword_boosts(query)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT la.*, d.title AS document_title, d.short_title, d.dok_id,
                   ts_rank_cd(la.search_vector, to_tsquery('norwegian', %s))
                   + CASE
                       WHEN lower(d.title || ' ' || d.short_title) LIKE %s THEN 8
                       ELSE 0
                     END
                   + CASE
                       WHEN lower(la.heading || ' ' || la.plain_text) LIKE %s THEN 4
                       ELSE 0
                     END AS _score
            FROM legal_articles la
            JOIN documents d ON d.id = la.document_id
            WHERE la.search_vector @@ to_tsquery('norwegian', %s)
               OR lower(d.title || ' ' || d.short_title || ' ' || la.heading || ' ' || la.plain_text) LIKE lower(%s)
            ORDER BY _score DESC NULLS LAST, la.id
            LIMIT %s
            """,
            (ts_query, domain_boost, topic_boost, ts_query, f"%{query}%", limit),
        )
        return [dict(row, _reason="keyword") for row in cur.fetchall()]


def _vector_search(
    conn: psycopg.Connection,
    embedding: Sequence[float] | None,
    limit: int,
) -> list[dict]:
    if not embedding:
        return []
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT la.*, d.title AS document_title, d.short_title, d.dok_id,
                   1 - (la.embedding <=> %s::vector) AS _score
            FROM legal_articles la
            JOIN documents d ON d.id = la.document_id
            WHERE la.embedding IS NOT NULL
            ORDER BY la.embedding <=> %s::vector
            LIMIT %s
            """,
            (list(embedding), list(embedding), limit),
        )
        return [dict(row, _reason="vector") for row in cur.fetchall()]


def _fuse_results(
    exact_results: list[dict],
    keyword_results: list[dict],
    vector_results: list[dict],
    limit: int,
) -> list[SearchResult]:
    fused: dict[int, dict] = {}
    for weight, rows in [(3.0, exact_results), (1.4, keyword_results), (1.0, vector_results)]:
        for index, row in enumerate(rows):
            article_id = int(row["id"])
            score = float(row.get("_score") or 0) + (1 / (index + 1))
            if article_id not in fused:
                fused[article_id] = {**row, "_score": 0.0, "_reasons": set()}
            fused[article_id]["_score"] += weight * score
            fused[article_id]["_reasons"].add(row.get("_reason", "hybrid"))

    ranked = sorted(fused.values(), key=lambda row: row["_score"], reverse=True)[:limit]
    return [_row_to_result(row) for row in ranked]


def _row_to_result(row: dict) -> SearchResult:
    text = row.get("plain_text") or row.get("amendment_notes") or ""
    snippet = text[:420] + ("..." if len(text) > 420 else "")
    reasons = row.get("_reasons") or {row.get("_reason", "hybrid")}
    return SearchResult(
        article_id=int(row["id"]),
        document_title=row["document_title"],
        short_title=row.get("short_title") or "",
        dok_id=row["dok_id"],
        lovdata_url=row["lovdata_url"],
        paragraph_name=row.get("paragraph_name") or "",
        heading=row.get("heading") or "",
        heading_path=list(row.get("heading_path") or []),
        snippet=snippet,
        rank=float(row.get("_score") or 0),
        match_reason="+".join(sorted(reasons)),
    )


def _expand_query(query: str) -> str:
    additions: list[str] = []
    lowered = query.lower()
    expansions = {
        "sjef": "arbeidsgiver virksomhet",
        "si meg opp": "oppsigelse oppsigelsesvern arbeidsforhold",
        "oppsagt": "oppsigelse oppsigelsesvern arbeidsforhold",
        "sparken": "oppsigelse avskjed arbeidsforhold",
        "syk": "sykdom sykmeldt arbeidsufør",
        "pasient": "pasient bruker helsehjelp rett",
    }
    for needle, extra in expansions.items():
        if needle in lowered:
            additions.append(extra)
    return " ".join([query, *additions])


def _keyword_tsquery(query: str) -> str:
    expanded = _expand_query(query)
    terms = re.findall(r"[0-9A-Za-zÆØÅæøå]{3,}(?:-[0-9A-Za-zÆØÅæøå]{1,})?", expanded)
    stopwords = {"kan", "når", "jeg", "meg", "har", "hvilke", "rettigheter"}
    unique_terms = []
    for term in terms:
        normalized = term.lower()
        if normalized in stopwords or normalized in unique_terms:
            continue
        unique_terms.append(normalized)
    if not unique_terms:
        return "lov"
    return " | ".join(unique_terms)


def _keyword_boosts(query: str) -> tuple[str, str]:
    lowered = query.lower()
    if any(term in lowered for term in ["sjef", "oppsagt", "oppsig", "sparken", "syk"]):
        return "%arbeidsmiljø%", "%oppsig%"
    if "pasient" in lowered:
        return "%pasient%", "%rett%"
    return "%__lovlykt_no_boost__%", "%__lovlykt_no_boost__%"
