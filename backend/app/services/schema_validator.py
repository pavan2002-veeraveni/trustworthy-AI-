"""Validator agent: parse raw model text into ReleaseNote or explain exactly why not."""
import json
from dataclasses import dataclass, field

from pydantic import ValidationError

from app.schemas.release_note import ReleaseNote


@dataclass
class SchemaResult:
    note: ReleaseNote | None
    parsed: dict | None
    errors: list[dict] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.note is not None


def validate_schema(raw: str) -> SchemaResult:
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as exc:
        return SchemaResult(None, None, [{"field": "$", "type": "json_invalid", "message": str(exc)}])
    try:
        note = ReleaseNote.model_validate_json(raw)
    except ValidationError as err:
        errors = [{"field": ".".join(map(str, e["loc"])) or "$", "type": e["type"], "message": e["msg"]}
                  for e in err.errors()]
        return SchemaResult(None, parsed if isinstance(parsed, dict) else None, errors)
    return SchemaResult(note, note.model_dump(), [])
