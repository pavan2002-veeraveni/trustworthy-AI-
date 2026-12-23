# Trustworthy Generative AI Platform — Complete Project Documentation

**Assessment:** Topic 5 — Generative AI in Code (*Generation as an Action, with Validation and Grounding*)  
**Repository:** https://github.com/pavan2002-veeraveni/trustworthy-AI-  
**Live Deployment (Vercel Services Beta + Neon Postgres):** https://trustworthy-ai-platform.vercel.app  
**Last Updated:** 23 December 2026

> [!IMPORTANT]
> **Mock vs. Real Model Disclaimer:** All assessment metrics currently stored in `backend/reports/mock/` and `backend/traces/examples/` were generated using the deterministic offline **mock provider** (`mock-extractive-v1`, `mock-hashed-bow-512`, `rule_judge`). They prove the end-to-end validation, grounding, repair, critic, and evaluation pipelines work deterministically, **not** the real-world performance of OpenAI or any other LLM. Run `python scripts/assessment.py all` from `backend/` with a valid `OPENAI_API_KEY` to produce real model evidence in `backend/reports/openai/`.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Planning & Requirements Traceability](#2-planning--requirements-traceability)
3. [High-Level Architecture](#3-high-level-architecture)
4. [System Design](#4-system-design)
   - [4.1 Agentic Pipeline & State Machine](#41-agentic-pipeline--state-machine)
   - [4.2 Sequence Flow (Sync & SSE Streaming)](#42-sequence-flow-sync--sse-streaming)
   - [4.3 Core Engineering Decisions](#43-core-engineering-decisions)
   - [4.4 Database Design & Migrations](#44-database-design--migrations)
   - [4.5 Authentication, Authorization & RBAC Design](#45-authentication-authorization--rbac-design)
   - [4.6 API Design & SSE Contract](#46-api-design--sse-contract)
5. [Implementation Overview](#5-implementation-overview)
6. [Knowledge Corpus & Gathered Sources](#6-knowledge-corpus--gathered-sources)
7. [Execution & Deployment Guide](#7-execution--deployment-guide)
8. [CI/CD, Docker & Production Hardening](#8-cicd-docker--production-hardening)
9. [Testing Strategy & Verification Results](#9-testing-strategy--verification-results)
10. [Assessment Results & Metrics (Simulated / Mock)](#10-assessment-results--metrics-simulated--mock)
11. [Security Posture & Sandbox Note](#11-security-posture--sandbox-note)
12. [Known Limitations & Next Steps](#12-known-limitations--next-steps)
13. [Reflection](#13-reflection)

---

## 1. Executive Summary

The **Trustworthy Generative AI Platform** is a full-stack release-note generation system built around one core engineering principle: *a language model's output is a proposal, not a trusted result*. Every generated release note passes through layered automated checks before acceptance:

1. **Retrieval-Augmented Grounding:** Top-*k* corpus chunks are retrieved via cosine similarity over embeddings.
2. **Strict Schema Validation:** Output must conform to the Pydantic v2 `ReleaseNote` schema (`strict=True` on `breaking`).
3. **Citation Verification:** Every change entry must carry inline `[chunk-id]` markers matching chunks retrieved *for that exact request*; unknown IDs trigger a hard failure.
4. **Claim-Level Grounding Gate:** Individual factual claims are compared against cited evidence (`SUPPORTED` / `UNSUPPORTED` / `CONTRADICTED`).
5. **Bounded Targeted Repair Loop:** Failed drafts feed exact error text back into the conversation history (up to **3** attempts), merging only broken fields in code so valid fields remain untouched.
6. **Critic Review Loop (Stretch Task):** A checklist critic reviews accepted drafts and returns pass/fail reasons (up to **3** critiques).
7. **Evaluation & Human Review:** A held-out 30-case before/after experiment measures hallucination rate and severity score, with human label overrides in the UI.
8. **Streaming Extra Mode:** Server-Sent Events (SSE) stream tokens progressively while holding acceptance until the final validation event succeeds.
9. **Enterprise Platform Layer:** Full Authentication (`scrypt` + HS256 JWT), Role-Based Access Control (`admin`, `developer`, `end-user`), PostgreSQL persistence, multi-stage Docker stacks (local, staging, production), GitHub Actions CI, and live Vercel + Neon Postgres deployment.

---

## 2. Planning & Requirements Traceability

### 2.1 Learning Objectives & Evaluation Rubric

| Criterion | Marks | Target |
|---|---:|---|
| Schema-valid generation | 20 | 100% of accepted outputs parse into `ReleaseNote`. |
| Repair loop | 20 | Invalid output triggers targeted, bounded regeneration (max 3 attempts). |
| Grounding and citations | 20 | Every claim maps to a retrieved chunk ID; invented IDs rejected. |
| Hallucination measurement | 20 | Labelled sample (≥ 90 claims) with before/after rates & mitigation delta. |
| Multi-modal or streaming | 10 | One extra mode implemented with automated validation (Option A: SSE streaming). |
| Code quality | 10 | Typed, tested, deterministic where possible, pinned versions, clean hygiene. |
| Stretch task (bonus) | +5 | Critic agent checklist loop (max 3 critiques), reporting improved notes. |

### 2.2 Requirements-to-Artifact Traceability Matrix

| Requirement / Deliverable | Implementation | Evidence / Verification |
|---|---|---|
| Prerequisite: Pydantic v2 | `pydantic==2.14.4` in `backend/requirements.txt` | `backend/app/schemas/release_note.py` |
| Prerequisite: 20+ short documents | 22 docs in `backend/corpus/` (+ 8 web-gathered docs in `docs/gathered/`) | 30 documents / 50 chunks indexed in PostgreSQL & Neon |
| Task 1: `schema_gen.py`, 20 valid notes, rejected raw output | `backend/schema_gen.py`, `backend/app/services/schema_validator.py` | `backend/reports/mock/task1_notes.json` (20/20), `task1_rejected_outputs.json` |
| Task 2: `repair.py`, histogram (30 runs), verbatim error feedback | `backend/repair.py`, `backend/app/agents/repair_agent.py` | `task2_attempt_distribution.json`, `task2_histogram.png`, `task2_feedback_evidence.json` |
| Task 3: `grounding.py`, 5 queries, valid citations, invented ID failure | `backend/grounding.py`, `backend/app/agents/retriever_agent.py`, `citation_service.py` | `task3_retrieval.json`, `task3_grounded_notes.json`, `task3_invented_citation_rejected.json` |
| Task 4: 30 notes, ≥ 90 labelled claims CSV, before/after + mitigation | `backend/app/services/evaluation.py`, `backend/app/services/claims.py` | `task4_claims.csv` (368 claims), `task4_metrics.json`, 0 dev/eval overlap |
| Task 5: Streaming + auto validation + 3 samples + sandbox note | `backend/streaming.py`, `POST /api/v1/generation/stream`, `frontend/src/pages/Streaming.tsx` | `task5_stream_samples.json` (separated per attempt), sandbox note in `README.md` |
| Stretch: Critic loop (max 3), improved count | `backend/app/agents/critic_agent.py` | `stretch_critic.json` (3 improved, 29/30 accepted) |
| Pinned dependencies | Exact `==` in `backend/requirements.txt`; exact semver (no `^`/`~`) in `frontend/package.json` | Verified automatically |
| Structured JSON traces (≥ 3) | `backend/app/services/tracing.py` | `backend/traces/examples/{first_try,repaired,failed}.json` |
| README + 300-word reflection | `README.md` | Setup, commands, sandbox note, **333-word** reflection |
| Zero secrets / keys / PII in repo | Env-only config, `.gitignore`, `.vercelignore`, ephemeral JWT default | Verified with `git grep` (0 matches) |
| Auth & RBAC (user roles from `ReleaseNote.audience`) | `security.py`, `auth.py`, `users.py`, `deps.py`, `Login.tsx`, `Users.tsx` | Alembic `0002`, `test_auth_rbac.py` (5/5 passing) |

### 2.3 Held-Out Data Separation (Avoiding Data Leakage)

- **Development / tuning set:** `backend/data/dev_requests.json` — **5** requests (used for retrieval demonstrations and prompt iteration).
- **Held-out evaluation set:** `backend/data/eval_requests.json` — **30** requests (used strictly for Task 1, Task 2, Task 4, and Stretch critic measurement).
- **Overlap verified programmatically:** `set()` (**0** shared prompts).

---

## 3. High-Level Architecture

### 3.1 System Architecture Diagram

```mermaid
flowchart LR
  User["User (admin / developer / end-user)"] --> UI["React 19 + Vite + TypeScript SPA"]
  UI -->|"HTTPS REST & SSE + Bearer JWT"| Proxy["Nginx / Vite Proxy / Vercel Services"]
  Proxy --> API["FastAPI (/api/v1 & /health)"]
  API --> Auth["Auth & RBAC Middleware (scrypt + HS256 JWT)"]
  Auth --> Orch["Orchestrator (Event Generator)"]
  Orch --> Ret["RetrieverAgent"]
  Orch --> Gen["GeneratorAgent"]
  Orch --> Val["Schema Validator (Pydantic v2)"]
  Orch --> Cit["Citation Service"]
  Orch --> Eval["EvaluatorAgent (Grounding Gate)"]
  Orch --> Rep["RepairAgent (Targeted Merge)"]
  Orch --> Cri["CriticAgent (Checklist Loop)"]
  Ret & Gen & Eval & Cri --> LLM["LLMProvider (OpenAI SDK or MockProvider)"]
  API & Orch --> DB[("PostgreSQL 16/18/19 (Local / Docker / Neon)")]
  Orch --> Traces["JSON Trace Writer (backend/traces or /tmp/traces)"]
```

### 3.2 Technology Stack

| Layer | Technologies (Exact / Key Versions) |
|---|---|
| **Frontend** | React `19.3.1`, Vite `8.4.5`, TypeScript `7.1.2`, Tailwind CSS `4.3.5`, React Router `7.18.8`, TanStack Query `5.108.9`, Axios `1.23.0`, Recharts `3.11.3`, React Hook Form `7.94.0`, Zod `4.6.7`, Sonner, Lucide Icons |
| **Backend** | Python `3.13`, FastAPI `0.168.4`, Uvicorn `0.58.0`, Pydantic `2.14.4`, Pydantic Settings `2.16.4`, OpenAI SDK `3.76.1`, NumPy `2.5.5`, SQLAlchemy `2.1.10`, Alembic `1.20.1`, Psycopg v3 `3.3.10`, Matplotlib `3.11.2` |
| **Database** | PostgreSQL `16` (Docker / CI / Neon Serverless Postgres) & PostgreSQL `18` (local Windows) · SQLite in-memory/temp file for fast unit tests |
| **Security / Auth** | Python stdlib `hashlib.scrypt` (random 16-byte salt, constant-time `hmac.compare_digest`), HS256 JWT tokens, RBAC guards, CSV formula neutralization, trace redaction |
| **Testing** | Pytest `9.2.0`, HTTPX `0.29.0`, Vitest `5.1.2`, Testing Library, jsdom `31.3.0` |
| **DevOps / Cloud** | Docker (multi-stage non-root), Docker Compose (base, staging, prod), Nginx `1.28-alpine`, GitHub Actions CI, Vercel Services (Beta) + Neon Postgres |

### 3.3 Repository Structure

```text
tgai-platform/
├── .github/workflows/ci.yml           # 4-job CI: backend, Postgres 16, frontend, Docker + staging smoke test
├── backend/
│   ├── app/
│   │   ├── agents/                    # orchestrator, retriever, generator, repair, evaluator, critic
│   │   ├── api/
│   │   │   ├── deps.py                # DB, LLM, Paging, CurrentUser, require_roles, require_permission
│   │   │   └── v1/                    # auth, users, generation, validation, documents, insights, evaluation, reports
│   │   ├── core/                      # config, errors, logging, rate_limit, security
│   │   ├── database/                  # SQLAlchemy 2.0 models (12 tables) & session factory
│   │   ├── repositories/              # documents & generation persistence helpers
│   │   ├── schemas/                   # Pydantic v2 ReleaseNote & API envelopes
│   │   └── services/                  # chunking, citations, claims, llm, prompts, reports, tracing, users
│   ├── corpus/                        # 22 built-in Nimbus product release-note docs (.txt)
│   ├── data/                          # dev_requests.json (5) & eval_requests.json (30)
│   ├── reports/mock/                  # Deterministic mock evidence for Tasks 1-5 + Stretch
│   ├── scripts/assessment.py          # Unified CLI runner for all tasks
│   ├── tests/                         # conftest, unit, integration, openai stub, auth/RBAC (48 tests)
│   ├── traces/examples/               # first_try.json, repaired.json, failed.json
│   ├── schema_gen.py | repair.py | grounding.py | streaming.py
│   ├── Dockerfile                     # Multi-stage python:3.13-slim, non-root app (uid 10001)
│   └── requirements.txt               # Exact == pins
├── database/
│   ├── migrations/                    # Alembic env + 0001_initial_schema.py + 0002_add_auth_rbac.py
│   └── schema/schema.sql              # Plain SQL reference DDL
├── docs/
│   ├── gathered/                      # 8 web-researched AI safety/engineering .txt documents
│   ├── API_DESIGN.md | DATABASE_DESIGN.md | SYSTEM_DESIGN.md | TESTING_REPORT.md | DEPLOYMENT.md
│   └── PROJECT_DOCUMENTATION.md       # This master document
├── frontend/
│   ├── src/
│   │   ├── components/                # GenerationForm, RunViews, charts, ui
│   │   ├── layouts/AppLayout.tsx      # Role-filtered sidebar, user pill, theme toggle
│   │   ├── pages/                     # Login, Dashboard, Generate, Validation, Repairs, Knowledge,
│   │   │                              # Retrieval, Evaluation, Streaming, Traces, Reports, Users
│   │   ├── routes/index.tsx           # RequireAuth & RequireRole route guards
│   │   ├── services/                  # api.ts (Axios + JWT), auth.tsx, stream.ts (SSE fetch)
│   │   └── test/app.test.tsx          # 5 Vitest tests
│   ├── Dockerfile                     # Multi-stage node:24-alpine -> nginx:1.28-alpine
│   └── nginx.conf                     # Security headers, gzip, SSE-safe proxy
├── docker-compose.yml                 # Base stack (port 8080)
├── docker-compose.staging.yml         # Staging stack (port 8081, 2 workers, demo users, log rotation)
├── docker-compose.prod.yml            # Production stack (port 80, 4 workers, internal DB, no demo users)
├── vercel.json                        # Vercel Services config (frontend Vite + backend FastAPI)
└── README.md                          # Setup, commands, sandbox note, 333-word reflection
```

---

## 4. System Design

### 4.1 Agentic Pipeline & State Machine

```mermaid
stateDiagram-v2
  [*] --> RECEIVED
  RECEIVED --> RETRIEVING
  RETRIEVING --> FAILED: No indexed chunks for active embedding model
  RETRIEVING --> GENERATING
  GENERATING --> VALIDATING
  VALIDATING --> REPAIRING: Schema, citation, or grounding failure
  VALIDATING --> CRITIQUING: All validation checks pass
  CRITIQUING --> REPAIRING: Critic returns FAIL
  CRITIQUING --> ACCEPTED: Critic returns PASS
  REPAIRING --> GENERATING: Append error feedback & keep valid fields
  VALIDATING --> FAILED: 3rd failed validation draft
  CRITIQUING --> FAILED: 3rd failed critique
  ACCEPTED --> [*]
  FAILED --> [*]
```

### 4.2 Sequence Flow (Sync & SSE Streaming)

```mermaid
sequenceDiagram
  actor User
  participant UI as React SPA
  participant API as FastAPI Router
  participant Orch as Orchestrator
  participant Ret as RetrieverAgent
  participant Gen as GeneratorAgent
  participant Val as Schema / Citation / Grounding
  participant Cri as CriticAgent
  participant DB as PostgreSQL

  User->>UI: Submit release-note request
  UI->>API: POST /api/v1/generation/generate (or /stream) + Bearer JWT
  API->>API: Verify JWT & audience RBAC rule
  API->>Orch: events(request, stream)
  Orch->>DB: Insert generation_run (state=RECEIVED)
  Orch->>Ret: retrieve(query, top_k=4)
  Ret->>DB: Load embeddings for active model
  Ret-->>Orch: Ranked chunks + cosine scores
  loop Until accepted or max 3 validation failures / 3 critiques
    Orch->>Gen: generate(messages, temperature)
    opt stream=true
      Gen-->>UI: SSE event: token (progressive text)
    end
    Orch->>Val: validate_schema -> validate_citations -> evaluate_claims
    Orch->>DB: Persist validation_results & agent_traces
    alt Validation fails
      Orch->>Orch: RepairAgent.instruction(errors) + merge valid fields
      Orch->>DB: Persist repair_attempts
      Orch-->>UI: SSE event: repair
    else Validation passes
      Orch->>Cri: review(note, request, chunks, grounding)
      alt Critic fails
        Orch->>Orch: RepairAgent.instruction(critic reasons)
      else Critic passes
        Orch->>DB: Save generated_notes, mark run accepted
      end
    end
  end
  Orch-->>UI: SSE event: final (accepted | failed)
```

### 4.3 Core Engineering Decisions

- **Single shared orchestrator:** Both `POST /generation/generate` (sync) and `POST /generation/stream` (SSE) consume the exact same generator `Orchestrator.events()`, guaranteeing identical validation, grounding, repair, and critic guarantees.
- **Inline citations inside the required flat schema:** `ReleaseNote` specifies `citations: list[str]`. To bind every change entry to supporting text without breaking the required schema, each item in `changes` must include inline `[chunk-id]` markers, every marker must be present in the request's retrieved chunk set, and every marker must also appear in `citations`.
- **Code-enforced targeted repair:** Rather than relying solely on the LLM prompt to *"keep the rest unchanged"*, `RepairAgent.merge()` copies all non-broken fields directly from the previous draft in Python. `changes` and `citations` are treated as coupled fields and repaired together.
- **Accumulated repair history:** Each retry appends both the assistant's failed JSON and the exact verbatim error message as a user turn so the model sees its full mistake history across attempts 1 → 2 → 3.
- **Independent bounds:** Up to **3** failed validation drafts and up to **3** failed critiques.
- **Dedicated evaluation mode:** `evaluation.py` disables the grounding gate and critic so the raw generator is measured fairly. Mitigation uses a stricter system prompt while holding temperature, cases, and retrieval constant.
- **Judge hierarchy:** OpenAI mode uses an LLM judge at `temperature=0` (unparseable verdicts conservatively count as `UNSUPPORTED`). Offline mode uses a deterministic lexical rule judge. Human overrides on `/evaluation/claims/{id}/label` always take precedence.
- **Neon/Vercel URL normalization:** `normalize_database_url()` converts `postgresql://` and `postgres://` URLs to `postgresql+psycopg://` so SQLAlchemy 2.x always uses Psycopg v3.

### 4.4 Database Design & Migrations

12 application tables + `alembic_version` (all use UUID primary keys, indexed `created_at`, and `updated_at`):

```mermaid
erDiagram
  users ||--o{ generation_runs : requests
  documents ||--o{ document_chunks : has
  generation_runs ||--o| generated_notes : accepts
  generation_runs ||--o{ validation_results : checked_by
  generation_runs ||--o{ repair_attempts : repaired_by
  generation_runs ||--o{ agent_traces : traced_by
  evaluation_runs ||--o{ claims : contains
  generation_runs ||--o{ claims : produced
  claims ||--o{ claim_labels : labelled
  evaluation_runs ||--o{ evaluation_metrics : summarised
```

| Migration | Description |
|---|---|
| `0001_initial_schema.py` | Creates all 12 core tables, foreign keys (`ON DELETE CASCADE`, except `users` `RESTRICT`), unique constraints (`uq_document_chunks_chunk_key`, `uq_chunk_position`, `uq_generated_notes_run_id`, `uq_repair_attempt`, `uq_trace_step`, `uq_label_source`, `uq_metric_variant`), and B-tree indexes. |
| `0002_add_auth_rbac.py` | Extends `users` with `email` (unique), `full_name`, `role` (indexed: `admin`/`developer`/`end-user`), `password_hash`, and `is_active`. |

Embeddings are stored as JSON arrays tagged with `embedding_model`, avoiding hard dependency on PostgreSQL extensions while allowing safe provider switching and re-indexing.

### 4.5 Authentication, Authorization & RBAC Design

Roles mirror `ReleaseNote.audience` directly:

| Permission / Capability | `admin` | `developer` | `end-user` |
|---|:---:|:---:|:---:|
| View Dashboard & Knowledge Base | ✅ | ✅ | ✅ |
| Retrieval search (`/retrieval/search`) | ✅ | ✅ | ✅ |
| Generate / stream `end-user` release notes | ✅ | ✅ | ✅ |
| Generate / stream `developer` or `admin` notes | ✅ | ✅ | ❌ (`403`) |
| Upload / seed documents | ✅ | ✅ | ❌ (`403`) |
| Delete documents | ✅ | ❌ (`403`) | ❌ (`403`) |
| Validate raw output, view repairs & agent traces | ✅ | ✅ | ❌ (`403`) |
| View & run held-out evaluations | ✅ | ✅ | ❌ (`403`) |
| Override claim labels (human review) | ✅ | ❌ (`403`) | ❌ (`403`) |
| Export all reports & `claims.csv` | ✅ | ✅ | ❌ (`403`) |
| Manage users, roles, account status (`/users`) | ✅ | ❌ (`403`) | ❌ (`403`) |

**Security details:**
- Passwords hashed with `hashlib.scrypt` (`n=16384, r=8, p=1, dklen=32`) + random 16-byte salt; constant-time verification via `hmac.compare_digest`.
- HS256 JWT tokens signed with `JWT_SECRET_KEY` (ephemeral random secret generated if unset in non-prod).
- Self-registration (`POST /api/v1/auth/register`) always assigns `end-user` and ignores any client-supplied `role`.
- Every user has a unique username and email; multiple accounts can share the `end-user`, `developer`, or `admin` role.
- Admins cannot demote, deactivate, or delete themselves or the last active admin.
- Optional demo credential display (`GET /api/v1/auth/demo-accounts`) requires **both** `SEED_DEMO_USERS=true` and `EXPOSE_DEMO_CREDENTIALS=true` (both default to `false`).

### 4.6 API Design & SSE Contract

Standard envelopes:
- **Success:** `{"data": ..., "meta": {"page", "page_size", "total"} | null}`
- **Error:** `{"error": {"code", "message", "details"}}` (`400`, `401`, `403`, `404`, `409`, `413`, `422`, `429`, `500`, `502`)

| Group | Method & Path (`/api/v1/...`) | Auth / Roles |
|---|---|---|
| Health | `GET /health` *(outside prefix)* | Public |
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/demo-accounts` | Public |
| Auth | `GET /auth/me`, `POST /auth/logout` | Any authenticated |
| Users & RBAC | `GET /users`, `GET /users/rbac`, `POST /users`, `POST /users/{id}/role`, `POST /users/{id}/status`, `DELETE /users/{id}` | `admin` |
| Documents | `GET /documents`, `GET /documents/{id}` | Any authenticated |
| Documents | `POST /documents/upload`, `POST /documents/seed` | `admin`, `developer` |
| Documents | `DELETE /documents/{id}` | `admin` |
| Retrieval | `POST /retrieval/search` | Any authenticated |
| Generation | `POST /generation/generate`, `POST /generation/stream`, `GET /generation`, `GET /generation/{id}` | Any (`end-user` scoped to `end-user` audience / own runs) |
| Validation | `POST /validation/validate`, `GET /validation/{id}` | `admin`, `developer` |
| Repairs & Traces | `GET /repair/history/{id}`, `GET /traces`, `GET /traces/{id}` | `admin`, `developer` |
| Analytics | `GET /analytics/dashboard` | Any authenticated |
| Evaluation | `POST /evaluation/run`, `GET /evaluation`, `GET /evaluation/metrics`, `GET /evaluation/{id}` | `admin`, `developer` |
| Evaluation | `POST /evaluation/claims/{id}/label` | `admin` |
| Reports | `GET /reports/notes` | Any (`end-user` filtered to `end-user` audience) |
| Reports | `GET /reports/metrics`, `GET /reports/retrieval`, `GET /reports/traces`, `GET /reports/claims.csv` | `admin`, `developer` |

**SSE Event Sequence:** `status` → `retrieval` → per attempt: `attempt` → `token`… → `validation` → optionally `critique` and `repair` → always `final`. Only `final.status == "accepted"` represents a validated output.

---

## 5. Implementation Overview

### 5.1 Core Backend Modules
- **`ReleaseNote` Schema (`backend/app/schemas/release_note.py`):**
  - `title: str` (`max_length=80`)
  - `audience: Literal["developer", "end-user", "admin"]`
  - `summary: str` (`min_length=40, max_length=400`)
  - `changes: list[str]` (`min_length=2, max_length=8`)
  - `breaking: bool = Field(strict=True)`
  - `citations: list[str]`
- **Assessment entry points:** `backend/schema_gen.py`, `backend/repair.py`, `backend/grounding.py`, `backend/streaming.py` delegate cleanly to `backend/scripts/assessment.py`.
- **Serverless compatibility:** On Vercel (`VERCEL` env var set), `traces_dir` automatically redirects to `/tmp/traces` because the application filesystem is read-only.

### 5.2 Frontend Pages (12 Routes)
`/login`, `/` (Dashboard), `/generate`, `/validation`, `/repairs`, `/knowledge`, `/retrieval`, `/evaluation`, `/streaming`, `/traces`, `/reports`, `/users` (admin-only).

---

## 6. Knowledge Corpus & Gathered Sources

### 6.1 Built-In Product Corpus (`backend/corpus/` — 22 documents)
Short Nimbus product release-note documents covering: `api-rate-limits`, `api-tokens`, `attachments`, `audit-log`, `automations`, `backups`, `billing`, `calendar-sync`, `csv-export`, `dark-mode`, `data-residency`, `mobile-offline`, `notifications`, `pagination`, `performance`, `permissions`, `recurring-tasks`, `search`, `slack`, `sso`, `v1-deprecation`, and `webhooks`.

### 6.2 Web-Gathered Technical Reference Corpus (`docs/gathered/` — 8 documents)
Researched from authoritative sources, saved as UTF-8 `.txt` documents, and indexed into both local PostgreSQL and Neon Postgres:

1. `nist-ai-600-1-genai-profile.txt` — NIST AI 600-1 GenAI risk categories & AI RMF functions (4 chunks)
2. `owasp-llm-top-10-2025.txt` — OWASP Top 10 for LLM Applications v2.0 (4 chunks)
3. `rag-hallucination-mitigation.txt` — Grounding, citations, NLI verification & repair loops (4 chunks)
4. `eu-ai-act-gpai-summary.txt` — EU AI Act timeline, risk tiers, GPAI & Article 50 transparency (4 chunks)
5. `pydantic-v2-structured-outputs.txt` — Constrained decoding, `@model_validator`, bounded repair (3 chunks)
6. `llm-evaluation-benchmarks.txt` — RAGAS, TruLens, HaluEval, TruthfulQA, LLM-as-a-Judge biases (3 chunks)
7. `c2pa-content-provenance.txt` — Cryptographic Content Credentials & digital watermarking (3 chunks)
8. `fastapi-sqlalchemy2-postgresql.txt` — Pooling, Alembic migrations & least-privilege DB security (3 chunks)

Total indexed across both local PostgreSQL and Neon Postgres: **30 documents / 50 chunks**.

---

## 7. Execution & Deployment Guide

### 7.1 Local Development (Windows / PowerShell)
```powershell
# 1. Backend setup
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env   # set DATABASE_URL, JWT_SECRET_KEY, optional OPENAI_API_KEY & DEMO_*_PASSWORD

# 2. Database migrations
alembic upgrade head

# 3. Start API (use port 8001 if 8000 is occupied)
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# 4. Frontend setup & dev server (new terminal)
cd frontend
npm ci
npm run dev              # http://localhost:5173 (or pass -- --port 5174 with BACKEND_URL)
```

### 7.2 Assessment Commands (from `backend/`)
```powershell
python schema_gen.py                   # Task 1: 20 notes + rejected raw outputs
python repair.py                       # Task 2: 30 runs, histogram, feedback evidence
python grounding.py                    # Task 3: 5 retrievals, notes, rejected invented citation
python scripts/assessment.py task4     # Task 4: labelled claims CSV, before/after rates
python streaming.py                    # Task 5: 3 streamed validated samples (per attempt)
python scripts/assessment.py critic    # Stretch: critic improvement count
python scripts/assessment.py all       # Run everything + copy example traces
```

### 7.3 Docker Compose (Local, Staging & Production)
```bash
# Base stack (port 8080)
cp .env.example .env && docker compose up --build -d

# Staging stack (port 8081, 2 workers, demo accounts, log rotation)
cp .env.staging.example .env.staging
docker compose -f docker-compose.staging.yml --env-file .env.staging up --build -d

# Production stack (port 80 behind TLS proxy, 4 workers, internal DB, no demo users)
cp .env.production.example .env.production
docker compose -f docker-compose.prod.yml --env-file .env.production up --build -d
```

### 7.4 Cloud Deployment (Vercel Services + Neon Postgres)
- Configured in `vercel.json` using **Vercel Services (Beta)** combining `frontend` (Vite) and `backend` (FastAPI) under a single origin (`https://trustworthy-ai-platform.vercel.app`).
- Connected to **Neon Postgres Free** (`trustworthy-ai-db`, region `iad1`), auto-injecting `DATABASE_URL` and `DATABASE_URL_UNPOOLED`.
- Migrations and seeding run against `DATABASE_URL_UNPOOLED`.
- GitHub pushes to `main` automatically trigger both Vercel production deployment and GitHub Actions CI.

---

## 8. CI/CD, Docker & Production Hardening

### 8.1 GitHub Actions Pipeline (`.github/workflows/ci.yml`)

| Job | Runner / Services | Checks Performed |
|---|---|---|
| `backend-tests` | Ubuntu, Python 3.13 | Installs pinned deps, runs `pytest -v` (48 tests on SQLite). |
| `backend-postgres` | Ubuntu, Python 3.13 + `postgres:16-alpine` | `alembic upgrade head` → `downgrade base` → `upgrade head`, then full `pytest -v` against PostgreSQL 16. |
| `frontend-checks` | Ubuntu, Node 24 | `npm ci`, `npm test` (Vitest), `npm run build` (`tsc --noEmit && vite build`). |
| `docker-build` | Ubuntu, Docker Buildx | Validates `docker compose config` (base, staging, prod), builds both images with GHA cache, launches live staging stack, probes `/health`, `/`, unauth `401`, admin login with random ephemeral passwords, seeds corpus, verifies `>= 20` docs, tears down cleanly. |

### 8.2 Container Hardening
- **Backend (`backend/Dockerfile`):** Multi-stage `python:3.13-slim`, isolated `/opt/venv`, runs as non-root `app` (`uid 10001`), healthcheck on `/health`.
- **Frontend (`frontend/Dockerfile` + `nginx.conf`):** Multi-stage `node:24-alpine` → `nginx:1.28-alpine`, `server_tokens off`, security headers (`nosniff`, `SAMEORIGIN`, `strict-origin-when-cross-origin`, `Permissions-Policy`), gzip, immutable asset caching, `proxy_buffering off` for SSE, `Authorization` header forwarding.
- **Production isolation (`docker-compose.prod.yml`):** Dedicated one-shot `migrate` service prevents race conditions across 4 workers; PostgreSQL sits on `internal: true` network with no published ports; `SEED_DEMO_USERS=false`, `MOCK_FAULTS=false`, fail-fast required secrets.

---

## 9. Testing Strategy & Verification Results

| Check | Scope / Environment | Result |
|---|---|---|
| Backend Pytest (SQLite) | Unit, integration, pipeline, streaming, OpenAI stub, Auth & RBAC (`test_auth_rbac.py`) | **48 passed** |
| Backend Pytest (PostgreSQL 16 CI) | Same full suite + Alembic upgrade/downgrade/upgrade | **Passed** |
| Frontend Vitest | Form validation, generation workspace, API error handling, dashboard, SSE parser | **5 passed** |
| Frontend Type-check & Build | `tsc --noEmit && vite build` | **Passed** (~1.35s–2.5s) |
| Docker Builds & Staging Smoke Test (CI) | Compose config × 3, image builds × 2, live stack E2E checks | **Passed** |
| Local Live App Verification | PostgreSQL 18 + FastAPI (`:8001`) + Vite (`:5174`), RBAC `401`/`403`/`200` checks | **Passed** |
| Live Vercel Production Verification | `/`, `/login` → `200`, `/health` → `ok`, unauth → `401`, all 3 demo logins OK, `30` docs, live generation `accepted` (`api-rate-limits#0`), `0` runtime errors | **Passed** |
| Credential Hygiene Scan | `git grep` for hardcoded keys, passwords, fallback secrets | **0 matches** |

**Key GitHub Actions verified runs:**
- `f585ec2` — Initial push (3/3 jobs passed)
- `e533c7f` — Multi-stage Docker + staging/prod stacks + smoke test (4/4 jobs passed)
- `cf49623` — Secret hardening, sandbox note, 333-word reflection, split streamed attempts (4/4 jobs passed)

---

## 10. Assessment Results & Metrics (Simulated / Mock)

> [!WARNING]
> All numbers below are from `backend/reports/mock/` (`provider: "mock"`, `model: "mock-extractive-v1"`, `judge: "rule_judge"`). Replace with `backend/reports/openai/` results after running `python scripts/assessment.py all` with a real `OPENAI_API_KEY`.

| Task | Metric | Mock Result | Artifact |
|---|---|---:|---|
| **Task 1** | Schema-valid notes | **20 / 20** (100%) | `task1_notes.json`, `task1_rejected_outputs.json` |
| **Task 2** | Attempt distribution (30 runs) | 1 attempt: **23**, 2: **5**, 3: **2**, failed: **0** | `task2_attempt_distribution.json`, `task2_histogram.png`, `task2_feedback_evidence.json` |
| **Task 3** | Retrieval queries & grounded notes | **5** queries (top-4 cosine), **5** grounded notes, invented ID `made-up-doc#7` **rejected** | `task3_retrieval.json`, `task3_grounded_notes.json`, `task3_invented_citation_rejected.json` |
| **Task 4** | Baseline (30 notes, 184 claims) | 157 supported, 17 unsupported, 10 contradicted — **14.67%** rate, **0.2011** severity | `task4_claims.csv` (368 total), `task4_metrics.json` |
| **Task 4** | Mitigated: stricter prompt (184 claims) | 177 supported, 4 unsupported, 3 contradicted — **3.80%** rate, **0.0543** severity | **−10.87 pp** hallucination reduction (simulated) |
| **Task 5** | Streaming samples (SSE) | **3 / 3** accepted, `streamed_by_attempt` separated per attempt | `task5_stream_samples.json` |
| **Stretch** | Critic loop (30 runs, max 3) | **29 / 30** accepted, **3** failed first critique, **3** improved by critic (max 2 critiques used) | `stretch_critic.json` |

**Severity score formula (counts contradicted claims double):**

$$\text{severity\_score} = \frac{\text{unsupported} + 2 \times \text{contradicted}}{\text{total\_claims}}$$

---

## 11. Security Posture & Sandbox Note

- **Secrets management:** Loaded solely from environment variables or untracked `.env` files; `.env` is git-ignored and `.vercelignore` excludes local caches, tests, and env files.
- **Upload safety:** `.txt` UTF-8 only, max `200,000` bytes, rejects null bytes/binary data, sanitizes filenames into slugs, never writes uploaded bytes to disk.
- **Injection defenses:** SQLAlchemy parameterized queries only (zero string-formatted SQL); CSV exports prefix dangerous formula characters (`=`, `+`, `-`, `@`); React renders model output strictly as plain text (no `dangerouslySetInnerHTML`); logs and trace payloads redact sensitive fields.
- **Rate limiting & CORS:** Configurable per-minute rate limit (`RATE_LIMIT_PER_MINUTE`) and explicit `CORS_ORIGINS` allowlist.
- **Task 5 Deliverable 10 — Sandbox Note:** Option **(a) streaming token output** was implemented instead of option (c) code generation and execution. Because model output is **never written to disk as code or executed**, no execution sandbox (container/microVM) is required for generation—arbitrary code-execution and host escape risks are eliminated by design. Streamed tokens remain labeled unvalidated until the `final` event passes schema, citation, grounding, and critic verification.

---

## 12. Known Limitations & Next Steps

1. **Live LLM evaluation pending:** Run `python scripts/assessment.py all` from `backend/` with `OPENAI_API_KEY` to populate `backend/reports/openai/`, manually audit a sample of judge labels on the **Hallucination** page, and re-export `claims.csv`.
2. **Judge fallibility & lexical limits:** The offline rule judge misses paraphrases, and any LLM judge can make mistakes—spot-check human agreement (e.g., Cohen's kappa) on a manually labelled subset.
3. **Retrieval threshold:** Currently returns top-*k* chunks unconditionally; adding a minimum cosine-similarity threshold would allow refusing generation when retrieved evidence is weak.
4. **Statistical variance:** Repeating Task 4 across multiple runs/temperatures would report confidence intervals rather than single-run rates.
5. **Production auth hardening:** Before exposing publicly to untrusted users, disable `EXPOSE_DEMO_CREDENTIALS=false` and `SEED_DEMO_USERS=false`, rotate `JWT_SECRET_KEY`, and enforce HTTPS via an upstream reverse proxy / managed platform TLS.

---

## 13. Reflection

This project started from a simple idea: a model's output is a proposal, not a result. Pydantic catches shape errors reliably, but a note can satisfy the schema and still be false, so validation had to be layered. Schema checks come first, then citation ids, then a claim-by-claim comparison with the retrieved text, and finally a critic. Each layer catches something the previous one cannot.

The repair loop showed how easy it is to get a feedback design subtly wrong. An early version rebuilt the conversation from the original prompt on every retry, so the model never saw its earlier mistakes. The tests passed for a two-attempt case, and only the end-to-end evidence exposed it. Merging only the broken fields in code also proved safer than trusting an instruction to keep the rest unchanged.

Citations needed a similar compromise. The required schema holds one flat list, which cannot say which chunk supports which change, so each change carries its own marker. Streaming added another constraint: tokens must reach the user progressively without presenting an unverified draft as finished, so the UI waits for the `final` validation event before accepting the note.

The main limit is measurement. The offline mock makes the system testable and reproducible, but its hallucination rates are chosen by design and say nothing about a real model. With a real model, the judge is itself fallible, so a human should review a sample of labels before the numbers are trusted. A lexical check also misses paraphrase, and embedding retrieval can return weakly related chunks that still look like valid sources. A valid citation id only proves the chunk exists and was retrieved; whether it actually supports the sentence is a separate question, which is why the two checks are kept apart.

Next steps would be running the full suite against a live provider, adding a labelled human subset to measure judge agreement, introducing a similarity threshold to refuse weak evidence, and executing repeated runs to report variance across hallucination rates.
