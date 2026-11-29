![CI](https://github.com/SimaKogan/rag-atlas/actions/workflows/ci.yml/badge.svg)

![demo](docs/demo.gif)
# Atlas RAG

Production-shaped Retrieval-Augmented Generation service. FastAPI backend, Gemini on Vertex AI,
pgvector, Kafka ingestion pipeline and an evaluation suite built for non-deterministic output.

```
 client ──► FastAPI ──► Embeddings (Vertex text-embedding-005) ──► pgvector (HNSW, cosine)
              │  ▲                                                       ▲
              │  └── retrieval gate ► Gemini (grounded, cited answer)      │
              └──► Kafka topic documents.ingest ──► worker ───────────────┘
                                         └─► documents.ingest.dlq
```

## Design decisions
- **Retrieval gate.** Below a similarity floor the LLM is never called and the answer is a fixed refusal, so hallucination on out-of-scope questions is blocked by code and not left to prompting.
- **Grounded prompt + citations.** The model must cite `[n]`, and tests verify each citation points at a real source.
- **Pluggable providers/stores.** `PROVIDER=local` runs fully offline with deterministic embeddings and extractive answers, which keeps CI fast and free. `PROVIDER=vertex` uses Gemini.
- **Reliable ingestion.** Kafka consumer with manual offset commits and a dead-letter topic. Re-ingesting a `doc_id` replaces its chunks.

## Spring Boot gateway (`gateway/`)
Java 21 / Spring Boot 3 edge service in front of the Python backend.
- `POST /api/documents` validates, publishes to Kafka (`acks=all`, idempotent producer, keyed by `doc_id`) and returns **202 only after the broker acknowledged**. Broker failure gives 503.
- `POST /api/ask` proxies to FastAPI with timeouts. Upstream failure gives 502.
- API-key auth (constant-time compare), per-key rate limiting (429), RFC 7807 errors, `/actuator/health`.

```bash
cd gateway && mvn test
curl -X POST localhost:8080/api/ask -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
     -d '{"question":"How many vacation days do employees get?"}'
```

## Run
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload        # UI at http://localhost:8000, docs at /docs
```
Full stack (Postgres + Redpanda + API + worker): `docker compose up --build`.

Vertex AI: `gcloud auth application-default login`, then set `PROVIDER=vertex` and `GCP_PROJECT` in `.env`.
Tune `MIN_SCORE` for your embedding model (default 0.45 on Vertex).

## Testing non-deterministic AI
```bash
pytest -q                                              # offline, deterministic
EVAL_PROVIDER=vertex GCP_PROJECT=... pytest -q         # same suite against live Gemini
```
Instead of brittle exact-match checks, `tests/test_rag_eval.py` asserts properties (grounded, expected fact present,
valid citations, correct refusal) over repeated runs and requires a pass-rate threshold (`EVAL_RUNS`, `EVAL_PASS_RATE`).

## Roadmap
LLM-as-judge faithfulness scoring, Vertex AI Vector Search backend.

## Web client
Next.js chat UI in [`web/`](web/). Route handlers proxy to the gateway so the API key stays server-side.
