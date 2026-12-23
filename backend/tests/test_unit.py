import json

import numpy as np
import pytest

from app.agents.critic_agent import CriticAgent
from app.agents.evaluator_agent import EvaluatorAgent, rule_judge
from app.agents.repair_agent import RepairAgent, broken_fields
from app.agents.retriever_agent import cosine_similarity
from app.core.logging import redact
from app.schemas.release_note import ReleaseNote
from app.services.chunking import chunk_text
from app.services.citation_service import validate_citations
from app.services.claims import extract_claims, hallucination_metrics
from app.services.schema_validator import validate_schema

from .conftest import CHUNKS, GOOD, ScriptedProvider


def test_valid_note_passes():
    assert validate_schema(json.dumps(GOOD)).ok


@pytest.mark.parametrize(("patch", "field"), [
    ({"title": "x" * 81}, "title"), ({"audience": "manager"}, "audience"), ({"summary": "short"}, "summary"),
    ({"changes": ["only one"]}, "changes"), ({"changes": ["a"] * 9}, "changes"),
    ({"breaking": "yes"}, "breaking"), ({"citations": "limits#0"}, "citations")])
def test_constraint_violations_are_reported_by_field(patch, field):
    result = validate_schema(json.dumps(GOOD | patch))
    assert not result.ok and field in {e["field"] for e in result.errors}


def test_missing_field_and_bad_json():
    assert validate_schema(json.dumps({k: v for k, v in GOOD.items() if k != "breaking"})).errors[0]["field"] == "breaking"
    assert validate_schema("not json").errors[0]["type"] == "json_invalid"


def test_invented_citation_is_rejected():
    note = ReleaseNote(**GOOD | {"citations": ["limits#0", "fake#3"],
                                 "changes": [GOOD["changes"][0], "Invented. [fake#3]"]})
    result = validate_citations(note, CHUNKS)
    assert not result.ok and {e["type"] for e in result.errors} == {"unknown_citation"}


def test_change_without_citation_is_rejected():
    note = ReleaseNote(**GOOD | {"changes": [GOOD["changes"][0], "No source given."]})
    assert validate_citations(note, CHUNKS).errors[0]["type"] == "missing_citation"


def test_chunking_ids_and_lossless():
    pieces = chunk_text("doc", "a" * 1300, 600)
    assert [p[0] for p in pieces] == ["doc#0", "doc#1", "doc#2"]
    assert "".join(p[1] for p in pieces) == "a" * 1300


def test_cosine_similarity_ranks_and_handles_zero():
    scores = cosine_similarity(np.array([[1.0, 0], [0, 1.0], [0, 0]]), np.array([1.0, 0]))
    assert scores.tolist() == [1.0, 0.0, 0.0]


def test_repair_keeps_valid_fields():
    errors = [{"field": "title", "message": "too long"}]
    merged = json.loads(RepairAgent().merge(GOOD, json.dumps(GOOD | {"title": "New", "breaking": True}), errors))
    assert merged["title"] == "New" and merged["breaking"] is False


def test_repair_instruction_contains_error_text_verbatim():
    text = RepairAgent().instruction([{"field": "title", "message": "String should have at most 80 characters"}])
    assert "title: String should have at most 80 characters" in text
    assert broken_fields([{"field": "$", "message": ""}]) >= {"title", "changes"}


def test_metric_formulas():
    metrics = hallucination_metrics(["SUPPORTED"] * 7 + ["UNSUPPORTED"] * 2 + ["CONTRADICTED"])
    assert metrics["hallucination_rate"] == 30.0 and metrics["severity_score"] == 0.4
    assert hallucination_metrics([])["hallucination_rate"] == 0.0


@pytest.mark.parametrize(("claim", "label"), [
    ("Each token may send 600 requests per minute.", "SUPPORTED"),
    ("Each token may send 900 requests per minute.", "CONTRADICTED"),
    ("Customers report faster onboarding.", "UNSUPPORTED")])
def test_rule_judge(claim, label):
    assert rule_judge(claim, CHUNKS["limits#0"])[0] == label


def test_llm_judge_unreadable_verdict_counts_as_unsupported():
    provider = ScriptedProvider("nonsense")
    provider.name = "openai"
    assert EvaluatorAgent(provider).judge("claim", "evidence")[0] == "UNSUPPORTED"


def test_claims_cover_summary_and_changes():
    assert [c["field"] for c in extract_claims(ReleaseNote(**GOOD))] == ["summary", "changes.0", "changes.1"]


def test_critic_pass_and_fail():
    critic = CriticAgent(ScriptedProvider("{}"))
    request = {"audience": "developer"}
    assert critic.review(ReleaseNote(**GOOD), request, CHUNKS).passed
    duplicate = ReleaseNote(**GOOD | {"changes": [GOOD["changes"][0]] * 2})
    assert critic.review(duplicate, request, CHUNKS).failed_checks == ["output_quality"]


def test_secrets_are_redacted():
    assert "sk-abcdefgh12345" not in str(redact({"k": "key sk-abcdefgh12345 here"}))
    assert "hunter2" not in redact("postgresql://user:hunter2@db/x")
