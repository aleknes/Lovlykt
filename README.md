# Lovlykt

Lovlykt is a local proof of concept for exploring Norwegian legal AI with Lovdata's public current-law dataset.

The project is intentionally both a small app and a learning lab. It is meant to help compare practical LLM retrieval patterns: keyword search, vector search, hybrid RAG, RAG++-style retrieval, guided decision flows, tool use, and later MCP-style interfaces.

> Dette er juridisk informasjon, ikke juridisk rådgivning.

## What the PoC Proves

- Parse Lovdata's HTML-compatible XML law files into structured legal documents and provisions.
- Index one `article.legalArticle` as one primary searchable legal chunk.
- Search by exact legal references, keyword/full-text matching, and embeddings.
- Generate plain-language Norwegian explanations with citations to retrieved law sections.
- Compare retrieval modes on a small set of layman queries.

## Architecture

```text
Lovdata archive
  -> parser
  -> Postgres + pgvector
  -> hybrid retrieval
  -> Search mode / Ask mode web UI
```

The first implementation is **RAG++ lite**:

- exact reference detection for queries like `arbeidsmiljøloven § 15-7`;
- Postgres full-text search;
- pgvector semantic search;
- metadata-aware chunk text;
- simple score fusion;
- citation-first answer generation;
- follow-up questions when facts are missing.

## Setup

1. Copy environment defaults:

   ```bash
   cp .env.example .env
   ```

2. Start Postgres with pgvector:

   ```bash
   docker compose up -d
   ```

3. Install dependencies:

   ```bash
   uv sync
   ```

4. Place the Lovdata archive at:

   ```text
   data/raw/gjeldende-lover.tar.bz2
   ```

5. Ingest and embed:

   ```bash
   uv run lovlykt ingest
   uv run lovlykt embed
   ```

6. Run the app:

   ```bash
   uv run lovlykt serve
   ```

Open <http://127.0.0.1:8000>.

## Commands

```bash
uv run lovlykt ingest       # parse Lovdata current laws into Postgres
uv run lovlykt embed        # create missing OpenAI embeddings
uv run lovlykt serve        # local web app
uv run lovlykt eval         # compare retrieval modes on saved queries
uv run pytest               # tests
```

`OPENAI_API_KEY` is required only for embeddings and generated answers. Search mode works without it.

## Running With an OpenAI API Key

Developer-friendly option:

```bash
cp .env.example .env
# edit .env and set OPENAI_API_KEY
uv run lovlykt serve
```

Terminal-only option:

```bash
OPENAI_API_KEY="your_key_here" uv run lovlykt serve
```

Non-technical local option:

- Start Lovlykt with `uv run lovlykt serve`.
- Open <http://localhost:8000>.
- Paste an OpenAI API key into the password field under **Spør med AI-forklaring**.
- The key is used for that one local request only. Lovlykt does not save it, echo it back into the page, or commit it to git.

Do not paste API keys into GitHub, issues, screenshots, or committed files. If a key is accidentally shared, rotate it in the OpenAI dashboard.

## Dataset

The current laws archive comes from Lovdata's public data API:

<https://api.lovdata.no/v1/publicData/get/gjeldende-lover.tar.bz2>

Lovdata's XML/HTML format documentation:

<https://api.lovdata.no/xmldocs>

## Git

Remote repository:

<https://github.com/aleknes/Lovlykt>
