"""SQLAlchemy 2.x models: the 12 tables required by the assessment."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, MetaData, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention={
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    })


class Entity:
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, onupdate=now)


def fk(target: str, *, nullable: bool = False, ondelete: str = "CASCADE") -> Mapped[str]:
    return mapped_column(ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True)


class User(Entity, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(64), unique=True)
    email: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    role: Mapped[str] = mapped_column(String(20), default="end-user", index=True)  # admin|developer|end-user
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Document(Entity, Base):
    __tablename__ = "documents"
    slug: Mapped[str] = mapped_column(String(100), unique=True)
    filename: Mapped[str] = mapped_column(String(120))
    content: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")  # pending|indexed|failed
    error: Mapped[str | None] = mapped_column(Text)
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="document", cascade="all, delete-orphan", order_by="DocumentChunk.position")


class DocumentChunk(Entity, Base):
    __tablename__ = "document_chunks"
    __table_args__ = (UniqueConstraint("document_id", "position", name="uq_chunk_position"),)
    document_id: Mapped[str] = fk("documents.id")
    chunk_key: Mapped[str] = mapped_column(String(120), unique=True)  # "<slug>#<n>"
    position: Mapped[int] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list[float]] = mapped_column(JSON)
    embedding_model: Mapped[str] = mapped_column(String(80))
    document: Mapped[Document] = relationship(back_populates="chunks")


class GenerationRun(Entity, Base):
    __tablename__ = "generation_runs"
    user_id: Mapped[str] = fk("users.id", ondelete="RESTRICT")
    request_id: Mapped[str] = mapped_column(String(36), index=True)
    purpose: Mapped[str] = mapped_column(String(20), default="interactive", index=True)
    mode: Mapped[str] = mapped_column(String(10), default="sync")  # sync|stream
    title: Mapped[str] = mapped_column(String(200))
    audience: Mapped[str] = mapped_column(String(20))
    prompt: Mapped[str] = mapped_column(Text)
    context: Mapped[str] = mapped_column(Text, default="")
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    temperature: Mapped[float] = mapped_column(Float)
    prompt_variant: Mapped[str] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), default="running", index=True)  # running|accepted|failed
    state: Mapped[str] = mapped_column(String(20), default="RECEIVED")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    critiques: Mapped[int] = mapped_column(Integer, default=0)
    improved_by_critic: Mapped[bool] = mapped_column(Boolean, default=False)
    failure_reason: Mapped[str | None] = mapped_column(Text)
    retrieved: Mapped[list[dict]] = mapped_column(JSON, default=list)


class GeneratedNote(Entity, Base):
    __tablename__ = "generated_notes"
    run_id: Mapped[str] = mapped_column(ForeignKey("generation_runs.id", ondelete="CASCADE"), unique=True)
    title: Mapped[str] = mapped_column(String(80))
    audience: Mapped[str] = mapped_column(String(20))
    summary: Mapped[str] = mapped_column(String(400))
    changes: Mapped[list[str]] = mapped_column(JSON)
    breaking: Mapped[bool] = mapped_column(Boolean)
    citations: Mapped[list[str]] = mapped_column(JSON)


class ValidationResult(Entity, Base):
    __tablename__ = "validation_results"
    run_id: Mapped[str | None] = fk("generation_runs.id", nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=1)
    raw_output: Mapped[str] = mapped_column(Text)
    parsed: Mapped[dict | None] = mapped_column(JSON)
    schema_ok: Mapped[bool] = mapped_column(Boolean)
    citation_ok: Mapped[bool | None] = mapped_column(Boolean)
    grounding_ok: Mapped[bool | None] = mapped_column(Boolean)
    accepted: Mapped[bool] = mapped_column(Boolean, default=False)
    errors: Mapped[list[dict]] = mapped_column(JSON, default=list)
    grounding: Mapped[list[dict]] = mapped_column(JSON, default=list)


class RepairAttempt(Entity, Base):
    __tablename__ = "repair_attempts"
    __table_args__ = (UniqueConstraint("run_id", "attempt", name="uq_repair_attempt"),)
    run_id: Mapped[str] = fk("generation_runs.id")
    attempt: Mapped[int] = mapped_column(Integer)  # the attempt that failed
    trigger: Mapped[str] = mapped_column(String(12))  # validation|critic
    validation_error: Mapped[str] = mapped_column(Text)
    instruction: Mapped[str | None] = mapped_column(Text)
    regenerated_output: Mapped[str | None] = mapped_column(Text)
    result: Mapped[str] = mapped_column(String(20), default="pending")  # repaired|still_invalid|exhausted


class AgentTrace(Entity, Base):
    __tablename__ = "agent_traces"
    __table_args__ = (UniqueConstraint("run_id", "step", name="uq_trace_step"),)
    run_id: Mapped[str] = fk("generation_runs.id")
    step: Mapped[int] = mapped_column(Integer)
    agent: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(10))  # ok|fail|error
    input: Mapped[dict] = mapped_column(JSON)
    output: Mapped[dict] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[float] = mapped_column(Float)


class EvaluationRun(Entity, Base):
    __tablename__ = "evaluation_runs"
    name: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(12), default="running", index=True)
    provider: Mapped[str] = mapped_column(String(20))
    model: Mapped[str] = mapped_column(String(80))
    judge: Mapped[str] = mapped_column(String(20))
    mitigation: Mapped[str] = mapped_column(String(200))
    sample_size: Mapped[int] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(Text)


class Claim(Entity, Base):
    __tablename__ = "claims"
    evaluation_id: Mapped[str] = fk("evaluation_runs.id")
    run_id: Mapped[str] = fk("generation_runs.id")
    variant: Mapped[str] = mapped_column(String(10), index=True)  # baseline|mitigated
    case_id: Mapped[str] = mapped_column(String(40))
    text: Mapped[str] = mapped_column(Text)
    cited_ids: Mapped[list[str]] = mapped_column(JSON)
    evidence: Mapped[str] = mapped_column(Text)
    labels: Mapped[list["ClaimLabel"]] = relationship(
        cascade="all, delete-orphan", order_by="ClaimLabel.created_at", lazy="selectin")

    @property
    def effective_label(self) -> "ClaimLabel | None":
        human = [x for x in self.labels if x.source == "human"]
        return human[-1] if human else (self.labels[-1] if self.labels else None)


class ClaimLabel(Entity, Base):
    __tablename__ = "claim_labels"
    __table_args__ = (UniqueConstraint("claim_id", "source", name="uq_label_source"),)
    claim_id: Mapped[str] = fk("claims.id")
    source: Mapped[str] = mapped_column(String(20))  # llm_judge|rule_judge|human
    label: Mapped[str] = mapped_column(String(12))
    reason: Mapped[str] = mapped_column(Text, default="")


class EvaluationMetric(Entity, Base):
    __tablename__ = "evaluation_metrics"
    __table_args__ = (UniqueConstraint("evaluation_id", "variant", name="uq_metric_variant"),)
    evaluation_id: Mapped[str] = fk("evaluation_runs.id")
    variant: Mapped[str] = mapped_column(String(10))
    notes: Mapped[int] = mapped_column(Integer)
    total_claims: Mapped[int] = mapped_column(Integer)
    supported: Mapped[int] = mapped_column(Integer)
    unsupported: Mapped[int] = mapped_column(Integer)
    contradicted: Mapped[int] = mapped_column(Integer)
    hallucination_rate: Mapped[float] = mapped_column(Float)
    severity_score: Mapped[float] = mapped_column(Float)
