"""Held-out before/after experiment: baseline prompt vs strict prompt, same cases, same temperature.

The grounding gate and critic are switched off here so the generator itself is measured.
"""
import json
import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.evaluator_agent import EvaluatorAgent
from app.agents.orchestrator import Options, Orchestrator
from app.core.config import BACKEND_DIR, Settings
from app.database.models import Claim, ClaimLabel, EvaluationMetric, EvaluationRun
from app.schemas.api import GenerateRequest
from app.schemas.release_note import ReleaseNote
from app.services.claims import extract_claims, hallucination_metrics
from app.services.llm import LLMProvider

log = logging.getLogger("app.evaluation")
VARIANTS = {"baseline": "baseline", "mitigated": "strict"}
MITIGATION = "Stricter generation prompt (temperature unchanged)"


def load_cases(name: str = "eval_requests.json") -> list[dict]:
    return json.loads(Path(BACKEND_DIR / "data" / name).read_text())


def create_run(db: Session, provider: LLMProvider, name: str, sample_size: int) -> EvaluationRun:
    run = EvaluationRun(name=name, provider=provider.name, model=provider.model, mitigation=MITIGATION,
                        judge=EvaluatorAgent(provider).source, sample_size=sample_size)
    db.add(run)
    db.commit()
    return run


def execute(db: Session, provider: LLMProvider, settings: Settings, evaluation_id: str) -> None:
    run = db.get(EvaluationRun, evaluation_id)
    evaluator = EvaluatorAgent(provider)
    try:
        for variant, prompt_variant in VARIANTS.items():
            options = Options(purpose="evaluation", prompt_variant=prompt_variant,
                              temperature=settings.temperature, grounding_gate=False, critic=False)
            for case in load_cases()[: run.sample_size]:
                request = GenerateRequest(**{k: case[k] for k in ("title", "audience", "prompt")})
                generation = Orchestrator(db, provider, settings, options).generate(request)
                _label(db, evaluator, run.id, variant, case["id"], generation)
            refresh_metrics(db, run.id, variant)
        run.status = "completed"
    except Exception as exc:
        db.rollback()
        log.exception("evaluation failed")
        run.status, run.error = "failed", type(exc).__name__
    db.commit()


def _label(db, evaluator, evaluation_id, variant, case_id, generation) -> None:
    from app.repositories.generation import note_for

    note = note_for(db, generation.id)
    if note is None:  # rejected output has no accepted claims to measure
        return
    model = ReleaseNote.model_validate(note, from_attributes=True)
    chunks = {c["id"]: c["text"] for c in generation.retrieved}
    for item in evaluator.evaluate(extract_claims(model), chunks):
        db.add(Claim(evaluation_id=evaluation_id, run_id=generation.id, variant=variant, case_id=case_id,
                     text=item["text"], cited_ids=item["cited_ids"], evidence=item["evidence"],
                     labels=[ClaimLabel(source=evaluator.source, label=item["label"], reason=item["reason"])]))
    db.commit()


def claims_for(db: Session, evaluation_id: str, variant: str = "") -> list[Claim]:
    query = select(Claim).where(Claim.evaluation_id == evaluation_id)
    if variant:
        query = query.where(Claim.variant == variant)
    return list(db.scalars(query.order_by(Claim.variant, Claim.case_id, Claim.created_at, Claim.id)))


def refresh_metrics(db: Session, evaluation_id: str, variant: str) -> EvaluationMetric:
    """Recompute from the effective labels (a human label overrides the judge)."""
    db.expire_all()
    claims = claims_for(db, evaluation_id, variant)
    values = hallucination_metrics(c.effective_label.label for c in claims if c.effective_label)
    metric = db.scalar(select(EvaluationMetric).where(
        EvaluationMetric.evaluation_id == evaluation_id, EvaluationMetric.variant == variant))
    if metric is None:
        metric = EvaluationMetric(evaluation_id=evaluation_id, variant=variant)
        db.add(metric)
    metric.notes = len({c.run_id for c in claims})
    for key, value in values.items():
        setattr(metric, key, value)
    db.commit()
    return metric


def relabel(db: Session, claim: Claim, label: str, reason: str) -> None:
    human = next((x for x in claim.labels if x.source == "human"), None)
    if human:
        human.label, human.reason = label, reason
    else:
        claim.labels.append(ClaimLabel(source="human", label=label, reason=reason))
    db.commit()
    refresh_metrics(db, claim.evaluation_id, claim.variant)
