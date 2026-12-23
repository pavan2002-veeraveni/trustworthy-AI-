import json

from app.agents.orchestrator import Options, Orchestrator
from app.database.models import GeneratedNote
from app.repositories import generation as repo
from app.schemas.api import GenerateRequest
from app.services.documents import seed_corpus
from app.services.llm import MockProvider

from .conftest import GOOD, ScriptedProvider

REQUEST = {"title": "Rate limits", "audience": "developer", "prompt": "What are the request limits?"}


def run_pipeline(db, settings, provider, **options):
    return Orchestrator(db, provider, settings, Options(**options)).generate(GenerateRequest(**REQUEST))


def test_first_try_acceptance_is_persisted_with_trace(db, settings, indexed):
    run = run_pipeline(db, settings, ScriptedProvider(GOOD))
    assert (run.status, run.attempts, run.critiques) == ("accepted", 1, 1)
    assert repo.note_for(db, run.id).title == "Rate limits"
    trace = json.loads((settings.traces_dir / f"{run.id}.json").read_text())
    assert trace["retrieved_chunk_ids"] == ["limits#0"] and trace["final_status"] == "accepted"


def test_repair_feeds_exact_error_back_and_stops_on_success(db, settings, indexed):
    provider = ScriptedProvider(GOOD | {"title": "x" * 90}, GOOD)
    run = run_pipeline(db, settings, provider)
    assert (run.status, run.attempts, len(provider.calls)) == ("accepted", 2, 2)
    repair = repo.repairs(db, run.id)[0]
    feedback = provider.calls[1][-1]["content"]
    assert repair.validation_error in feedback and repair.result == "repaired"


def test_third_attempt_sees_the_whole_repair_history(db, settings, indexed):
    provider = ScriptedProvider(GOOD | {"title": "x" * 90}, GOOD | {"title": "y" * 90}, GOOD)
    run = run_pipeline(db, settings, provider)
    assert (run.status, run.attempts) == ("accepted", 3)
    assert [m["role"] for m in provider.calls[2]] == ["system", "user", "assistant", "user", "assistant", "user"]


def test_three_failures_then_structured_failure(db, settings, indexed):
    provider = ScriptedProvider("not json")
    run = run_pipeline(db, settings, provider)
    assert (run.status, run.attempts, len(provider.calls)) == ("failed", 3, 3)
    assert "after 3 attempts" in run.failure_reason
    assert db.query(GeneratedNote).count() == 0
    assert [r.result for r in repo.repairs(db, run.id)] == ["still_invalid", "still_invalid", "exhausted"]


def test_fabricated_citation_is_never_accepted(db, settings, indexed):
    bad = GOOD | {"citations": ["fake#1"], "changes": ["A. [fake#1]", "B. [fake#1]"]}
    run = run_pipeline(db, settings, ScriptedProvider(bad))
    assert run.status == "failed" and repo.note_for(db, run.id) is None


def test_grounding_gate_blocks_contradiction(db, settings, indexed):
    wrong = GOOD | {"changes": ["Each token may send 900 requests per minute. [limits#0]", GOOD["changes"][1]]}
    run = run_pipeline(db, settings, ScriptedProvider(wrong))
    assert run.status == "failed"
    assert repo.validations(db, run.id)[0].grounding_ok is False


def test_critic_loop_is_bounded(db, settings, indexed):
    duplicate = GOOD | {"changes": [GOOD["changes"][0]] * 2}
    provider = ScriptedProvider(duplicate)
    run = run_pipeline(db, settings, provider)
    assert (run.status, run.critiques, len(provider.calls)) == ("failed", 3, 3)


def test_critic_improvement_is_counted(db, settings, indexed):
    duplicate = GOOD | {"changes": [GOOD["changes"][0]] * 2}
    run = run_pipeline(db, settings, ScriptedProvider(duplicate, GOOD))
    assert run.status == "accepted" and run.improved_by_critic


def test_no_corpus_fails_cleanly(db, settings):
    run = run_pipeline(db, settings, ScriptedProvider(GOOD))
    assert run.status == "failed" and run.attempts == 0


def test_twenty_plus_documents_and_retrieval(db, settings):
    from app.agents.retriever_agent import RetrieverAgent

    provider = MockProvider()
    assert seed_corpus(db, provider, settings) >= 20
    assert seed_corpus(db, provider, settings) == 0
    top = RetrieverAgent(db, provider).retrieve("webhook signature retries", 4)
    assert top[0]["id"] == "webhooks#0" and len(top) == 4


def test_api_generation_history_and_analytics(client, indexed):
    response = client.post("/api/v1/generation/generate", json=REQUEST)
    assert response.status_code == 201
    data = response.json()["data"]
    assert data["status"] == "accepted" and data["validations"]
    assert set(data["note"]) == {"title", "audience", "summary", "changes", "breaking", "citations"}
    assert client.get(f"/api/v1/generation/{data['id']}").status_code == 200
    assert client.get("/api/v1/generation?page_size=1").json()["meta"]["total"] == 1
    assert client.get(f"/api/v1/repair/history/{data['id']}").status_code == 200
    assert client.get(f"/api/v1/traces/{data['id']}").json()["data"]["steps"]
    totals = client.get("/api/v1/analytics/dashboard").json()["data"]["totals"]
    assert totals["requests"] == 1 and totals["schema_success_rate"] == 100.0
    assert client.get("/health").json()["simulated"] is True


def test_streaming_emits_tokens_and_validates_before_success(client, indexed):
    body = client.post("/api/v1/generation/stream", json=REQUEST).text
    names = [line.split(": ")[1] for line in body.splitlines() if line.startswith("event:")]
    assert names.count("token") > 3 and names[-1] == "final"
    last_token = len(names) - 1 - names[::-1].index("token")
    assert names.index("validation") > last_token
    final = json.loads(body.strip().splitlines()[-1].removeprefix("data: "))
    assert final["status"] == "accepted" and final["note"]["citations"]


def test_streaming_provider_error_is_sanitised(client, indexed, monkeypatch):
    from app.core.errors import ProviderError

    def boom(self, messages, temperature):
        raise ProviderError("Model provider request failed (Timeout)")
        yield

    monkeypatch.setattr(MockProvider, "stream", boom)
    body = client.post("/api/v1/generation/stream", json=REQUEST).text
    assert '"status": "failed"' in body and "Timeout" in body


def test_document_api_restrictions(client):
    upload = lambda name, data: client.post("/api/v1/documents/upload", files={"file": (name, data)})  # noqa: E731
    created = upload("../../Notes.txt", b"Exports run nightly.")
    assert created.status_code == 201 and created.json()["data"]["slug"] == "notes"
    assert upload("notes.txt", b"again").status_code == 409
    assert upload("evil.py", b"x").status_code == 400
    assert upload("big.txt", b"a" * 200_001).status_code == 413
    assert upload("binary.txt", b"\xff\xfe\x00").status_code == 400
    doc_id = created.json()["data"]["id"]
    assert client.get(f"/api/v1/documents/{doc_id}").json()["data"]["chunks"][0]["id"] == "notes#0"
    assert client.delete(f"/api/v1/documents/{doc_id}").status_code == 204
    assert client.get(f"/api/v1/documents/{doc_id}").status_code == 404


def test_validation_api(client, indexed):
    created = client.post("/api/v1/validation/validate", json={"raw_output": json.dumps(GOOD)}).json()["data"]
    assert created["accepted"] is True
    assert client.get(f"/api/v1/validation/{created['id']}").status_code == 200
    bad = client.post("/api/v1/validation/validate", json={"raw_output": "{}"}).json()["data"]
    assert bad["accepted"] is False and bad["errors"]
    assert client.post("/api/v1/validation/validate", json={}).status_code == 422


def test_evaluation_run_labels_and_exports(client, db, settings):
    seed_corpus(db, MockProvider(), settings)
    started = client.post("/api/v1/evaluation/run", json={"sample_size": 3})
    assert started.status_code == 202
    evaluation_id = started.json()["data"]["id"]
    detail = client.get(f"/api/v1/evaluation/{evaluation_id}").json()["data"]
    assert detail["status"] == "completed" and {v["variant"] for v in detail["variants"]} == {"baseline", "mitigated"}
    claim = detail["claims"][0]
    client.post(f"/api/v1/evaluation/claims/{claim['id']}/label", json={"label": "CONTRADICTED"})
    after = client.get(f"/api/v1/evaluation/{evaluation_id}").json()["data"]
    variant = next(v for v in after["variants"] if v["variant"] == claim["variant"])
    assert variant["contradicted"] >= 1
    assert "human" in client.get("/api/v1/reports/claims.csv").text
    assert client.get("/api/v1/evaluation/metrics").json()["data"]["variants"]
    for name in ("metrics", "notes", "traces", "retrieval"):
        assert client.get(f"/api/v1/reports/{name}").status_code == 200
