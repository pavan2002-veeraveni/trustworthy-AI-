"""Critic agent: deterministic checklist always, plus a model review with a real provider."""
import json
from dataclasses import asdict, dataclass, field

from app.schemas.release_note import ReleaseNote
from app.services import prompts
from app.services.citation_service import strip_markers, validate_citations
from app.services.llm import LLMProvider
from app.services.text import tokens

MAX_CRITIQUES = 3


@dataclass
class Critique:
    verdict: str = "PASS"
    reasons: list[str] = field(default_factory=list)
    failed_checks: list[str] = field(default_factory=list)
    suggested_corrections: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"

    def fail(self, check: str, reason: str, correction: str) -> None:
        self.verdict = "FAIL"
        self.failed_checks.append(check)
        self.reasons.append(reason)
        self.suggested_corrections.append(correction)

    def as_dict(self) -> dict:
        return asdict(self)


class CriticAgent:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    def review(self, note: ReleaseNote, request: dict, chunks: dict[str, str],
               grounding: list[dict] | None = None) -> Critique:
        result = Critique()
        if not validate_citations(note, chunks).ok:
            result.fail("citation_correctness", "invalid citation ids", "cite only retrieved ids")
        if any(g["label"] != "SUPPORTED" for g in grounding or []):
            result.fail("evidence_support", "unsupported or contradicted claim", "remove or correct it")
        bodies = [" ".join(tokens(strip_markers(c))) for c in note.changes]
        if len(set(bodies)) != len(bodies):
            result.fail("output_quality", "two changes say the same thing", "replace the duplicate change")
        if note.audience != request["audience"]:
            result.fail("completeness", "audience differs from the request",
                        f"set audience to {request['audience']}")
        if result.passed and self.provider.name != "mock":
            self._model_review(note, request, chunks, result)
        return result

    def _model_review(self, note: ReleaseNote, request: dict, chunks: dict[str, str], result: Critique) -> None:
        payload = json.dumps({"request": request, "note": note.model_dump(), "evidence": chunks})
        raw = self.provider.complete(
            [{"role": "system", "content": prompts.CRITIC}, {"role": "user", "content": payload}], 0.0)
        try:
            data = json.loads(raw)
            if str(data["verdict"]).upper() == "PASS":
                return
            result.verdict = "FAIL"
            for key in ("reasons", "failed_checks", "suggested_corrections"):
                getattr(result, key).extend(str(x) for x in data.get(key, []))
        except (json.JSONDecodeError, KeyError, TypeError):
            result.fail("critic_response", "critic returned an unreadable verdict", "review the note again")
