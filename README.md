# Trustworthy Generative AI Platform

Release-note generation where every output is validated, grounded in retrieved text, repaired when
it fails, reviewed by a critic and traced.

> **Before you submit:** everything in `backend/reports/mock/` and `backend/traces/examples/` was
> produced by an offline **mock** that copies corpus sentences and injects errors at fixed rates.
> It proves the pipeline works. It is **not** evidence about any model, including the before/after
> hallucination rates. Run the experiments with your own key (see *Assessment commands*).

## Objectives
Schema-conforming output, cited claims, a bounded generate → validate → repair loop, and measured
hallucination on held-out requests, with streaming as the extra mode and a critic as the stretch task.

## Stack
React, Vite, TypeScript, Tailwind, shadcn-style components, React Router, TanStack Query, Axios,
Recharts, React Hook Form, Zod · Python 3.12+, FastAPI, Pydantic v2, OpenAI SDK, NumPy,
SQLAlchemy 2, Alembic, Pytest, SSE · PostgreSQL 16 · Docker Compose.

## Architecture and agent workflow
Request → retrieval → generation → schema, citation and grounding checks → repair (max 3 drafts) →
critic (max 3) → accepted or structured failure. Diagrams: [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md).

## Folders
    backend/app/{agents,services,repositories,schemas,api/v1,database,core}
    backend/{corpus,data,scripts,tests,reports,traces}
    frontend/src/{components,pages,layouts,services,types,routes,test}
    database/{migrations,schema,init}
    docs/

## Database
12 tables for documents, runs, checks, repairs, traces and evaluation:
[docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md).

## Setup and installation
Needs Python 3.12+, Node 22+, PostgreSQL 16.

    createuser -P tgai && createdb -O tgai tgai        # once
    cd backend
    python -m venv .venv && source .venv/bin/activate  # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env                               # set DATABASE_URL and OPENAI_API_KEY
    cd ../frontend && npm ci

## Migrations
    cd backend && alembic upgrade head

## Run
    cd backend && uvicorn app.main:app --reload        # http://localhost:8000  (API docs at /docs)
    cd frontend && npm run dev                         # http://localhost:5173

First use: **Knowledge base → Index sample corpus**.

## Docker
    cp .env.example .env        # set POSTGRES_PASSWORD, optionally OPENAI_API_KEY
    docker compose up --build   # http://localhost:8080

The backend applies migrations on start. PostgreSQL data lives in the `pgdata` volume.
This has not yet been run end to end (only `docker compose config`).

## Tests
    cd backend && python -m pytest
    cd frontend && npm test && npm run build

## Assessment commands
From `backend/`, with the database migrated:

| Task | Command | Output in `reports/<provider>/` |
|---|---|---|
| 1 Structured output | `python schema_gen.py` | 20 notes, rejected raw outputs |
| 2 Repair loop | `python repair.py` | distribution, histogram, fed-back errors |
| 3 Grounding | `python grounding.py` | five retrievals, notes, rejected invented citation |
| 4 Hallucination | `python scripts/assessment.py task4` | labelled claims CSV, before/after rates |
| 5 Streaming | `python streaming.py` | three samples |
| Stretch critic | `python scripts/assessment.py critic` | improved-note count |
| Everything | `python scripts/assessment.py all` | all of the above plus example traces |

With `OPENAI_API_KEY` set, results go to `reports/openai/`. This makes several hundred paid API
calls. Afterwards, check a sample of the judge's labels by hand on the Hallucination page, then
re-export the CSV: the judge is a model too.

## Expected output (mock run, simulated)
20/20 schema-valid notes; 30 generations needing 1, 2, 3 attempts: 23, 5, 2; 368 labelled claims;
hallucination rate 14.67% baseline and 3.8% with the strict prompt; 3 notes improved by the critic.
A real model will give different numbers, possibly with a smaller or no improvement.

## API
[docs/API_DESIGN.md](docs/API_DESIGN.md) or `/docs`.

## Troubleshooting
- *Badge says MOCK*: no key was found, or `LLM_PROVIDER=mock`.
- *"No indexed documents for the current embedding model"*: press **Index sample corpus** again
  after switching provider. Re-upload your own files if needed.
- *Database connection errors*: check `DATABASE_URL` and that migrations ran.
- *429*: raise `RATE_LIMIT_PER_MINUTE`.
- *502 provider error*: check the key, model name and account quota.

## Security
Secrets come from the environment; `.env` is git-ignored. Uploads are UTF-8 `.txt` only, size-limited,
never written to disk. Queries go through the ORM, errors are sanitised, logs and traces redacted,
and CSV cells guarded against formula injection. Authentication uses `scrypt`-hashed passwords and
HS256 JWT tokens, with role-based access control (`admin`, `developer`, `end-user`). Optional demo
accounts are seeded only when `SEED_DEMO_USERS=true` and `DEMO_*_PASSWORD` environment variables are
explicitly supplied; no passwords or keys are hardcoded in the repository.

## Extra Mode & Sandbox Note (Task 5, Deliverable 10)
This project implements option **(a) streaming token output rendered progressively** over Server-Sent
Events (`POST /api/v1/generation/stream`), rather than option (c) code generation and execution.
Because no model-generated code is ever written to disk or executed, an OS/container execution
sandbox is not required for generation—host command-execution and filesystem escape risks are
eliminated by design. Streamed tokens are rendered in React as plain text (preventing XSS / HTML
injection) and remain explicitly unaccepted until the pipeline emits a `final` event after schema,
citation, grounding, and critic validation succeed. For running the application itself in isolated
environments, multi-stage Docker images run the backend as a non-root user (`app`, uid `10001`).

## Reflection
This project started from a simple idea: a model's output is a proposal, not a result. Pydantic
catches shape errors reliably, but a note can satisfy the schema and still be false, so validation had
to be layered. Schema checks come first, then citation ids, then a claim-by-claim comparison with the
retrieved text, and finally a critic. Each layer catches something the previous one cannot.

The repair loop showed how easy it is to get a feedback design subtly wrong. An early version rebuilt
the conversation from the original prompt on every retry, so the model never saw its earlier mistakes.
The tests passed for a two-attempt case, and only the end-to-end evidence exposed it. Merging only the
broken fields in code also proved safer than trusting an instruction to keep the rest unchanged.

Citations needed a similar compromise. The required schema holds one flat list, which cannot say which
chunk supports which change, so each change carries its own marker. Streaming added another constraint:
tokens must reach the user progressively without presenting an unverified draft as finished, so the UI
waits for the `final` validation event before accepting the note.

The main limit is measurement. The offline mock makes the system testable and reproducible, but its
hallucination rates are chosen by design and say nothing about a real model. With a real model, the
judge is itself fallible, so a human should review a sample of labels before the numbers are trusted.
A lexical check also misses paraphrase, and embedding retrieval can return weakly related chunks that
still look like valid sources. A valid citation id only proves the chunk exists and was retrieved; whether it
actually supports the sentence is a separate question, which is why the two checks are kept apart.

Next steps would be running the full suite against a live provider, adding a labelled human subset to
measure judge agreement, introducing a similarity threshold to refuse weak evidence, and executing
repeated runs to report variance across hallucination rates.
