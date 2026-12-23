"""Produces the evidence for every assessment task into reports/<provider>/.

Usage: python scripts/assessment.py [all|task1|task2|task3|task4|task5|critic]
Needs a migrated database. With OPENAI_API_KEY set it measures a real model; without it the
output comes from the mock simulator and every file is marked accordingly.
"""
import csv
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from app.agents.orchestrator import Options, Orchestrator  # noqa: E402
from app.agents.retriever_agent import RetrieverAgent  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.database.session import get_sessionmaker  # noqa: E402
from app.repositories import generation as repo  # noqa: E402
from app.schemas.api import GenerateRequest  # noqa: E402
from app.schemas.release_note import ReleaseNote  # noqa: E402
from app.services import evaluation, reports  # noqa: E402
from app.services.citation_service import validate_citations  # noqa: E402
from app.services.documents import seed_corpus  # noqa: E402
from app.services.llm import get_provider  # noqa: E402

settings = get_settings()


class Context:
    def __init__(self, db):
        self.db, self.provider = db, get_provider()
        self.out = ROOT / "reports" / self.provider.name
        self.out.mkdir(parents=True, exist_ok=True)
        self.label = {"provider": self.provider.name, "model": self.provider.model,
                      "simulated": self.provider.name == "mock"}
        seed_corpus(db, self.provider, settings)

    def save(self, name: str, data: object) -> None:
        (self.out / name).write_text(json.dumps({**self.label, "data": data}, indent=2, default=str) + "\n")
        print(f"  wrote reports/{self.provider.name}/{name}")

    def generate(self, case: dict, *, critic=False, grounding=False, stream_log: list | None = None):
        options = Options(purpose="experiment", temperature=settings.temperature,
                          grounding_gate=grounding, critic=critic)
        orchestrator = Orchestrator(self.db, self.provider, settings, options)
        request = GenerateRequest(**{k: case[k] for k in ("title", "audience", "prompt")})
        for event in orchestrator.events(request, stream=stream_log is not None):
            if stream_log is not None:
                stream_log.append({"event": event[0], "data": event[1]})
        return orchestrator.run

    def notes(self, runs) -> list[dict]:
        return [{"generation_id": r.id, "attempts": r.attempts,
                 "note": ReleaseNote.model_validate(n, from_attributes=True).model_dump()}
                for r in runs if (n := repo.note_for(self.db, r.id))]


def task1(ctx: Context) -> None:
    """20 schema-valid notes plus the rejected raw outputs seen on the way."""
    runs = [ctx.generate(c) for c in evaluation.load_cases()[:20]]
    notes = ctx.notes(runs)
    ctx.save("task1_notes.json", {"requested": 20, "schema_valid": len(notes), "notes": notes})
    rejected = [{"generation_id": r.id, "attempt": v.attempt, "raw_output": v.raw_output, "errors": v.errors}
                for r in runs for v in repo.validations(ctx.db, r.id) if not v.accepted]
    ctx.save("task1_rejected_outputs.json", rejected)


def task2(ctx: Context) -> None:
    """Attempt distribution over 30 generations and the error text fed back."""
    runs = [ctx.generate(c) for c in evaluation.load_cases()]
    keys = ["1", "2", "3", "failed"]
    counts = {k: sum((str(r.attempts) if r.status == "accepted" else "failed") == k for r in runs)
              for k in keys}
    ctx.save("task2_attempt_distribution.json", {"generations": len(runs), "distribution": counts})
    ctx.save("task2_feedback_evidence.json", [
        {"generation_id": r.id, **repo.row(a, "run_id")} for r in runs for a in repo.repairs(ctx.db, r.id)])
    figure, axis = plt.subplots(figsize=(6, 3.6))
    bars = axis.bar(keys, [counts[k] for k in keys], color=["#2a7ab9"] * 3 + ["#c0504d"])
    axis.bar_label(bars)
    suffix = " (SIMULATED)" if ctx.label["simulated"] else ""
    axis.set(title=f"Attempts needed, {len(runs)} generations{suffix}", xlabel="attempts", ylabel="runs")
    figure.tight_layout()
    figure.savefig(ctx.out / "task2_histogram.png", dpi=150)
    plt.close(figure)


def task3(ctx: Context) -> None:
    """Retrieval for five queries, grounded notes, and an invented citation being rejected."""
    retriever = RetrieverAgent(ctx.db, ctx.provider, settings.chunk_size)
    cases = evaluation.load_cases("dev_requests.json")[:5]
    ctx.save("task3_retrieval.json",
             [{"query": c["prompt"], "results": retriever.retrieve(c["prompt"], settings.top_k)} for c in cases])
    runs = [ctx.generate(c, grounding=True) for c in cases]
    ctx.save("task3_grounded_notes.json", ctx.notes(runs))
    allowed = [c["id"] for c in runs[0].retrieved]
    bad = ReleaseNote(title="Invented citation example", audience="developer", breaking=False,
                      summary="This note deliberately cites a chunk that does not exist anywhere.",
                      changes=[f"A real change. [{allowed[0]}]", "A fabricated change. [made-up-doc#7]"],
                      citations=[allowed[0], "made-up-doc#7"])
    result = validate_citations(bad, allowed)
    ctx.save("task3_invented_citation_rejected.json",
             {"input": bad.model_dump(), "allowed_ids": allowed, "accepted": result.ok, "errors": result.errors})


def task4(ctx: Context) -> None:
    """Before/after hallucination rates on the 30 held-out requests."""
    record = evaluation.create_run(ctx.db, ctx.provider, "Held-out: baseline vs strict prompt", 30)
    evaluation.execute(ctx.db, ctx.provider, settings, record.id)
    ctx.db.refresh(record)
    if record.status != "completed":
        raise RuntimeError(f"evaluation failed: {record.error}")
    content = reports.claims_csv(ctx.db, record)
    (ctx.out / "task4_claims.csv").write_text(content)
    metrics = [repo.row(evaluation.refresh_metrics(ctx.db, record.id, v)) for v in evaluation.VARIANTS]
    ctx.save("task4_metrics.json", {"mitigation": record.mitigation, "judge": record.judge,
                                    "labelled_claims": sum(1 for _ in csv.reader(content.splitlines())) - 1,
                                    "variants": metrics})


def task5(ctx: Context) -> None:
    """Three streamed generations, validated after the stream completes."""
    samples = []
    for case in evaluation.load_cases("dev_requests.json")[:3]:
        events: list = []
        run = ctx.generate(case, critic=True, grounding=True, stream_log=events)
        streamed_by_attempt: list[dict] = []
        current: dict | None = None
        token_count = 0
        for e in events:
            if e["event"] == "attempt":
                current = {"attempt": e["data"]["attempt"], "text": ""}
                streamed_by_attempt.append(current)
            elif e["event"] == "token":
                token_count += 1
                if current is not None:
                    current["text"] += e["data"]["text"]
        samples.append({"request": case["prompt"], "token_events": token_count,
                        "event_order": [e["event"] for e in events if e["event"] != "token"],
                        "streamed_by_attempt": streamed_by_attempt,
                        "final": events[-1]["data"], "status": run.status})
    ctx.save("task5_stream_samples.json", samples)


def critic(ctx: Context) -> None:
    """Stretch: how many notes the critic loop improved."""
    runs = [ctx.generate(c, critic=True, grounding=True) for c in evaluation.load_cases()]
    ctx.save("stretch_critic.json", {
        "generations": len(runs), "accepted": sum(r.status == "accepted" for r in runs),
        "failed_first_critique": sum(r.critiques > 1 or (r.critiques == 1 and r.status == "failed") for r in runs),
        "improved_notes": sum(r.improved_by_critic for r in runs),
        "max_critiques_used": max(r.critiques for r in runs)})


TASKS = {"task1": task1, "task2": task2, "task3": task3, "task4": task4, "task5": task5, "critic": critic}


def main(selected: str = "all") -> None:
    with get_sessionmaker()() as db:
        ctx = Context(db)
        if ctx.label["simulated"]:
            print("MOCK PROVIDER: results are simulated and are not measurements of any real model.")
        for name, task in TASKS.items():
            if selected in ("all", name):
                print(name)
                task(ctx)
        examples = ROOT / "traces" / "examples"
        examples.mkdir(parents=True, exist_ok=True)
        if selected == "all":
            chosen = {}
            for path in sorted(settings.traces_dir.glob("*.json")):
                data = json.loads(path.read_text())
                kind = ("failed" if data["final_status"] == "failed"
                        else "repaired" if data["repair_history"] else "first_try")
                chosen.setdefault(kind, path)
            for path in list(settings.traces_dir.glob("*.json")):
                if len(chosen) >= 3:
                    break
                if path not in chosen.values():
                    chosen[f"extra_{len(chosen)}"] = path
            for kind, path in chosen.items():
                shutil.copy(path, examples / f"{kind}.json")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
