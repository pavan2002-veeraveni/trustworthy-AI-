"""Retrieval, repair history, analytics and trace read APIs."""
from fastapi import APIRouter, Depends

from app.agents.retriever_agent import RetrieverAgent
from app.api.deps import Config, CurrentUser, Db, Limited, Llm, Paging, require_roles
from app.core.errors import NotFound
from app.database.models import GenerationRun
from app.repositories import generation as repo
from app.schemas.api import SearchRequest, envelope
from app.services import analytics

router = APIRouter()
StaffOnly = Depends(require_roles("admin", "developer"))


def _run(db, generation_id: str) -> GenerationRun:
    run = db.get(GenerationRun, generation_id)
    if not run:
        raise NotFound("Generation not found")
    return run


@router.post("/retrieval/search", tags=["retrieval"], dependencies=[Limited])
def search(body: SearchRequest, db: Db, provider: Llm, settings: Config, _user: CurrentUser):
    results = RetrieverAgent(db, provider, settings.chunk_size).retrieve(body.query, body.top_k)
    return envelope(results, embedding_model=provider.embedding_model, top_k=body.top_k)


@router.get("/repair/history/{generation_id}", tags=["repair"], dependencies=[StaffOnly])
def repair_history(generation_id: str, db: Db):
    run = _run(db, generation_id)
    return envelope([repo.row(r) for r in repo.repairs(db, run.id)],
                    total_attempts=run.attempts, status=run.status)


@router.get("/analytics/dashboard", tags=["analytics"])
def dashboard(db: Db, _user: CurrentUser):
    return envelope(analytics.dashboard(db))


@router.get("/traces", tags=["traces"], dependencies=[StaffOnly])
def list_traces(db: Db, paging: Paging):
    rows, total = repo.list_traces(db, paging.q, paging.offset, paging.size)
    return envelope([repo.row(t) for t in rows], **paging.meta(total))


@router.get("/traces/{generation_id}", tags=["traces"], dependencies=[StaffOnly])
def trace(generation_id: str, db: Db):
    return envelope(repo.trace_document(db, _run(db, generation_id)))
