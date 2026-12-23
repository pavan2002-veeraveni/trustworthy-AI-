"""Central controller. The pipeline is one generator of events, shared by sync and streaming.

RECEIVED -> RETRIEVING -> GENERATING -> VALIDATING -> CITATION_CHECK -> GROUNDING -> CRITIQUING
         -> ACCEPTED, with REPAIRING looping back to GENERATING, or FAILED.

Bounds: at most 3 drafts may fail validation, and at most 3 critiques are run.
"""
import logging
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import AppError
from app.database.models import GeneratedNote, GenerationRun, RepairAttempt, ValidationResult
from app.repositories import generation as repo
from app.schemas.api import GenerateRequest
from app.schemas.release_note import ReleaseNote
from app.services import prompts
from app.services.citation_service import validate_citations
from app.services.claims import extract_claims
from app.services.llm import LLMProvider
from app.services.schema_validator import validate_schema
from app.services.tracing import Tracer

from .critic_agent import MAX_CRITIQUES, CriticAgent
from .evaluator_agent import EvaluatorAgent
from .generator_agent import GeneratorAgent
from .repair_agent import MAX_ATTEMPTS, RepairAgent, format_errors
from .retriever_agent import RetrieverAgent

log = logging.getLogger("app.orchestrator")
Event = tuple[str, dict]


@dataclass(frozen=True)
class Options:
    purpose: str = "interactive"
    prompt_variant: str = "strict"
    temperature: float = 0.3
    grounding_gate: bool = True
    critic: bool = True
    user_id: str | None = None


@dataclass
class Draft:
    """Mutable loop state for one request."""
    messages: list[dict]
    chunks: dict[str, str]
    attempt: int = 0
    failures: int = 0
    previous: dict | None = None
    errors: list[dict] = field(default_factory=list)
    pending: RepairAttempt | None = None


class Orchestrator:
    def __init__(self, db: Session, provider: LLMProvider, settings: Settings, options: Options):
        self.db, self.settings, self.options = db, settings, options
        self.retriever = RetrieverAgent(db, provider, settings.chunk_size)
        self.generator = GeneratorAgent(provider, options.temperature)
        self.repairer = RepairAgent()
        self.evaluator = EvaluatorAgent(provider)
        self.critic = CriticAgent(provider)

    # ---- public API -------------------------------------------------------
    def generate(self, request: GenerateRequest) -> GenerationRun:
        for _ in self.events(request, stream=False):
            pass
        return self.run

    def events(self, request: GenerateRequest, stream: bool) -> Iterator[Event]:
        self.request = request
        self._start(request, stream)
        yield "status", {"generation_id": self.run.id, "state": self.run.state,
                         **self.generator.metadata}
        try:
            yield from self._pipeline(stream)
        except GeneratorExit:
            self._finish_failed("client disconnected before completion")
            raise
        except AppError as exc:
            self.db.rollback()
            self.tracer.record("orchestrator", "error", {}, {}, exc.message)
            self._finish_failed(exc.message)
        except Exception:
            self.db.rollback()
            log.exception("pipeline crashed")
            self._finish_failed("internal pipeline error")
        yield "final", {"generation_id": self.run.id, "status": self.run.status,
                        "attempts": self.run.attempts, "critiques": self.run.critiques,
                        "failure_reason": self.run.failure_reason, "note": self.note}

    # ---- stages -----------------------------------------------------------
    def _start(self, request: GenerateRequest, stream: bool) -> None:
        self.note: dict | None = None
        self.run = GenerationRun(
            user_id=self.options.user_id or repo.default_user(self.db).id, request_id=str(uuid.uuid4()),
            purpose=self.options.purpose, mode="stream" if stream else "sync", title=request.title,
            audience=request.audience, prompt=request.prompt, context=request.context,
            prompt_variant=self.options.prompt_variant, **self.generator.metadata)
        self.db.add(self.run)
        self.db.commit()
        self.tracer = Tracer(self.db, self.run, self.settings.traces_dir)

    def _state(self, state: str) -> Event:
        self.run.state = state
        self.db.commit()
        return "status", {"generation_id": self.run.id, "state": state}

    def _pipeline(self, stream: bool) -> Iterator[Event]:
        yield self._state("RETRIEVING")
        retrieved = self._retrieve()
        yield "retrieval", {"chunks": retrieved}
        if not retrieved:
            self._finish_failed("no indexed documents are available for the current embedding model")
            return
        r = self.request
        base = prompts.generation_messages(self.options.prompt_variant, r.title, r.audience, r.prompt,
                                           r.context, retrieved)
        draft = Draft(messages=base, chunks={c["id"]: c["text"] for c in retrieved})
        while True:
            draft.attempt += 1
            raw = yield from self._generate(draft, stream)
            yield self._state("VALIDATING")
            record, note = self._validate(draft, raw)
            yield "validation", {"attempt": draft.attempt, "schema_ok": record.schema_ok,
                                 "citation_ok": record.citation_ok, "grounding_ok": record.grounding_ok,
                                 "errors": record.errors}
            self._close_repair(draft, raw, record.accepted)
            if not record.accepted:
                draft.failures += 1
                if draft.failures >= MAX_ATTEMPTS:
                    self._open_repair(draft, raw, "validation", record.errors, exhausted=True)
                    self._finish_failed(f"no valid output after {MAX_ATTEMPTS} attempts: "
                                        f"{format_errors(record.errors)}")
                    return
                yield self._repair(draft, raw, "validation", record.errors)
                continue
            if self.options.critic:
                yield self._state("CRITIQUING")
                critique = self._critique(note, draft, record)
                yield "critique", critique.as_dict()
                if not critique.passed:
                    record.accepted = False
                    errors = self._critic_errors(critique)
                    if self.run.critiques >= MAX_CRITIQUES:
                        self._open_repair(draft, raw, "critic", errors, exhausted=True)
                        self._finish_failed(f"critic still failing after {MAX_CRITIQUES} critiques")
                        return
                    yield self._repair(draft, raw, "critic", errors)
                    continue
                self.run.improved_by_critic = self.run.critiques > 1
            self._accept(note)
            yield self._state("ACCEPTED")
            return

    def _retrieve(self) -> list[dict]:
        query = f"{self.request.title}. {self.request.prompt}"
        k = self.request.top_k or self.settings.top_k
        chunks = self.retriever.retrieve(query, k)
        self.run.retrieved = chunks
        self.tracer.record("retriever", "ok" if chunks else "fail", {"query": query, "top_k": k},
                           {"chunk_ids": [c["id"] for c in chunks],
                            "scores": [c["score"] for c in chunks]})
        return chunks

    def _generate(self, draft: Draft, stream: bool) -> Iterator[Event]:
        yield self._state("GENERATING")
        self.run.attempts = draft.attempt
        if stream:
            yield "attempt", {"attempt": draft.attempt}
            parts = []
            for token in self.generator.stream(draft.messages):
                parts.append(token)
                yield "token", {"text": token}
            raw = "".join(parts)
        else:
            raw = self.generator.generate(draft.messages)
        self.tracer.record("generator", "ok", {"attempt": draft.attempt, "messages": draft.messages[1:]},
                           {"raw_output": raw, **self.generator.metadata})
        if draft.previous is not None:
            raw = self.repairer.merge(draft.previous, raw, draft.errors)
        return raw

    def _validate(self, draft: Draft, raw: str) -> tuple[ValidationResult, ReleaseNote | None]:
        schema = validate_schema(raw)
        record = ValidationResult(run_id=self.run.id, attempt=draft.attempt, raw_output=raw,
                                  parsed=schema.parsed, schema_ok=schema.ok, errors=schema.errors)
        self.tracer.record("schema_validator", "ok" if schema.ok else "fail",
                           {"attempt": draft.attempt}, {"errors": schema.errors})
        if schema.ok:
            self.run.state = "CITATION_CHECK"
            citations = validate_citations(schema.note, draft.chunks)
            record.citation_ok, record.errors = citations.ok, citations.errors
            self.tracer.record("citation_validator", "ok" if citations.ok else "fail",
                               {"allowed_ids": list(draft.chunks)},
                               {"errors": citations.errors, "evidence_map": citations.evidence_map})
            if citations.ok and self.options.grounding_gate:
                self._ground(schema.note, draft, record)
        record.accepted = bool(record.schema_ok and record.citation_ok and record.grounding_ok is not False)
        self.db.add(record)
        self.db.commit()
        return record, schema.note

    def _ground(self, note: ReleaseNote, draft: Draft, record: ValidationResult) -> None:
        self.run.state = "GROUNDING"
        results = self.evaluator.evaluate(extract_claims(note), draft.chunks)
        record.grounding = [{k: r[k] for k in ("field", "text", "cited_ids", "label", "reason")}
                            for r in results]
        record.errors = [{"field": r["field"], "type": r["label"].lower(),
                          "message": f"claim '{r['text']}' is {r['label']} by the cited evidence"}
                         for r in results if r["label"] != "SUPPORTED"]
        record.grounding_ok = not record.errors
        self.tracer.record("grounding_verifier", "ok" if record.grounding_ok else "fail",
                           {"claims": len(results), "judge": self.evaluator.source},
                           {"results": record.grounding})

    def _critique(self, note: ReleaseNote, draft: Draft, record: ValidationResult):
        self.run.critiques += 1
        r = self.request
        critique = self.critic.review(note, {"title": r.title, "audience": r.audience, "request": r.prompt},
                                      draft.chunks, record.grounding)
        self.tracer.record("critic", "ok" if critique.passed else "fail",
                           {"critique": self.run.critiques}, critique.as_dict())
        return critique

    @staticmethod
    def _critic_errors(critique) -> list[dict]:
        fields = {"completeness": "$", "output_quality": "changes", "citation_correctness": "citations"}
        return [{"field": fields.get(check, "$"), "type": check, "message": f"{reason} ({fix})"}
                for check, reason, fix in zip(critique.failed_checks or ["$"],
                                              critique.reasons or ["critic rejected the note"],
                                              critique.suggested_corrections or ["revise"])]

    def _open_repair(self, draft: Draft, raw: str, trigger: str, errors: list[dict],
                     exhausted: bool = False) -> RepairAttempt:
        instruction = None if exhausted else self.repairer.instruction(
            errors, "Validation" if trigger == "validation" else "Critic review")
        row = RepairAttempt(run_id=self.run.id, attempt=draft.attempt, trigger=trigger,
                            validation_error=format_errors(errors), instruction=instruction,
                            result="exhausted" if exhausted else "pending")
        self.db.add(row)
        self.db.commit()
        return row

    def _repair(self, draft: Draft, raw: str, trigger: str, errors: list[dict]) -> Event:
        self.run.state = "REPAIRING"
        draft.pending = self._open_repair(draft, raw, trigger, errors)
        parsed = validate_schema(raw).parsed
        draft.previous, draft.errors = parsed, errors
        draft.messages = self.repairer.messages(draft.messages, raw, draft.pending.instruction)
        self.tracer.record("repair_agent", "ok", {"errors": errors},
                           {"instruction": draft.pending.instruction})
        return "repair", {"attempt": draft.attempt, "instruction": draft.pending.instruction}

    def _close_repair(self, draft: Draft, raw: str, accepted: bool) -> None:
        if draft.pending:
            draft.pending.regenerated_output = raw
            draft.pending.result = "repaired" if accepted else "still_invalid"
            draft.pending = None
            self.db.commit()

    def _accept(self, note: ReleaseNote) -> None:
        self.db.add(GeneratedNote(run_id=self.run.id, **note.model_dump()))
        self.run.status, self.run.state = "accepted", "ACCEPTED"
        self.db.commit()
        self.note = note.model_dump()
        self.tracer.record("orchestrator", "ok", {}, {"final_status": "accepted"})
        self.tracer.export()

    def _finish_failed(self, reason: str) -> None:
        self.run.status, self.run.state, self.run.failure_reason = "failed", "FAILED", reason
        self.db.commit()
        self.tracer.record("orchestrator", "fail", {}, {"final_status": "failed"}, reason)
        self.tracer.export()
