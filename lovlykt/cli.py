from __future__ import annotations

import json
from pathlib import Path

import typer

from lovlykt.config import get_settings
from lovlykt.db import connect, finish_ingestion_run, init_db, start_ingestion_run, upsert_documents
from lovlykt.llm import LLMClient, LLMUnavailable
from lovlykt.parser import archive_sha256, iter_archive_documents, parse_document
from lovlykt.retrieval import search
from lovlykt.web import run_server

app = typer.Typer(help="Lovlykt: local Norwegian legal AI PoC.")


@app.command()
def ingest(limit: int | None = typer.Option(None, help="Limit files for quick experiments.")) -> None:
    """Parse the Lovdata current-laws archive into Postgres."""
    settings = get_settings()
    archive_path = settings.lovlykt_archive_path
    if not archive_path.exists():
        raise typer.BadParameter(f"Archive not found: {archive_path}")

    conn = connect(settings.database_url)
    init_db(conn)
    archive_hash = archive_sha256(archive_path)
    run_id = start_ingestion_run(conn, str(archive_path), archive_hash)

    parsed = []
    errors: list[str] = []
    for index, (source_file, html) in enumerate(iter_archive_documents(archive_path), start=1):
        if limit and index > limit:
            break
        try:
            doc = parse_document(source_file, html)
            if not doc.dok_id:
                errors.append(f"{source_file}: missing dok_id")
            parsed.append(doc)
        except Exception as exc:  # pragma: no cover - defensive ingestion logging
            errors.append(f"{source_file}: {exc}")

    document_count, article_count = upsert_documents(conn, parsed)
    finish_ingestion_run(conn, run_id, document_count, article_count, errors)
    typer.echo(f"Ingested {document_count} documents and {article_count} articles.")
    if errors:
        typer.echo(f"Warnings/errors: {len(errors)}")


@app.command()
def embed(batch_size: int = typer.Option(64, help="Embedding batch size.")) -> None:
    """Create missing embeddings for indexed legal articles."""
    settings = get_settings()
    try:
        llm = LLMClient(settings)
    except LLMUnavailable as exc:
        raise typer.BadParameter(str(exc)) from exc

    conn = connect(settings.database_url)
    init_db(conn)
    total = 0
    while True:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT la.id, d.title, d.short_title, d.legal_area, la.heading_path,
                       la.heading, la.plain_text, la.amendment_notes
                FROM legal_articles la
                JOIN documents d ON d.id = la.document_id
                WHERE la.embedding IS NULL
                ORDER BY la.id
                LIMIT %s
                """,
                (batch_size,),
            )
            rows = cur.fetchall()
        if not rows:
            break

        texts = [
            "\n".join(
                str(part)
                for part in [
                    row["title"],
                    row["short_title"],
                    row["legal_area"],
                    " > ".join(row["heading_path"] or []),
                    row["heading"],
                    row["plain_text"],
                    row["amendment_notes"],
                ]
                if part
            )
            for row in rows
        ]
        embeddings = llm.embed(texts)
        with conn.cursor() as cur:
            for row, embedding in zip(rows, embeddings, strict=True):
                cur.execute(
                    "UPDATE legal_articles SET embedding = %s WHERE id = %s",
                    (embedding, row["id"]),
                )
        conn.commit()
        total += len(rows)
        typer.echo(f"Embedded {total} articles...")
    typer.echo(f"Done. Embedded {total} articles.")


@app.command()
def eval() -> None:
    """Run a tiny retrieval comparison suite."""
    settings = get_settings()
    conn = connect(settings.database_url)
    init_db(conn)
    queries = [
        ("arbeidsmiljøloven § 15-7", "§15-7"),
        ("kan sjefen si meg opp når jeg er syk", "arbeidsmiljø"),
        ("hvilke rettigheter har jeg som pasient", "pasient"),
    ]
    output = []
    for query, expected in queries:
        results = search(conn, query, embedding=None, limit=5)
        output.append(
            {
                "query": query,
                "expected_hint": expected,
                "results": [
                    {
                        "citation": result.lovdata_url,
                        "title": result.document_title,
                        "heading": result.heading,
                        "reason": result.match_reason,
                    }
                    for result in results
                ],
            }
        )
    typer.echo(json.dumps(output, ensure_ascii=False, indent=2))


@app.command()
def serve(
    host: str = typer.Option("127.0.0.1", help="Host to bind."),
    port: int = typer.Option(8000, help="Port to bind."),
) -> None:
    """Run the local web app."""
    run_server(host=host, port=port)


@app.command()
def download(
    output: Path = typer.Option(
        Path("data/raw/gjeldende-lover.tar.bz2"),
        help="Where to save the public Lovdata current-laws archive.",
    ),
) -> None:
    """Print the Lovdata archive URL for manual download."""
    typer.echo("Download source:")
    typer.echo("https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2")
    typer.echo(f"Expected local path: {output}")
