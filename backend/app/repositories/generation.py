from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (AgentTrace, GeneratedNote, GenerationRun, RepairAttempt, User,
                                 ValidationResult)


def row(obj, *omit: str) -> dict:
    return {c.key: getattr(obj, c.key) for c in obj.__table__.columns if c.key not in omit}


def default_user(db: Session) -> User:
    """Fallback system owner for background evaluations and CLI scripts."""
    user = db.scalar(select(User).where(User.username == "local"))
    if user is None:
        try:
            user = User(username="local", full_name="System Worker", role="admin", is_active=False)
            db.add(user)
            db.commit()
        except IntegrityError:  # created concurrently
            db.rollback()
            user = db.scalar(select(User).where(User.username == "local"))
    return user


def note_for(db: Session, run_id: str) -> GeneratedNote | None:
    return db.scalar(select(GeneratedNote).where(GeneratedNote.run_id == run_id))


def validations(db: Session, run_id: str) -> list[ValidationResult]:
    return list(db.scalars(select(ValidationResult).where(ValidationResult.run_id == run_id)
                           .order_by(ValidationResult.attempt)))


def repairs(db: Session, run_id: str) -> list[RepairAttempt]:
    return list(db.scalars(select(RepairAttempt).where(RepairAttempt.run_id == run_id)
                           .order_by(RepairAttempt.attempt)))


def traces(db: Session, run_id: str) -> list[AgentTrace]:
    return list(db.scalars(select(AgentTrace).where(AgentTrace.run_id == run_id).order_by(AgentTrace.step)))


def list_runs(db: Session, q: str, status: str, offset: int, limit: int,
              viewer_user_id: str | None = None, end_user_only: bool = False) -> tuple[list[GenerationRun], int]:
    query = select(GenerationRun)
    if q:
        query = query.where(or_(GenerationRun.title.icontains(q, autoescape=True),
                                GenerationRun.id.startswith(q, autoescape=True)))
    if status:
        query = query.where(GenerationRun.status == status)
    if end_user_only:
        if viewer_user_id:
            query = query.where(or_(
                GenerationRun.user_id == viewer_user_id,
                (GenerationRun.audience == "end-user") & (GenerationRun.status == "accepted"),
            ))
        else:
            query = query.where((GenerationRun.audience == "end-user") & (GenerationRun.status == "accepted"))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(GenerationRun.created_at.desc()).offset(offset).limit(limit))
    return list(rows), total or 0


def list_traces(db: Session, q: str, offset: int, limit: int) -> tuple[list[AgentTrace], int]:
    query = select(AgentTrace)
    if q:
        query = query.where(or_(AgentTrace.agent.icontains(q, autoescape=True),
                                AgentTrace.run_id.startswith(q, autoescape=True)))
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = db.scalars(query.order_by(AgentTrace.created_at.desc(), AgentTrace.step.desc())
                      .offset(offset).limit(limit))
    return list(rows), total or 0


def run_detail(db: Session, run: GenerationRun) -> dict:
    note = note_for(db, run.id)
    return {**row(run), "note": row(note, "id", "run_id", "created_at", "updated_at") if note else None,
            "validations": [row(v) for v in validations(db, run.id)],
            "repairs": [row(r) for r in repairs(db, run.id)]}


def trace_document(db: Session, run: GenerationRun) -> dict:
    """The structured JSON trace required by the assessment."""
    checks = validations(db, run.id)
    steps = traces(db, run.id)
    return {
        "generation_id": run.id,
        "request_id": run.request_id,
        "timestamp": run.created_at.isoformat(),
        "provider": run.provider,
        "simulated": run.provider == "mock",
        "model_name": run.model,
        "retrieved_chunk_ids": [c["id"] for c in run.retrieved],
        "generation_attempts": run.attempts,
        "validation_results": [row(v, "raw_output", "parsed", "run_id") for v in checks],
        "repair_history": [row(r, "run_id") for r in repairs(db, run.id)],
        "citation_verification": [{"attempt": v.attempt, "ok": v.citation_ok} for v in checks],
        "critic_decisions": [t.output for t in steps if t.agent == "critic"],
        "final_status": run.status,
        "failure_reason": run.failure_reason,
        "steps": [row(t, "run_id") for t in steps],
    }
