# Deployment Guide (Docker, Staging & Production)

Three Compose stacks are provided:

| Stack | Compose file | Env template | Default URL | Demo users |
|---|---|---|---|---|
| Local / Base | `docker-compose.yml` | `.env.example` | http://localhost:8080 | Enabled |
| Staging | `docker-compose.staging.yml` | `.env.staging.example` | http://localhost:8081 | Enabled |
| Production | `docker-compose.prod.yml` | `.env.production.example` | http://localhost (behind TLS proxy) | Disabled |

## 1. Local Docker stack
```bash
cp .env.example .env            # set POSTGRES_PASSWORD and JWT_SECRET_KEY
docker compose up --build -d
```

## 2. Staging stack
```bash
cp .env.staging.example .env.staging   # set strong passwords and JWT_SECRET_KEY
docker compose -f docker-compose.staging.yml --env-file .env.staging up --build -d
```
- Runs a dedicated one-shot `migrate` service (`alembic upgrade head`) before `backend` starts.
- Runs 2 uvicorn workers with `SEED_DEMO_USERS=true` and `MOCK_FAULTS=true` for QA testing of RBAC roles and the repair loop.
- Rotates container JSON logs (`10m x 3`).

## 3. Production stack
```bash
cp .env.production.example .env.production
# Generate strong secrets:
#   openssl rand -hex 32
docker compose -f docker-compose.prod.yml --env-file .env.production up --build -d
```
- **Hardening applied:**
  - Multi-stage minimal `python:3.13-slim` backend running as non-root user `app` (uid `10001`).
  - Multi-stage `node:24-alpine` → `nginx:1.28-alpine` frontend with gzip, hashed asset caching, security headers, and SSE-safe proxying (`proxy_buffering off`).
  - Dedicated `migrate` container prevents migration race conditions across 4 uvicorn workers.
  - PostgreSQL stays on an `internal: true` network (`prod_internal`) with no published host ports.
  - `SEED_DEMO_USERS=false` and `MOCK_FAULTS=false` are enforced.
  - Required secrets (`POSTGRES_PASSWORD`, `JWT_SECRET_KEY`, `CORS_ORIGINS`) fail fast if unset.
- **TLS:** Terminate HTTPS in front of port `80` using a reverse proxy (Caddy, Traefik, Nginx, AWS ALB, or Cloudflare).
- **Bootstrap first production admin:**
  ```bash
  docker compose -f docker-compose.prod.yml --env-file .env.production exec backend \
    python -c "from app.database.session import get_sessionmaker; from app.database.models import User; from app.core.security import hash_password; \
    db=get_sessionmaker()(); db.add(User(username='admin', email='admin@your-domain.example', full_name='Admin', role='admin', password_hash=hash_password('CHANGE_ME_STRONG'), is_active=True)); db.commit()"
  ```
- **PostgreSQL backup:**
  ```bash
  docker compose -f docker-compose.prod.yml exec -T db pg_dump -U tgai_prod tgai_prod > backup.sql
  ```
