from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import func, select

from app.api.deps import Config, Db, Limited, Llm, Paging, require_roles
from app.core.errors import Conflict, NotFound
from app.database.models import Claim, Document, EvaluationMetric, EvaluationRun
from app.database.session import get_sessionmaker
from app.repositories.generation import row
from app.schemas.api import EvaluationRequest, LabelRequest, envelope
from app.services import analytics, evaluation

router = APIRouter(prefix="/evaluation", tags=["evaluation"])
StaffOnly = Depends(require_roles("admin", "developer"))
AdminOnly = Depends(require_roles("admin"))


def _execute(provider, settings, evaluation_id: str) -> None:
    with get_sessionmaker()() as db:
        evaluation.execute(db, provider, settings, evaluation_id)


@router.post("/run", status_code=202, dependencies=[Limited, StaffOnly])
def run(body: EvaluationRequest, tasks: BackgroundTasks, db: Db, provider: Llm, settings: Config):
    if db.scalar(select(func.count()).select_from(EvaluationRun).where(EvaluationRun.status == "running")):
        raise Conflict("An evaluation is already running")
    if not db.scalar(select(func.count()).select_from(Document).where(Document.status == "indexed")):
        raise Conflict("Index the corpus before running an evaluation")
    record = evaluation.create_run(db, provider, body.name, body.sample_size)
    tasks.add_task(_execute, provider, settings, record.id)
    return envelope(row(record))


@router.get("", dependencies=[StaffOnly])
def list_evaluations(db: Db, paging: Paging):
    total = db.scalar(select(func.count()).select_from(EvaluationRun))
    rows = db.scalars(select(EvaluationRun).order_by(EvaluationRun.created_at.desc())
                      .offset(paging.offset).limit(paging.size))
    return envelope([row(r) for r in rows], **paging.meta(total))


@router.get("/metrics", dependencies=[StaffOnly])  # declared before /{evaluation_id} so it is not captured as an id
def metrics(db: Db):
    return envelope(analytics.latest_metrics(db))


@router.get("/{evaluation_id}", dependencies=[StaffOnly])
def detail(evaluation_id: str, db: Db, paging: Paging, variant: str = "", label: str = ""):
    record = db.get(EvaluationRun, evaluation_id)
    if not record:
        raise NotFound("Evaluation not found")
    claims = evaluation.claims_for(db, evaluation_id, variant)
    if paging.q:
        claims = [c for c in claims if paging.q.lower() in c.text.lower()]
    if label:
        claims = [c for c in claims if c.effective_label.label == label]
    page = claims[paging.offset: paging.offset + paging.size]
    variants = db.scalars(select(EvaluationMetric).where(EvaluationMetric.evaluation_id == evaluation_id)
                          .order_by(EvaluationMetric.variant))
    return envelope({**row(record), "variants": [row(m) for m in variants], "claims": [
        {**row(c), "label": c.effective_label.label, "label_source": c.effective_label.source,
         "reason": c.effective_label.reason} for c in page]}, **paging.meta(len(claims)))


@router.post("/claims/{claim_id}/label", dependencies=[AdminOnly])
def label_claim(claim_id: str, body: LabelRequest, db: Db):
    """Human review: overrides the judge and recomputes that variant's metrics."""
    claim = db.get(Claim, claim_id)
    if not claim:
        raise NotFound("Claim not found")
    evaluation.relabel(db, claim, body.label, body.reason)
    return envelope({"id": claim_id, "label": body.label, "label_source": "human"})
