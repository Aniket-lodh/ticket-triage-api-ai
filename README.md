# Policy-Grounded Ticket Triage API

*RAG backend for support tickets — ingest policies, retrieve with pgvector, classify and reply with Gemini.*

**Repository:** [github.com/Aniket-lodh/ticket-triage-api-ai](https://github.com/Aniket-lodh/ticket-triage-api-ai)

**What you get:** A small **FastAPI** service that reads internal **policy documents**, and when a **support ticket** arrives it (1) finds the right policy passages, (2) asks **Google Gemini** to classify the ticket and draft a reply grounded in those passages, and (3) flags cases that should go to a human.

**Who this is for:** Developers evaluating **RAG** (retrieval-augmented generation) for ops/support, or anyone who wants a concrete “ingest docs → embed → search → LLM” pipeline with **PostgreSQL + pgvector**, not a notebook demo.

---

## Contents

1. [Quick start](#quick-start-run-the-demo)
2. [High-level design](#high-level-design)
3. [The two main APIs](#the-two-main-apis)
4. [What happens when you triage](#what-happens-when-you-triage)
5. [Policy ingestion](#policy-ingestion)
6. [Tech stack](#tech-stack)
7. [Configuration](#configuration)
8. [Troubleshooting](#troubleshooting)
9. [Project layout](#project-layout)
10. [Development](#development)

---

## Quick start (run the demo)

**You need:** [uv](https://docs.astral.sh/uv/getting-started/installation/), [Docker](https://docs.docker.com/get-docker/), and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
cd ticket-triage-api-ai
uv sync
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=...

uv run task db_up
docker exec -i ticket-triage-db psql -U ticket_triage -d ticket_triage \
  < db/migrations/001_policy_chunks.sql

uv run task dev
```

Server: http://127.0.0.1:7897 — interactive docs at http://127.0.0.1:7897/docs

**Load sample policies** (each `document_title` is a separate indexed document; re-ingest replaces chunks for that title only):

```bash
for pair in \
  "sample_policies.md:support_policy" \
  "acme_billing_refunds_policy.md:billing_refunds_policy" \
  "acme_subscriptions_payments_policy.md:subscriptions_payments_policy"
do
  path="${pair%%:*}"
  title="${pair##*:}"
  curl -s -X POST http://127.0.0.1:7897/policies/ingest \
    -H "Content-Type: application/json" \
    -d "{\"source_path\": \"$path\", \"document_title\": \"$title\"}"
  echo
done
```

**Triage a ticket** (example from `data/sample_tickets.json`):

```bash
curl -s -X POST http://127.0.0.1:7897/triage \
  -H "Content-Type: application/json" \
  -d '{
    "subject": "Duplicate charge on March invoice",
    "body": "I was charged twice for invoice INV-8842 on my Pro plan. Please refund the duplicate $49 charge.",
    "customer_id": "cust_1044",
    "channel": "email"
  }' | jq .
```

First ingest downloads a small **Chonkie** neural chunking model on CPU; first triage calls Gemini for an embedding and again for classification.

---

## High-level design

End-to-end architecture for policy ingest, ticket triage, Gemini, Postgres/pgvector, and human-review escalation:

![High-level design diagram](HLD.png)

Source file: [`HLD.png`](HLD.png) (repository root). The mermaid diagrams below zoom into ingest and triage flows in more detail.

---

## The two main APIs

| Endpoint | Purpose |
|----------|---------|
| `GET /health` | Liveness check (`{"status":"ok"}`). |
| `POST /policies/ingest` | Index a markdown policy: chunk → embed → store in Postgres. |
| `POST /triage` | Embed ticket → search policies → LLM → risk flags → JSON response. |

### `POST /policies/ingest`

Send either `markdown` (string) or `source_path` (file under `data/`, e.g. `sample_policies.md`), plus `document_title` (default `support_policy`).

Response: `chunks_indexed`, `ingest_status` (`indexed` or `no_markdown`).

### `POST /triage`

| Field | Required | Meaning |
|-------|----------|---------|
| `subject` | yes | Ticket subject line. |
| `body` | yes | Customer message. |
| `channel` | no | e.g. `email`, `chat` (included in the embedding query). |
| `customer_id` | no | Passed to the LLM prompt for context. |

**Response fields:**

| Field | Meaning |
|-------|---------|
| `category` | `billing`, `technical`, `account`, `shipping`, or `other`. |
| `urgency` | `low` … `critical`. |
| `draft_reply` | Suggested first reply to the customer. |
| `citations` | Policy excerpts (from LLM-chosen chunk IDs, or top retrieval matches as fallback). |
| `needs_human_review` | `true` when rule-based risk checks fire. |
| `review_reasons` | Machine-readable tags (e.g. `billing_refund_keyword`, `no_policy_context`). |

Example response shape:

```json
{
  "category": "billing",
  "urgency": "high",
  "draft_reply": "Thank you for contacting support...",
  "citations": [
    {
      "chunk_id": "billing_refunds_policy:3",
      "document_title": "billing_refunds_policy",
      "excerpt": "Confirmed duplicate line items... refund within 3 business days.",
      "similarity_score": 0.82
    }
  ],
  "needs_human_review": true,
  "review_reasons": ["billing_refund_keyword", "high_urgency"]
}
```

---

## What happens when you triage

High level: **RAG** = retrieve relevant policy text, then **generate** an answer that must cite that context.

```mermaid
flowchart TD
  T[Ticket JSON] --> Q[Format retrieval query]
  Q --> E[Gemini embed RETRIEVAL_QUERY]
  E --> S[pgvector cosine search]
  S --> P[Top-k policy excerpts]
  P --> L[Gemini LLM JSON: category, urgency, reply, citation IDs]
  L --> C[Resolve citation rows]
  C --> R[RiskService rules]
  R --> O[TriageResponse]
```

Step by step:

1. **Query text** — Channel, subject, and body are combined for embedding (see `tickets/retrieval_query.py`).
2. **Vector search** — Ticket embedding is compared to stored policy chunk embeddings (cosine similarity, threshold + top-k).
3. **LLM** — Gemini receives the ticket and retrieved excerpts; it must return **JSON only** (`category`, `urgency`, `draft_reply`, `citation_chunk_ids`). Invalid citation IDs are stripped.
4. **Citations** — If the LLM listed chunk IDs, those rows are loaded; otherwise the API returns the retrieval matches (with `similarity_score`).
5. **Risk** — Separate **code rules** (not the LLM) set `needs_human_review`—for example refunds, high urgency, no policy hits, or LLM omitted citations when retrieval had matches.

---

## Policy ingestion

```mermaid
flowchart LR
  A[Markdown file] --> B[Chunking]
  B --> C[Gemini embed DOCUMENT]
  C --> D[(policy_chunks table)]
```

1. Markdown is split using **heading structure** (sections, tables kept intact on smaller sections; long prose may use Chonkie **NeuralChunker**).
2. Each chunk is embedded with Gemini task type `RETRIEVAL_DOCUMENT`.
3. Rows are stored in **`policy_chunks`**: `chunk_id`, `document_title`, `content`, `embedding vector(1536)`.
4. Re-ingest for a given `document_title` **deletes** existing rows for that title and inserts fresh chunks (simple replace-by-document).

Sample content in `data/`:

| File | Typical use in demos |
|------|----------------------|
| `sample_policies.md` | Broad handbook (billing, account, incidents, shipping). |
| `acme_billing_refunds_policy.md` | Duplicate charges, refunds, invoices (`INV-8842` style). |
| `acme_subscriptions_payments_policy.md` | Plans, Pro pricing, dunning, payment methods. |
| `sample_tickets.json` | Copy-paste bodies for manual `curl` tests. |

Optional visualization: `uv run python scripts/plot_policy_embeddings.py` → `tmp/policy_embeddings_2d.png` (UMAP of chunk vectors).

---

## Tech stack

| Layer | Choice |
|-------|--------|
| API | FastAPI, Pydantic v2, uvicorn |
| Database | PostgreSQL 16 + [pgvector](https://github.com/pgvector/pgvector), SQLAlchemy async |
| Embeddings & chat | Google Gemini HTTP API (`httpx`) |
| Chunking | [Chonkie](https://docs.chonkie.ai/) (neural + structural markdown) |
| Tooling | uv, pytest, ruff, taskipy, Docker Compose |

External services: **Gemini** (required for ingest embeddings and triage). **Postgres** runs locally via Compose; schema is applied with `db/migrations/001_policy_chunks.sql` (not auto-migrated on startup).

---

## Configuration

Copy `.env.example` → `.env`. Main variables:

| Variable | Default / notes |
|----------|-----------------|
| `DATABASE_URL` | `postgresql+asyncpg://ticket_triage:ticket_triage_dev@localhost:5432/ticket_triage` |
| `GEMINI_API_KEY` | **Required** for ingest and triage. |
| `GEMINI_API_BASE` | Gemini REST base URL. |
| `EMBEDDING_MODEL` | e.g. `gemini-embedding-001` |
| `EMBEDDING_DIMENSIONS` | `1536` (must match DB column) |
| `LLM_MODEL` | e.g. `gemini-2.5-flash` |
| `POLICY_TOP_K` | Max chunks passed to LLM after search (`5`). |
| `SIMILARITY_THRESHOLD` | Minimum cosine similarity (`0.75`); raise = stricter retrieval. |
| `POLICY_CHUNK_*`, `POLICY_NEURAL_MODEL` | Chunk size, overlap, neural model for long sections. |
| `LLM_TIMEOUT_SECONDS`, `LLM_MAX_RETRIES` | HTTP resilience for Gemini. |

---

## Troubleshooting

| Symptom | Likely cause | What to do |
|---------|----------------|------------|
| `503` + Gemini error on triage | Bad/missing API key, quota, or model name | Check `detail` in JSON response; verify `.env`. |
| Empty `citations` / “no policy excerpts” in logs | Nothing above `SIMILARITY_THRESHOLD`, or empty DB | Re-run ingest; lower threshold (e.g. `0.65`) temporarily. |
| Ingest `chunks_indexed: 0` | Missing file or empty markdown | Check `source_path` relative to `data/`. |
| SQL errors on triage | Migration not applied | Run `001_policy_chunks.sql` as in quick start. |
| Slow first ingest | Neural chunker model download | One-time; uses CPU by default. |

---

## Project layout

```
HLD.png                  # High-level design diagram (see README)
data/                    # Sample policies and tickets
db/migrations/           # SQL schema (pgvector)
scripts/                 # Optional embedding plots
src/ticket_triage/
  api/routes.py          # POST /policies/ingest, POST /triage
  clients/               # gemini_embedding_client, gemini_llm_client
  chunking/              # policy_chunker.py
  repositories/          # PolicyRepository (search + upsert)
  services/              # policy_service, triage_service, risk_service
  schemas/triage.py      # API contracts
tests/                   # Unit tests + optional Postgres integration
docker-compose.yml       # ticket-triage-db
pyproject.toml           # deps and taskipy tasks
```

Code style: thin HTTP layer, logic in `services/`, SQL in `repositories/`, settings via `pydantic-settings` (see `.cursor/rules/self-documenting-code.mdc`).

---

## Development

```bash
uv run task check      # ruff + unit tests
uv run task test_all   # includes integration test (needs Postgres + migration)
uv run task lint_fix   # auto-fix ruff issues
```

| Task | Command |
|------|---------|
| API with reload | `uv run task dev` |
| Database up / down | `uv run task db_up` / `uv run task db_down` |
| Unit tests only | `uv run task test` |
| Add dependency | `uv add <package>` |

Integration tests are marked `@pytest.mark.integration` and skip automatically if Postgres is unavailable.

---

## Design choices (short)

- **Structured LLM output** — Triage fields are schema-constrained JSON, validated into `LLMTriageClassification`.
- **Humans in the loop** — `RiskService` encodes escalation rules in plain Python, testable without calling Gemini.
- **Replace-by-document ingest** — Simple for portfolio scale; large prod systems might per-chunk upsert instead.
- **No secrets in repo** — Keys and model IDs only in environment variables.
