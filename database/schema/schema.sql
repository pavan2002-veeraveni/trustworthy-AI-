
CREATE TABLE public.agent_traces (
    run_id character varying(36) NOT NULL,
    step integer NOT NULL,
    agent character varying(40) NOT NULL,
    status character varying(10) NOT NULL,
    input json NOT NULL,
    output json NOT NULL,
    error text,
    duration_ms double precision NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.alembic_version (
    version_num character varying(32) NOT NULL
);

CREATE TABLE public.claim_labels (
    claim_id character varying(36) NOT NULL,
    source character varying(20) NOT NULL,
    label character varying(12) NOT NULL,
    reason text NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.claims (
    evaluation_id character varying(36) NOT NULL,
    run_id character varying(36) NOT NULL,
    variant character varying(10) NOT NULL,
    case_id character varying(40) NOT NULL,
    text text NOT NULL,
    cited_ids json NOT NULL,
    evidence text NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.document_chunks (
    document_id character varying(36) NOT NULL,
    chunk_key character varying(120) NOT NULL,
    "position" integer NOT NULL,
    text text NOT NULL,
    embedding json NOT NULL,
    embedding_model character varying(80) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.documents (
    slug character varying(100) NOT NULL,
    filename character varying(120) NOT NULL,
    content text NOT NULL,
    status character varying(20) NOT NULL,
    error text,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.evaluation_metrics (
    evaluation_id character varying(36) NOT NULL,
    variant character varying(10) NOT NULL,
    notes integer NOT NULL,
    total_claims integer NOT NULL,
    supported integer NOT NULL,
    unsupported integer NOT NULL,
    contradicted integer NOT NULL,
    hallucination_rate double precision NOT NULL,
    severity_score double precision NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.evaluation_runs (
    name character varying(120) NOT NULL,
    status character varying(12) NOT NULL,
    provider character varying(20) NOT NULL,
    model character varying(80) NOT NULL,
    judge character varying(20) NOT NULL,
    mitigation character varying(200) NOT NULL,
    sample_size integer NOT NULL,
    error text,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.generated_notes (
    run_id character varying(36) NOT NULL,
    title character varying(80) NOT NULL,
    audience character varying(20) NOT NULL,
    summary character varying(400) NOT NULL,
    changes json NOT NULL,
    breaking boolean NOT NULL,
    citations json NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.generation_runs (
    user_id character varying(36) NOT NULL,
    request_id character varying(36) NOT NULL,
    purpose character varying(20) NOT NULL,
    mode character varying(10) NOT NULL,
    title character varying(200) NOT NULL,
    audience character varying(20) NOT NULL,
    prompt text NOT NULL,
    context text NOT NULL,
    provider character varying(20) NOT NULL,
    model character varying(80) NOT NULL,
    temperature double precision NOT NULL,
    prompt_variant character varying(10) NOT NULL,
    status character varying(20) NOT NULL,
    state character varying(20) NOT NULL,
    attempts integer NOT NULL,
    critiques integer NOT NULL,
    improved_by_critic boolean NOT NULL,
    failure_reason text,
    retrieved json NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.repair_attempts (
    run_id character varying(36) NOT NULL,
    attempt integer NOT NULL,
    trigger character varying(12) NOT NULL,
    validation_error text NOT NULL,
    instruction text,
    regenerated_output text,
    result character varying(20) NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.users (
    username character varying(64) NOT NULL,
    email character varying(120),
    full_name character varying(120) DEFAULT ''::character varying NOT NULL,
    role character varying(20) DEFAULT 'end-user'::character varying NOT NULL,
    password_hash character varying(255),
    is_active boolean DEFAULT true NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

CREATE TABLE public.validation_results (
    run_id character varying(36),
    attempt integer NOT NULL,
    raw_output text NOT NULL,
    parsed json,
    schema_ok boolean NOT NULL,
    citation_ok boolean,
    grounding_ok boolean,
    accepted boolean NOT NULL,
    errors json NOT NULL,
    grounding json NOT NULL,
    id character varying(36) NOT NULL,
    created_at timestamp with time zone NOT NULL,
    updated_at timestamp with time zone NOT NULL
);

ALTER TABLE ONLY public.alembic_version
    ADD CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num);

ALTER TABLE ONLY public.agent_traces
    ADD CONSTRAINT pk_agent_traces PRIMARY KEY (id);

ALTER TABLE ONLY public.claim_labels
    ADD CONSTRAINT pk_claim_labels PRIMARY KEY (id);

ALTER TABLE ONLY public.claims
    ADD CONSTRAINT pk_claims PRIMARY KEY (id);

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT pk_document_chunks PRIMARY KEY (id);

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT pk_documents PRIMARY KEY (id);

ALTER TABLE ONLY public.evaluation_metrics
    ADD CONSTRAINT pk_evaluation_metrics PRIMARY KEY (id);

ALTER TABLE ONLY public.evaluation_runs
    ADD CONSTRAINT pk_evaluation_runs PRIMARY KEY (id);

ALTER TABLE ONLY public.generated_notes
    ADD CONSTRAINT pk_generated_notes PRIMARY KEY (id);

ALTER TABLE ONLY public.generation_runs
    ADD CONSTRAINT pk_generation_runs PRIMARY KEY (id);

ALTER TABLE ONLY public.repair_attempts
    ADD CONSTRAINT pk_repair_attempts PRIMARY KEY (id);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT pk_users PRIMARY KEY (id);

ALTER TABLE ONLY public.validation_results
    ADD CONSTRAINT pk_validation_results PRIMARY KEY (id);

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT uq_chunk_position UNIQUE (document_id, "position");

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT uq_document_chunks_chunk_key UNIQUE (chunk_key);

ALTER TABLE ONLY public.documents
    ADD CONSTRAINT uq_documents_slug UNIQUE (slug);

ALTER TABLE ONLY public.generated_notes
    ADD CONSTRAINT uq_generated_notes_run_id UNIQUE (run_id);

ALTER TABLE ONLY public.claim_labels
    ADD CONSTRAINT uq_label_source UNIQUE (claim_id, source);

ALTER TABLE ONLY public.evaluation_metrics
    ADD CONSTRAINT uq_metric_variant UNIQUE (evaluation_id, variant);

ALTER TABLE ONLY public.repair_attempts
    ADD CONSTRAINT uq_repair_attempt UNIQUE (run_id, attempt);

ALTER TABLE ONLY public.agent_traces
    ADD CONSTRAINT uq_trace_step UNIQUE (run_id, step);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_username UNIQUE (username);

ALTER TABLE ONLY public.users
    ADD CONSTRAINT uq_users_email UNIQUE (email);

CREATE INDEX ix_agent_traces_agent ON public.agent_traces USING btree (agent);

CREATE INDEX ix_agent_traces_created_at ON public.agent_traces USING btree (created_at);

CREATE INDEX ix_agent_traces_run_id ON public.agent_traces USING btree (run_id);

CREATE INDEX ix_claim_labels_claim_id ON public.claim_labels USING btree (claim_id);

CREATE INDEX ix_claim_labels_created_at ON public.claim_labels USING btree (created_at);

CREATE INDEX ix_claims_created_at ON public.claims USING btree (created_at);

CREATE INDEX ix_claims_evaluation_id ON public.claims USING btree (evaluation_id);

CREATE INDEX ix_claims_run_id ON public.claims USING btree (run_id);

CREATE INDEX ix_claims_variant ON public.claims USING btree (variant);

CREATE INDEX ix_document_chunks_created_at ON public.document_chunks USING btree (created_at);

CREATE INDEX ix_document_chunks_document_id ON public.document_chunks USING btree (document_id);

CREATE INDEX ix_documents_created_at ON public.documents USING btree (created_at);

CREATE INDEX ix_evaluation_metrics_created_at ON public.evaluation_metrics USING btree (created_at);

CREATE INDEX ix_evaluation_metrics_evaluation_id ON public.evaluation_metrics USING btree (evaluation_id);

CREATE INDEX ix_evaluation_runs_created_at ON public.evaluation_runs USING btree (created_at);

CREATE INDEX ix_evaluation_runs_status ON public.evaluation_runs USING btree (status);

CREATE INDEX ix_generated_notes_created_at ON public.generated_notes USING btree (created_at);

CREATE INDEX ix_generation_runs_created_at ON public.generation_runs USING btree (created_at);

CREATE INDEX ix_generation_runs_purpose ON public.generation_runs USING btree (purpose);

CREATE INDEX ix_generation_runs_request_id ON public.generation_runs USING btree (request_id);

CREATE INDEX ix_generation_runs_status ON public.generation_runs USING btree (status);

CREATE INDEX ix_generation_runs_user_id ON public.generation_runs USING btree (user_id);

CREATE INDEX ix_repair_attempts_created_at ON public.repair_attempts USING btree (created_at);

CREATE INDEX ix_repair_attempts_run_id ON public.repair_attempts USING btree (run_id);

CREATE INDEX ix_users_created_at ON public.users USING btree (created_at);

CREATE INDEX ix_users_role ON public.users USING btree (role);

CREATE INDEX ix_validation_results_created_at ON public.validation_results USING btree (created_at);

CREATE INDEX ix_validation_results_run_id ON public.validation_results USING btree (run_id);

ALTER TABLE ONLY public.agent_traces
    ADD CONSTRAINT fk_agent_traces_run_id_generation_runs FOREIGN KEY (run_id) REFERENCES public.generation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.claim_labels
    ADD CONSTRAINT fk_claim_labels_claim_id_claims FOREIGN KEY (claim_id) REFERENCES public.claims(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.claims
    ADD CONSTRAINT fk_claims_evaluation_id_evaluation_runs FOREIGN KEY (evaluation_id) REFERENCES public.evaluation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.claims
    ADD CONSTRAINT fk_claims_run_id_generation_runs FOREIGN KEY (run_id) REFERENCES public.generation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.document_chunks
    ADD CONSTRAINT fk_document_chunks_document_id_documents FOREIGN KEY (document_id) REFERENCES public.documents(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.evaluation_metrics
    ADD CONSTRAINT fk_evaluation_metrics_evaluation_id_evaluation_runs FOREIGN KEY (evaluation_id) REFERENCES public.evaluation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.generated_notes
    ADD CONSTRAINT fk_generated_notes_run_id_generation_runs FOREIGN KEY (run_id) REFERENCES public.generation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.generation_runs
    ADD CONSTRAINT fk_generation_runs_user_id_users FOREIGN KEY (user_id) REFERENCES public.users(id) ON DELETE RESTRICT;

ALTER TABLE ONLY public.repair_attempts
    ADD CONSTRAINT fk_repair_attempts_run_id_generation_runs FOREIGN KEY (run_id) REFERENCES public.generation_runs(id) ON DELETE CASCADE;

ALTER TABLE ONLY public.validation_results
    ADD CONSTRAINT fk_validation_results_run_id_generation_runs FOREIGN KEY (run_id) REFERENCES public.generation_runs(id) ON DELETE CASCADE;

