"""Every dashboard number is computed from database rows."""
from collections import Counter, defaultdict

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database.models import (Document, EvaluationMetric, EvaluationRun, GenerationRun,
                                 ValidationResult)
from app.repositories.generation import row


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole * 100, 1) if whole else None


def latest_metrics(db: Session) -> dict:
    run = db.scalar(select(EvaluationRun).where(EvaluationRun.status == "completed")
                    .order_by(EvaluationRun.created_at.desc()).limit(1))
    if not run:
        return {"evaluation": None, "variants": []}
    metrics = db.scalars(select(EvaluationMetric).where(EvaluationMetric.evaluation_id == run.id)
                         .order_by(EvaluationMetric.variant))
    return {"evaluation": row(run), "variants": [row(m) for m in metrics]}


def attempt_histogram(db: Session, purpose: str = "") -> list[dict]:
    """Attempts needed by runs that ended accepted, plus those that exhausted the budget."""
    query = select(GenerationRun.attempts, GenerationRun.status).where(GenerationRun.status != "running")
    if purpose:
        query = query.where(GenerationRun.purpose == purpose)
    counts = Counter(("failed" if status == "failed" else str(attempts))
                     for attempts, status in db.execute(query))
    keys = sorted({"1", "2", "3"} | set(counts) - {"failed"}, key=int) + ["failed"]
    return [{"attempts": k, "runs": counts[k]} for k in keys]


def dashboard(db: Session) -> dict:
    runs = db.execute(select(GenerationRun.created_at, GenerationRun.status, GenerationRun.attempts,
                             GenerationRun.provider)).all()
    status = Counter(r.status for r in runs)
    finished = [r for r in runs if r.status != "running"]
    checks = db.execute(select(ValidationResult.schema_ok, ValidationResult.citation_ok,
                               ValidationResult.grounding_ok)).all()
    cited = [c for c in checks if c.citation_ok is not None]
    activity: dict[str, Counter] = defaultdict(Counter)
    for r in runs:
        activity[r.created_at.date().isoformat()][r.status] += 1
    hallucination = latest_metrics(db)
    by_variant = {m["variant"]: m for m in hallucination["variants"]}
    return {
        "totals": {
            "requests": len(runs), "successful": status["accepted"], "failed": status["failed"],
            "schema_success_rate": _rate(sum(c.schema_ok for c in checks), len(checks)),
            "citation_success_rate": _rate(sum(c.citation_ok for c in cited), len(cited)),
            "avg_repair_attempts": round(sum(max(r.attempts - 1, 0) for r in finished) / len(finished), 2)
            if finished else None,
            "hallucination_rate": by_variant.get("mitigated", {}).get("hallucination_rate"),
            "documents_indexed": db.scalar(select(func.count()).select_from(Document)
                                           .where(Document.status == "indexed")),
        },
        "simulated": any(r.provider == "mock" for r in runs),
        "activity": [{"date": d, "accepted": c["accepted"], "failed": c["failed"]}
                     for d, c in sorted(activity.items())][-30:],
        "validation": [
            {"check": name, "passed": sum(bool(v) for v in values), "failed": sum(not v for v in values)}
            for name, values in (("Schema", [c.schema_ok for c in checks]),
                                 ("Citations", [c.citation_ok for c in cited]),
                                 ("Grounding", [c.grounding_ok for c in checks if c.grounding_ok is not None]))
        ],
        "attempts": attempt_histogram(db),
        "hallucination": hallucination["variants"],
    }
