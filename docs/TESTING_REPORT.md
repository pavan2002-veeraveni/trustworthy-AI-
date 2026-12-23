# Testing report (23 December 2026)

Environment: Python 3.13, Node 22, PostgreSQL 16. No OpenAI key; no container registry access.

| Check | Result |
|---|---|
| Backend pytest on SQLite (unit, integration, API, streaming, OpenAI provider stub) | 43 passed |
| Same suite on PostgreSQL | 43 passed |
| Migration upgrade, downgrade, upgrade, `alembic check` on PostgreSQL | Passed, no drift |
| Frontend `tsc --noEmit` and `vite build` | Passed (bundle-size warning, about 1 MB) |
| Frontend Vitest (form, workspace, API error, dashboard, SSE parser) | 5 passed |
| Browser run on the live stack: upload, generate, stream, evaluate, search, export, dark mode | Passed |
| Mobile width (390 px), five pages, horizontal overflow | None |
| `docker compose config` | Valid |
| `docker compose up` | **Not run** |
| Any call to a real OpenAI model | **Not run** |

## Defects found and fixed during verification
1. Each repair rebuilt the conversation from the original prompt, so earlier errors were lost.
   History now accumulates; a regression test covers it.
2. The API returned internal database fields inside the accepted note. Test added.
3. Evaluation runs crowded the history list; a Source column was added.

## Commands
    cd backend && python -m pytest
    TEST_DATABASE_URL=postgresql+psycopg://USER:PASS@localhost:5432/tgai_test python -m pytest
    cd frontend && npm test && npm run build

Use a throwaway database for `TEST_DATABASE_URL`: the suite drops all tables.
