export type Role = "admin" | "developer" | "end-user";
export interface AuthUser {
  id: string; username: string; email: string | null; full_name: string;
  role: Role; is_active: boolean; created_at: string; updated_at: string;
  permissions?: string[];
}
export interface AuthSession {
  access_token: string; token_type: string; expires_in: number; user: AuthUser;
}
export interface Note {
  title: string; audience: string; summary: string; changes: string[]; breaking: boolean; citations: string[];
}
export interface FieldError { field: string; type: string; message: string }
export interface Grounding { field: string; text: string; cited_ids: string[]; label: string; reason: string }
export interface Validation {
  id: string; attempt: number; raw_output: string; parsed: unknown; schema_ok: boolean;
  citation_ok: boolean | null; grounding_ok: boolean | null; accepted: boolean;
  errors: FieldError[]; grounding: Grounding[];
}
export interface Repair {
  id: string; run_id: string; attempt: number; trigger: string; validation_error: string;
  instruction: string | null; regenerated_output: string | null; result: string;
}
export interface Chunk { id: string; text: string; score: number; document: string }
export interface Run {
  id: string; title: string; audience: string; status: string; mode: string; attempts: number;
  critiques: number; purpose: string; failure_reason: string | null; provider: string; model: string; created_at: string;
}
export interface RunDetail extends Run {
  note: Note | null; validations: Validation[]; repairs: Repair[]; retrieved: Chunk[];
}
export interface Doc {
  id: string; filename: string; status: string; chunk_count: number; size: number;
  embedding_model: string | null; error: string | null;
}
export interface Metric {
  variant: string; notes: number; total_claims: number; supported: number; unsupported: number;
  contradicted: number; hallucination_rate: number; severity_score: number;
}
export interface Evaluation {
  id: string; name: string; status: string; provider: string; judge: string; mitigation: string;
  created_at: string; error: string | null;
}
export interface Claim {
  id: string; variant: string; case_id: string; text: string; evidence: string; cited_ids: string[];
  label: string; label_source: string; reason: string;
}
export interface Trace {
  id: string; run_id: string; step: number; agent: string; status: string; input: unknown;
  output: unknown; error: string | null; duration_ms: number; created_at: string;
}
export interface Dashboard {
  totals: {
    requests: number; successful: number; failed: number; schema_success_rate: number | null;
    citation_success_rate: number | null; avg_repair_attempts: number | null;
    hallucination_rate: number | null; documents_indexed: number;
  };
  simulated: boolean;
  activity: { date: string; accepted: number; failed: number }[];
  validation: { check: string; passed: number; failed: number }[];
  attempts: { attempts: string; runs: number }[];
  hallucination: Metric[];
}
export interface Meta { page: number; page_size: number; total: number }
