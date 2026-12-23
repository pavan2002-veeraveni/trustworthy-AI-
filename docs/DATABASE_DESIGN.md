# Database design

```mermaid
erDiagram
  users ||--o{ generation_runs : requests
  documents ||--o{ document_chunks : has
  generation_runs ||--o| generated_notes : accepts
  generation_runs ||--o{ validation_results : checked_by
  generation_runs ||--o{ repair_attempts : repaired_by
  generation_runs ||--o{ agent_traces : traced_by
  evaluation_runs ||--o{ claims : contains
  generation_runs ||--o{ claims : produced
  claims ||--o{ claim_labels : labelled
  evaluation_runs ||--o{ evaluation_metrics : summarised
```

- Every table: UUID primary key, `created_at` (indexed), `updated_at`.
- Foreign keys are indexed and cascade on delete, except `users` (restrict).
- Unique: user name, document slug, chunk key, chunk position, one note per run, repair attempt per
  run, trace step per run, one label per claim and source, one metric per evaluation and variant.
- `validation_results.run_id` is nullable for pasted-output checks.
- Run retrieval results are snapshotted in JSON, so history survives document deletion.
- Embeddings are JSON arrays tagged with their model; switching provider re-indexes the corpus.
- The pipeline commits after each step so a failed run keeps its history. Pool: 10 + 10 overflow.
- API keys are never stored; trace payloads are redacted before insert.

Migration: `database/migrations`. Plain SQL reference: `database/schema/schema.sql`.
