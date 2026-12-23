from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from app.api.deps import Config, CurrentUser, Db, Llm, require_roles
from app.agents.retriever_agent import RetrieverAgent
from app.core.errors import NotFound
from app.database.models import EvaluationRun, GeneratedNote, GenerationRun
from app.repositories import generation as repo
from app.schemas.api import envelope
from app.services import analytics, reports
from app.services.evaluation import load_cases

router = APIRouter(prefix="/reports", tags=["reports"])
StaffOnly = Depends(require_roles("admin", "developer"))


def _download(content: str, media: str, name: str) -> Response:
    return Response(content, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/claims.csv", dependencies=[StaffOnly])
def claims(db: Db, evaluation_id: str = ""):
    query = select(EvaluationRun).order_by(EvaluationRun.created_at.desc()).limit(1)
    if evaluation_id:
        query = select(EvaluationRun).where(EvaluationRun.id == evaluation_id)
    record = db.scalar(query)
    if not record:
        raise NotFound("No evaluation to export")
    return _download(reports.claims_csv(db, record), "text/csv", "claims.csv")


@router.get("/metrics", dependencies=[StaffOnly])
def metrics(db: Db):
    return envelope({**analytics.latest_metrics(db), "attempt_histogram": analytics.attempt_histogram(db),
                     "critic_improved": db.query(GenerationRun).filter_by(improved_by_critic=True).count()})


@router.get("/notes")
def notes(db: Db, user: CurrentUser):
    query = (select(GeneratedNote, GenerationRun.provider)
             .join(GenerationRun, GenerationRun.id == GeneratedNote.run_id)
             .order_by(GeneratedNote.created_at))
    if user.role == "end-user":
        query = query.where(GeneratedNote.audience == "end-user")
    rows = db.execute(query)
    return envelope([{**repo.row(n), "simulated": p == "mock"} for n, p in rows])


@router.get("/traces", dependencies=[StaffOnly])
def traces(db: Db, limit: int = 100):
    runs = db.scalars(select(GenerationRun).order_by(GenerationRun.created_at.desc())
                      .limit(max(1, min(limit, 500))))
    return envelope([repo.trace_document(db, r) for r in runs])


@router.get("/retrieval", dependencies=[StaffOnly])
def retrieval(db: Db, provider: Llm, settings: Config):
    agent = RetrieverAgent(db, provider, settings.chunk_size)
    return envelope([{"query": c["prompt"], "results": agent.retrieve(c["prompt"], settings.top_k)}
                     for c in load_cases("dev_requests.json")[:5]])
