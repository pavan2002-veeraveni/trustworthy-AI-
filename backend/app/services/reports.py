"""CSV export of the labelled claim dataset."""
import csv
import io

from sqlalchemy.orm import Session

from app.database.models import EvaluationRun
from app.services.claims import SEVERITY
from app.services.evaluation import claims_for


def _safe(value: str) -> str:
    """Neutralise spreadsheet formula injection."""
    return f"'{value}" if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def claims_csv(db: Session, evaluation: EvaluationRun | None) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["evaluation_id", "provider", "simulated", "variant", "case_id", "generation_id",
                     "claim", "cited_ids", "evidence", "label", "label_source", "reason", "severity"])
    if evaluation:
        for claim in claims_for(db, evaluation.id):
            label = claim.effective_label
            writer.writerow([evaluation.id, evaluation.provider, evaluation.provider == "mock",
                             claim.variant, claim.case_id, claim.run_id, _safe(claim.text),
                             " ".join(claim.cited_ids), _safe(claim.evidence), label.label, label.source,
                             _safe(label.reason), SEVERITY[label.label]])
    return buffer.getvalue()
