from __future__ import annotations

import json
from collections.abc import Iterable

import psycopg
from pgvector.psycopg import register_vector
from psycopg.rows import dict_row

from lovlykt.models import ParsedDocument


def connect(database_url: str) -> psycopg.Connection:
    conn = psycopg.connect(database_url, row_factory=dict_row)
    try:
        register_vector(conn)
    except psycopg.ProgrammingError:
        # First run: the vector extension may not exist until init_db() creates it.
        pass
    return conn


def init_db(conn: psycopg.Connection) -> None:
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS ingestion_runs (
                id BIGSERIAL PRIMARY KEY,
                archive_path TEXT NOT NULL,
                archive_sha256 TEXT NOT NULL,
                started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                completed_at TIMESTAMPTZ,
                document_count INTEGER NOT NULL DEFAULT 0,
                article_count INTEGER NOT NULL DEFAULT 0,
                error_count INTEGER NOT NULL DEFAULT 0,
                errors JSONB NOT NULL DEFAULT '[]'::jsonb
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (
                id BIGSERIAL PRIMARY KEY,
                source_file TEXT NOT NULL UNIQUE,
                dok_id TEXT NOT NULL,
                ref_id TEXT NOT NULL,
                title TEXT NOT NULL,
                short_title TEXT NOT NULL DEFAULT '',
                language TEXT NOT NULL DEFAULT '',
                ministry TEXT NOT NULL DEFAULT '',
                legal_area TEXT NOT NULL DEFAULT '',
                date_in_force TEXT NOT NULL DEFAULT '',
                last_change_in_force TEXT NOT NULL DEFAULT '',
                last_changed_by TEXT NOT NULL DEFAULT '',
                metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        cur.execute("ALTER TABLE documents DROP CONSTRAINT IF EXISTS documents_dok_id_key")
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS legal_articles (
                id BIGSERIAL PRIMARY KEY,
                document_id BIGINT NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                source_file TEXT NOT NULL,
                lovdata_url TEXT NOT NULL,
                paragraph_name TEXT NOT NULL DEFAULT '',
                article_dom_id TEXT NOT NULL DEFAULT '',
                heading TEXT NOT NULL DEFAULT '',
                heading_path TEXT[] NOT NULL DEFAULT '{}',
                plain_text TEXT NOT NULL DEFAULT '',
                amendment_notes TEXT NOT NULL DEFAULT '',
                html TEXT NOT NULL DEFAULT '',
                search_text TEXT NOT NULL DEFAULT '',
                search_vector tsvector NOT NULL DEFAULT ''::tsvector,
                embedding vector(1536),
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        cur.execute(
            "ALTER TABLE legal_articles "
            "DROP CONSTRAINT IF EXISTS legal_articles_document_id_lovdata_url_key"
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS article_links (
                id BIGSERIAL PRIMARY KEY,
                article_id BIGINT NOT NULL REFERENCES legal_articles(id) ON DELETE CASCADE,
                href TEXT NOT NULL,
                label TEXT NOT NULL DEFAULT '',
                target_type TEXT NOT NULL DEFAULT '',
                UNIQUE(article_id, href, label)
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS retrieval_evals (
                id BIGSERIAL PRIMARY KEY,
                query TEXT NOT NULL,
                expected_citation TEXT NOT NULL DEFAULT '',
                mode TEXT NOT NULL,
                observed_article_ids BIGINT[] NOT NULL DEFAULT '{}',
                notes TEXT NOT NULL DEFAULT '',
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
            """
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_legal_articles_search "
            "ON legal_articles USING GIN(search_vector)"
        )
        cur.execute(
            "CREATE INDEX IF NOT EXISTS idx_legal_articles_embedding "
            "ON legal_articles USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100)"
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_documents_title ON documents USING GIN(to_tsvector('norwegian', title || ' ' || short_title))")
    conn.commit()


def start_ingestion_run(conn: psycopg.Connection, archive_path: str, archive_hash: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO ingestion_runs (archive_path, archive_sha256) VALUES (%s, %s) RETURNING id",
            (archive_path, archive_hash),
        )
        run_id = cur.fetchone()["id"]
    conn.commit()
    return int(run_id)


def finish_ingestion_run(
    conn: psycopg.Connection,
    run_id: int,
    document_count: int,
    article_count: int,
    errors: list[str],
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE ingestion_runs
            SET completed_at = now(),
                document_count = %s,
                article_count = %s,
                error_count = %s,
                errors = %s::jsonb
            WHERE id = %s
            """,
            (document_count, article_count, len(errors), json.dumps(errors), run_id),
        )
    conn.commit()


def upsert_documents(conn: psycopg.Connection, documents: Iterable[ParsedDocument]) -> tuple[int, int]:
    document_count = 0
    article_count = 0
    with conn.cursor() as cur:
        for doc in documents:
            document_count += 1
            cur.execute(
                """
                INSERT INTO documents (
                    source_file, dok_id, ref_id, title, short_title, language, ministry,
                    legal_area, date_in_force, last_change_in_force, last_changed_by, metadata
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
                ON CONFLICT (source_file) DO UPDATE SET
                    dok_id = EXCLUDED.dok_id,
                    ref_id = EXCLUDED.ref_id,
                    title = EXCLUDED.title,
                    short_title = EXCLUDED.short_title,
                    language = EXCLUDED.language,
                    ministry = EXCLUDED.ministry,
                    legal_area = EXCLUDED.legal_area,
                    date_in_force = EXCLUDED.date_in_force,
                    last_change_in_force = EXCLUDED.last_change_in_force,
                    last_changed_by = EXCLUDED.last_changed_by,
                    metadata = EXCLUDED.metadata,
                    updated_at = now()
                RETURNING id
                """,
                (
                    doc.source_file,
                    doc.dok_id,
                    doc.ref_id,
                    doc.title,
                    doc.short_title,
                    doc.language,
                    doc.ministry,
                    doc.legal_area,
                    doc.date_in_force,
                    doc.last_change_in_force,
                    doc.last_changed_by,
                    json.dumps(doc.metadata, ensure_ascii=False),
                ),
            )
            document_id = cur.fetchone()["id"]
            cur.execute("DELETE FROM article_links WHERE article_id IN (SELECT id FROM legal_articles WHERE document_id = %s)", (document_id,))
            cur.execute("DELETE FROM legal_articles WHERE document_id = %s", (document_id,))
            for article in doc.articles:
                article_count += 1
                cur.execute(
                    """
                    INSERT INTO legal_articles (
                        document_id, source_file, lovdata_url, paragraph_name, article_dom_id,
                        heading, heading_path, plain_text, amendment_notes, html,
                        search_text, search_vector
                    )
                    VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                        %s, to_tsvector('norwegian', %s)
                    )
                    RETURNING id
                    """,
                    (
                        document_id,
                        article.source_file,
                        article.lovdata_url,
                        article.paragraph_name,
                        article.article_id,
                        article.heading,
                        article.heading_path,
                        article.plain_text,
                        article.amendment_notes,
                        article.html,
                        _article_search_text(doc, article),
                        _article_search_text(doc, article),
                    ),
                )
                article_id = cur.fetchone()["id"]
                for link in article.links:
                    cur.execute(
                        """
                        INSERT INTO article_links (article_id, href, label, target_type)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT DO NOTHING
                        """,
                        (article_id, link.href, link.text, classify_href(link.href)),
                    )
    conn.commit()
    return document_count, article_count


def classify_href(href: str) -> str:
    if href.startswith("lov/"):
        return "law"
    if href.startswith("forskrift/"):
        return "regulation"
    if href.startswith("#"):
        return "internal"
    return "external"


def _article_search_text(doc: ParsedDocument, article) -> str:
    return "\n".join(
        part
        for part in [
            doc.title,
            doc.short_title,
            doc.legal_area,
            " > ".join(article.heading_path),
            article.heading,
            article.plain_text,
            article.amendment_notes,
        ]
        if part
    )
