# API design

Interactive documentation: `http://localhost:8000/docs`.

Success: `{"data": ..., "meta": {"page", "page_size", "total"} | null}`.
Error: `{"error": {"code", "message", "details"}}` with 400, 404, 409, 413, 422, 429, 500 or 502.
Lists take `page`, `page_size` (max 100) and, where useful, `q`.

| Method and path (under /api/v1) | Purpose |
|---|---|
| POST /generation/generate | Run the pipeline (201; `status` is accepted or failed) |
| POST /generation/stream | Same pipeline as SSE |
| GET /generation, /generation/{id} | History and detail |
| POST /validation/validate, GET /validation/{id} | Check pasted output |
| POST /documents/upload, /documents/seed | Upload TXT, index bundled corpus |
| GET /documents, /documents/{id}; DELETE /documents/{id} | Manage corpus |
| POST /retrieval/search | Top-K chunks with scores |
| GET /repair/history/{generation_id} | Repair attempts |
| POST /evaluation/run | Start before/after experiment (202) |
| GET /evaluation, /evaluation/{id}, /evaluation/metrics | Results and claims |
| POST /evaluation/claims/{id}/label | Human label override |
| GET /analytics/dashboard | Dashboard metrics |
| GET /traces, /traces/{generation_id} | Execution traces |
| GET /reports/claims.csv, /reports/metrics, /notes, /retrieval, /traces | Exports |

`GET /health` (outside the prefix) reports database reachability, model and whether results are simulated.

SSE events, in order: `status`, `retrieval`, then per attempt `attempt`, `token`…, `validation`,
optionally `critique` and `repair`, and always `final`. Only `final.status == "accepted"` is success.
