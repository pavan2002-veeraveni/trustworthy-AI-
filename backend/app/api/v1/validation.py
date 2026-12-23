from fastapi import APIRouter, Depends

from app.agents.evaluator_agent import EvaluatorAgent
from app.api.deps import Db, Limited, Llm, require_roles
from app.core.errors import NotFound
from app.database.models import ValidationResult
from app.repositories import documents as documents_repo
from app.repositories.generation import row
from app.schemas.api import ValidateRequest, envelope
from app.services.citation_service import validate_citations
from app.services.claims import extract_claims
from app.services.schema_validator import validate_schema

router = APIRouter(prefix="/validation", tags=["validation"])
StaffOnly = Depends(require_roles("admin", "developer"))


@router.post("/validate", status_code=201, dependencies=[Limited, StaffOnly])
def validate(body: ValidateRequest, db: Db, provider: Llm):
    """Check pasted model output against the schema, the indexed corpus and the grounding judge."""
    schema = validate_schema(body.raw_output)
    record = ValidationResult(raw_output=body.raw_output, parsed=schema.parsed, schema_ok=schema.ok,
                              errors=schema.errors)
    if schema.ok:
        chunks = {c.chunk_key: c.text for c in documents_repo.chunks_for_model(db, provider.embedding_model)}
        citations = validate_citations(schema.note, chunks)
        record.citation_ok, record.errors = citations.ok, citations.errors
        if citations.ok:
            results = EvaluatorAgent(provider).evaluate(extract_claims(schema.note), chunks)
            record.grounding = [{k: r[k] for k in ("field", "text", "cited_ids", "label", "reason")}
                                for r in results]
            record.grounding_ok = all(r["label"] == "SUPPORTED" for r in results)
    record.accepted = bool(record.schema_ok and record.citation_ok and record.grounding_ok)
    db.add(record)
    db.commit()
    return envelope(row(record))


@router.get("/{validation_id}", dependencies=[StaffOnly])
def get_validation(validation_id: str, db: Db):
    record = db.get(ValidationResult, validation_id)
    if not record:
        raise NotFound("Validation result not found")
    return envelope(row(record))
