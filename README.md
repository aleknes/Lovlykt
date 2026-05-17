# Lovlykt

Lovlykt is a local proof of concept for exploring Norwegian legal AI with Lovdata's public current-law dataset.

The project is intentionally both a small app and a learning lab. It is meant to help compare practical LLM retrieval patterns using 2026 terminology: keyword retrieval, vector retrieval, hybrid search, classic two-step RAG, lightweight agentic retrieval, tool calling, realtime voice transport, and later MCP-style interfaces.

> Dette er juridisk informasjon, ikke juridisk rådgivning.

## What the PoC Proves

- Parse Lovdata's HTML-compatible XML law files into structured legal documents and provisions.
- Index one `article.legalArticle` as one primary searchable legal chunk.
- Search by exact legal references, keyword/full-text matching, and embeddings.
- Generate plain-language Norwegian explanations with citations to retrieved law sections.
- Compare retrieval modes on a small set of layman queries.
- Prove that voice input can sit in front of the same Ask pipeline without changing retrieval.
- Track which modern LLM/RAG concepts the project already demonstrates and which ones are still planned.

## Architecture

```text
Lovdata archive
  -> parser
  -> Postgres + pgvector
  -> hybrid retrieval
  -> Search mode / Ask mode / browser voice PoC
```

The first implementation is **hybrid RAG with lightweight agentic retrieval patterns**:

- exact reference detection for queries like `arbeidsmiljøloven § 15-7`;
- Postgres full-text search;
- pgvector vector similarity search over embeddings;
- metadata-aware chunk text;
- simple score fusion;
- citation-first answer generation;
- follow-up questions when facts are missing.

This repo previously used the shorthand `RAG++ lite`. That phrase is useful as a private nickname, but it is not a stable industry term. The more accurate description is:

- **vector retrieval** for embedding similarity search;
- **keyword/full-text retrieval** for lexical and exact legal language;
- **hybrid search** when both retrieval families are combined and fused;
- **classic two-step RAG** when retrieval happens before answer generation;
- **lightweight agentic retrieval** only for the parts that use conversational context, reference detection, and planned tool boundaries. A full agentic RAG system would let an LLM plan retrieval steps and call tools itself.

There is also a deliberately small **voice PoC** at `/voice`. It uses browser
speech recognition and speech synthesis when available, then posts the transcript
to the existing `/ask` flow. The point is architectural: future realtime calls
should be a transport/session adapter around the same retrieval and answer
boundary, not a separate legal reasoning path. The reminder contract is exposed
at `/api/voice/capabilities`.

## Learning Goal and Tracker

Learning goal: build a small, local legal AI assistant that shows the whole path from data ingestion to source-grounded answer generation, while making each LLM/RAG pattern explainable, testable, and replaceable.

Open <http://127.0.0.1:8000/learning> after starting the app to view the live tracker.

| Topic | Status | What this project demonstrates | Next learning step |
| --- | --- | --- | --- |
| Basic LLM usage | Check | Ask mode calls an OpenAI model through the Responses API. | Add structured output for machine-readable answers. |
| Prompting and grounding | Check | The prompt requires source-only answers and a legal-information disclaimer. | Test refusal behavior when sources are weak. |
| Embeddings | Check | Legal chunks are embedded and stored in pgvector. | Compare recall across embedding models. |
| Vector store | Check | Postgres + pgvector stores and searches embeddings. | Add richer metadata filters. |
| Keyword/BM25-style retrieval | Check | Postgres full-text search supports lexical legal lookup. | Compare against explicit BM25/semantic-ranker setups. |
| Hybrid search | Check | Exact reference, full-text, and vector results are fused. | Replace simple score fusion with reciprocal rank fusion and thresholds. |
| Classic two-step RAG | Check | Sources are retrieved first, then provided to the answer model. | Log retrieved context and responses for evaluation. |
| Agentic retrieval | Partial | Conversation history influences retrieval, but the model does not plan subqueries. | Add tool choice and query planning. |
| Tool calling | Partial | Search is isolated enough to expose as a tool, but not called by the model yet. | Define a search tool schema with provenance. |
| Realtime interactions | Partial | Browser speech recognition/synthesis wraps the existing Ask flow. | Add a realtime session adapter for turn-taking and streaming audio. |
| MCP interface | Planned | The architecture reserves MCP as a later integration layer. | Publish Lovlykt search as an MCP tool server. |
| Evaluation | Partial | `uv run lovlykt eval` compares retrieval modes on saved queries. | Add gold-set answer and citation metrics. |
| Safety and legal UX | Partial | UI and prompt clearly say legal information, not legal advice. | Add uncertainty markers and stronger fact-gathering flows. |

## Runtime Split

Lovlykt is not a fully dockerized application.

| Component | Runs where | How to start | Notes |
| --- | --- | --- | --- |
| Postgres + pgvector | Docker | `docker compose up -d` | Uses `pgvector/pgvector:pg16` and persists data in `./data/postgres`. |
| Python app, CLI, parser, retrieval, tests | Local machine | `uv run ...` | Uses the local Python environment managed by `uv` from `pyproject.toml` and `uv.lock`. |
| Lovdata source archive | Local filesystem | Put file in `data/raw/gjeldende-lover.tar.bz2` | Path can be changed with `LOVLYKT_ARCHIVE_PATH`. |
| OpenAI API calls | Local Python process | `uv run lovlykt embed` or web Ask mode | Requires `OPENAI_API_KEY`; the key is not stored by the web app. |

There is currently no app `Dockerfile`. If another agent needs to run the app, it should start Docker for Postgres only, then run the Python commands locally with `uv`.

## Requirements

- Docker with Docker Compose, for the database service.
- `uv`, for installing and running Python dependencies.
- Python `>=3.12`, resolved by `uv` according to `pyproject.toml`.
- Lovdata public current-laws archive at `data/raw/gjeldende-lover.tar.bz2`.
- Optional `OPENAI_API_KEY`, required for embeddings and AI-generated answers.

Python dependencies are declared in `pyproject.toml` and locked in `uv.lock`; this repo does not use `requirements.txt`.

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

The default database URL points at the Dockerized Postgres instance:

```text
postgresql://lovlykt:lovlykt@127.0.0.1:5432/lovlykt
```

## Commands

```bash
uv run lovlykt ingest       # parse Lovdata current laws into Postgres
uv run lovlykt embed        # create missing OpenAI embeddings
uv run lovlykt serve        # local web app
uv run lovlykt eval         # compare retrieval modes on saved queries
uv run pytest               # tests
```

`OPENAI_API_KEY` is required only for embeddings and generated answers. Search mode works without it.

`OPENAI_ANSWER_MODEL` controls the default model selected in the web UI. The Ask form also has an **OpenAI-modell** dropdown for choosing the answer model per conversation turn. `OPENAI_EMBEDDING_MODEL` controls retrieval embeddings and is used by `uv run lovlykt embed` and Ask-mode vector search.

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
