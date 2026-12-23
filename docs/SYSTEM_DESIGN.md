# System design

```mermaid
flowchart LR
  U[User] --> F[React app] -->|REST / SSE| A[FastAPI /api/v1] --> O[Orchestrator]
  O --> R[Retriever] & G[Generator] & V[Schema validator] & C[Citation validator]
  O --> E[Evaluator / grounding] & K[Critic] & P[Repair]
  R & G & E & K --> L[LLM provider: OpenAI or mock]
  A & O --> D[(PostgreSQL)]
```

## Pipeline

```mermaid
stateDiagram-v2
  [*] --> RETRIEVING
  RETRIEVING --> FAILED: no indexed chunks
  RETRIEVING --> GENERATING
  GENERATING --> VALIDATING
  VALIDATING --> REPAIRING: schema, citation or grounding failure
  VALIDATING --> CRITIQUING: all checks pass
  CRITIQUING --> REPAIRING: FAIL
  CRITIQUING --> ACCEPTED: PASS
  REPAIRING --> GENERATING
  VALIDATING --> FAILED: third failed draft
  CRITIQUING --> FAILED: third failed critique
```

## Decisions
- **One pipeline for sync and streaming.** The orchestrator yields events; `/generate` drains them,
  `/stream` forwards them as SSE, so both get identical checks.
- **Citations stay inside the assessment schema.** `ReleaseNote` has a flat `citations` list, so each
  change ends with `[chunk-id]` markers. Every change needs a marker, every id must be among the
  chunks retrieved for *this* request, and markers must be listed in `citations`.
- **Summary claims** are checked against all of the note's cited chunks.
- **Bounds.** Three failed drafts end the run; three critiques end the run. Counted separately, so the
  worst case is five model generations.
- **Targeted repair is enforced in code.** Only the broken fields are taken from the regenerated
  output; valid fields are copied from the previous draft. Changes and citations move together.
- **Grounding gate** rejects UNSUPPORTED and CONTRADICTED claims (`GROUNDING_GATE`).
- **Evaluation** switches the gate and critic off so the generator itself is measured. The mitigation
  is a stricter prompt; temperature, cases and retrieval are unchanged.
- **Held-out data.** `data/dev_requests.json` is for prompt tuning; `data/eval_requests.json` is only
  for measurement. Do not tune on the latter.
- **Judge.** With OpenAI, an LLM judge at temperature 0 (unreadable verdicts count as UNSUPPORTED).
  Offline, a lexical rule judge. A human label always overrides either.
- **Mock provider** copies evidence sentences and injects faults and hallucinations at fixed rates.
  It demonstrates the machinery; it measures nothing.

## Differences from the supplied diagrams
The evaluator also serves as the grounding check inside the pipeline. The repair agent builds the
instruction and merges fields; the orchestrator, not the repair agent, calls the generator.

## Sandbox and security note (Task 5, streaming mode)
Streaming was chosen, so **no model output is ever executed** and no code sandbox is needed. Output is
only parsed as JSON and validated, and React renders it as text, never as HTML. Until the `final`
event, the interface labels it unvalidated; a dropped or aborted stream is recorded as failed.
This prevents code execution and script injection from model output. It does not prevent a model
from stating something false, which is what grounding and evaluation are for.
