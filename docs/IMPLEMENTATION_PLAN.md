# Implementation roadmap and phase status

| Phase | Deliverable | Status | Verified by |
|---|---|---|---|
| 1 Inspection | Gap report | Done | CODEBASE_ANALYSIS.md |
| 2 Architecture, schema | Design documents | Done | — |
| 3 Backend foundation | Config, logging, errors, models, migration | Done | upgrade, downgrade, `alembic check` |
| 4 Ingestion, retrieval | Chunking, embeddings, cosine top-K | Done | unit and integration tests |
| 5 Structured generation | Generator, validator | Done | tests |
| 6 Repair | Targeted, bounded loop | Done | tests |
| 7 Grounding | Citation validator, grounding gate | Done | tests |
| 8 Hallucination | Evaluator, before/after experiment | Done (mock) | tests; needs real-model run |
| 9 Streaming | SSE with final validation | Done | tests, browser run |
| 10 Critic | Checklist + model review | Done | tests |
| 11 Frontend | 10 pages | Done | build, browser run |
| 12 Testing | Pytest, Vitest | Done | TESTING_REPORT.md |
| 13 Docker | Dockerfiles, Compose | Written, **not run** | `docker compose config` only |
| 14 Evidence, docs | Reports, traces, README | Done (mock) | files in `backend/reports/mock` |
| 15 End-to-end | Live stack on PostgreSQL | Done without containers | browser script |

Remaining: run the experiments with a real key, spot-check judge labels by hand, run Docker Compose.
