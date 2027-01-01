-- =============================================================================
-- AI-Native Project Intelligence & Orchestration System
-- Production-Ready PostgreSQL + pgvector Schema
-- Based on Section 22 (Database Design) & Section 13 (Functional Requirements)
-- =============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- =============================================================================
-- Utility: Automatic updated_at Trigger
-- =============================================================================
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- =============================================================================
-- 1. COMPANIES (Multi-Tenant Isolation - Section 22.1 & Section 28)
-- =============================================================================
CREATE TABLE companies (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name            VARCHAR(255) NOT NULL,
    slug            VARCHAR(100) NOT NULL UNIQUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TRIGGER trg_companies_updated_at
    BEFORE UPDATE ON companies FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 2. USERS (RBAC & Multilingual Preferences - FR-34, FR-35, FR-37)
-- =============================================================================
CREATE TABLE users (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id          UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    email               VARCHAR(255) NOT NULL UNIQUE,
    password_hash       TEXT NOT NULL,
    full_name           VARCHAR(255) NOT NULL,
    role                VARCHAR(50) NOT NULL CHECK (
                            role IN (
                                'admin', 'pm', 'ba', 'developer', 'tester',
                                'devops', 'designer', 'ai_ml_engineer', 'client', 'stakeholder'
                            )
                        ),
    profile_details     JSONB NOT NULL DEFAULT '{}'::JSONB,
    preferred_language  VARCHAR(10) NOT NULL DEFAULT 'en',
    is_active           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_users_company_id ON users(company_id);
CREATE INDEX idx_users_role ON users(role);

CREATE TRIGGER trg_users_updated_at
    BEFORE UPDATE ON users FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE registration_invites (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id      UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    created_by      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    email           VARCHAR(255),
    role            VARCHAR(30) NOT NULL CHECK (role IN ('developer', 'tester', 'client')),
    token_hash      CHAR(64) NOT NULL UNIQUE,
    expires_at      TIMESTAMPTZ NOT NULL,
    used_at         TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_registration_invites_company_expiry
    ON registration_invites(company_id, expires_at);

-- =============================================================================
-- 3. PROJECTS (FR-01, FR-02, FR-19)
-- =============================================================================
CREATE TABLE projects (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id          UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    created_by          UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    name                VARCHAR(255) NOT NULL,
    raw_description     TEXT NOT NULL, -- Unstructured project idea (FR-02)
    status              VARCHAR(30) NOT NULL DEFAULT 'draft' CHECK (
                            status IN ('draft', 'planning', 'active', 'on_hold', 'completed', 'archived')
                        ),
    health_score        NUMERIC(5, 2) CHECK (health_score >= 0 AND health_score <= 100),
    health_signals      JSONB NOT NULL DEFAULT '{}'::jsonb, -- Evidence breakdown (FR-19)
    target_start_date   DATE,
    target_end_date     DATE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_projects_company_id ON projects(company_id);
CREATE INDEX idx_projects_status ON projects(status);

CREATE TRIGGER trg_projects_updated_at
    BEFORE UPDATE ON projects FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 4. MODULES (FR-07)
-- =============================================================================
CREATE TABLE modules (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            VARCHAR(255) NOT NULL,
    description     TEXT,
    status          VARCHAR(30) NOT NULL DEFAULT 'planned' CHECK (
                        status IN ('planned', 'in_progress', 'completed', 'blocked')
                    ),
    ai_generated    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_modules_project_id ON modules(project_id);

CREATE TRIGGER trg_modules_updated_at
    BEFORE UPDATE ON modules FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 5. MILESTONES (FR-07)
-- =============================================================================
CREATE TABLE milestones (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name            VARCHAR(255) NOT NULL,
    description     TEXT,
    target_date     DATE,
    completed_at    TIMESTAMPTZ,
    status          VARCHAR(30) NOT NULL DEFAULT 'planned' CHECK (
                        status IN ('planned', 'in_progress', 'completed', 'delayed')
                    ),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_milestones_project_id ON milestones(project_id);

CREATE TRIGGER trg_milestones_updated_at
    BEFORE UPDATE ON milestones FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 6. REQUIREMENTS (FR-03, FR-04, FR-05)
-- =============================================================================
CREATE TABLE requirements (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    module_id       UUID REFERENCES modules(id) ON DELETE SET NULL,
    code            VARCHAR(50) NOT NULL, -- e.g., FR-01, NFR-02
    title           VARCHAR(255) NOT NULL,
    description     TEXT NOT NULL,
    category        VARCHAR(30) NOT NULL CHECK (category IN ('functional', 'non_functional')),
    priority        VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (
                        priority IN ('low', 'medium', 'high', 'critical')
                    ),
    status          VARCHAR(30) NOT NULL DEFAULT 'pending_review' CHECK (
                        status IN ('draft', 'pending_review', 'approved', 'rejected', 'deprecated')
                    ),
    version         INTEGER NOT NULL DEFAULT 1,
    ai_generated    BOOLEAN NOT NULL DEFAULT TRUE,
    approved_by     UUID REFERENCES users(id) ON DELETE SET NULL,
    approved_at     TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (project_id, code)
);

CREATE INDEX idx_requirements_project_id ON requirements(project_id);
CREATE INDEX idx_requirements_module_id ON requirements(module_id);
CREATE INDEX idx_requirements_status ON requirements(status);

CREATE TRIGGER trg_requirements_updated_at
    BEFORE UPDATE ON requirements FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 7. TASKS (FR-08, FR-11, FR-16)
-- =============================================================================
CREATE TABLE tasks (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    module_id           UUID NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    milestone_id        UUID REFERENCES milestones(id) ON DELETE SET NULL,
    requirement_id      UUID REFERENCES requirements(id) ON DELETE SET NULL,
    assignee_id         UUID REFERENCES users(id) ON DELETE SET NULL,
    title               VARCHAR(255) NOT NULL,
    description         TEXT,
    status              VARCHAR(30) NOT NULL DEFAULT 'todo' CHECK (
                            status IN ('todo', 'in_progress', 'in_review', 'blocked', 'done')
                        ),
    priority            VARCHAR(20) NOT NULL DEFAULT 'medium' CHECK (
                            priority IN ('low', 'medium', 'high', 'critical')
                        ),
    estimated_hours     NUMERIC(6, 2) CHECK (estimated_hours >= 0),
    due_date            DATE,
    ai_generated        BOOLEAN NOT NULL DEFAULT FALSE,
    overridden_by_human BOOLEAN NOT NULL DEFAULT FALSE, -- FR-11
    completed_at        TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tasks_project_id ON tasks(project_id);
CREATE INDEX idx_tasks_module_id ON tasks(module_id);
CREATE INDEX idx_tasks_milestone_id ON tasks(milestone_id);
CREATE INDEX idx_tasks_assignee_id ON tasks(assignee_id);
CREATE INDEX idx_tasks_status ON tasks(status);

CREATE TRIGGER trg_tasks_updated_at
    BEFORE UPDATE ON tasks FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 8. DEPENDENCIES (Task-to-Task or Module-to-Module - FR-09)
-- =============================================================================
CREATE TABLE dependencies (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    entity_type         VARCHAR(20) NOT NULL CHECK (entity_type IN ('task', 'module')),
    source_task_id      UUID REFERENCES tasks(id) ON DELETE CASCADE,
    target_task_id      UUID REFERENCES tasks(id) ON DELETE CASCADE,
    source_module_id    UUID REFERENCES modules(id) ON DELETE CASCADE,
    target_module_id    UUID REFERENCES modules(id) ON DELETE CASCADE,
    dependency_type     VARCHAR(30) NOT NULL DEFAULT 'blocks' CHECK (
                            dependency_type IN ('blocks', 'depends_on', 'relates_to')
                        ),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_dependency_entities CHECK (
        (entity_type = 'task' AND source_task_id IS NOT NULL AND target_task_id IS NOT NULL
            AND source_task_id <> target_task_id
            AND source_module_id IS NULL AND target_module_id IS NULL)
        OR
        (entity_type = 'module' AND source_module_id IS NOT NULL AND target_module_id IS NOT NULL
            AND source_module_id <> target_module_id
            AND source_task_id IS NULL AND target_task_id IS NULL)
    )
);

CREATE INDEX idx_dependencies_project_id ON dependencies(project_id);
CREATE INDEX idx_dependencies_source_task ON dependencies(source_task_id) WHERE source_task_id IS NOT NULL;
CREATE INDEX idx_dependencies_target_task ON dependencies(target_task_id) WHERE target_task_id IS NOT NULL;

-- =============================================================================
-- 9. DOCUMENTS (SDLC Docs, Reports, Presentations - FR-06, FR-27, FR-28, FR-36)
-- =============================================================================
CREATE TABLE documents (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    created_by      UUID REFERENCES users(id) ON DELETE SET NULL,
    title           VARCHAR(255) NOT NULL,
    doc_type        VARCHAR(40) NOT NULL CHECK (
                        doc_type IN ('sdlc', 'report', 'presentation', 'meeting_note', 'technical_spec', 'other')
                    ),
    content         TEXT NOT NULL,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb, -- e.g., slide JSON for presentations
    language        VARCHAR(10) NOT NULL DEFAULT 'en',
    version         INTEGER NOT NULL DEFAULT 1,
    ai_generated    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_documents_project_id ON documents(project_id);
CREATE INDEX idx_documents_doc_type ON documents(doc_type);

CREATE TRIGGER trg_documents_updated_at
    BEFORE UPDATE ON documents FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 9a. DECISIONS (Project decisions available to internal roles)
-- =============================================================================
CREATE TABLE decisions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title           VARCHAR(255) NOT NULL,
    description     TEXT NOT NULL,
    status          VARCHAR(30) NOT NULL DEFAULT 'approved'
                        CHECK (status IN ('proposed', 'approved', 'rejected')),
    created_by      UUID REFERENCES users(id) ON DELETE SET NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_decisions_project_id ON decisions(project_id);

CREATE TRIGGER trg_decisions_updated_at
    BEFORE UPDATE ON decisions FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 10. EMBEDDINGS (RAG Project Knowledge Layer - Section 21, FR-13, FR-14)
-- =============================================================================
CREATE TABLE embeddings (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE, -- Enforces tenant/project isolation
    source_type     VARCHAR(40) NOT NULL CONSTRAINT embeddings_source_type_allowed_check CHECK (
                        source_type IN ('document', 'requirement', 'module', 'task', 'client_request', 'decision', 'risk', 'conversation')
                    ),
    source_id       UUID NOT NULL,
    title           VARCHAR(255) NOT NULL DEFAULT '',
    allowed_roles   TEXT[] NOT NULL DEFAULT ARRAY[]::TEXT[],
    chunk_index     INTEGER NOT NULL DEFAULT 0,
    chunk_text      TEXT NOT NULL,
    embedding       vector(1536) NOT NULL, -- Adjust dimension to match chosen embedding model
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb, -- Access scope, source title, section
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source_type, source_id, chunk_index)
);

CREATE INDEX idx_embeddings_project_id ON embeddings(project_id);
CREATE INDEX idx_embeddings_source ON embeddings(source_type, source_id);
CREATE INDEX idx_embeddings_allowed_roles ON embeddings USING GIN (allowed_roles);
-- HNSW index for fast approximate nearest-neighbor cosine similarity search
CREATE INDEX idx_embeddings_vector_hnsw ON embeddings USING hnsw (embedding vector_cosine_ops);

-- =============================================================================
-- 11. COMMITS (VCS Progress Evidence - FR-17)
-- =============================================================================
CREATE TABLE commits (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    task_id         UUID REFERENCES tasks(id) ON DELETE SET NULL,
    repo_name       VARCHAR(255) NOT NULL,
    branch          VARCHAR(255),
    commit_hash     VARCHAR(64) NOT NULL,
    author_email    VARCHAR(255) NOT NULL,
    message         TEXT NOT NULL,
    pr_number       INTEGER,
    pr_status       VARCHAR(30) CHECK (pr_status IN ('open', 'merged', 'closed')),
    committed_at    TIMESTAMPTZ NOT NULL,
    ingested_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (project_id, commit_hash)
);

CREATE INDEX idx_commits_project_id ON commits(project_id);
CREATE INDEX idx_commits_task_id ON commits(task_id);

-- =============================================================================
-- 12. TESTS (Requirement-to-Test Traceability & Evidence - FR-18)
-- =============================================================================
CREATE TABLE tests (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    requirement_id      UUID REFERENCES requirements(id) ON DELETE SET NULL,
    task_id             UUID REFERENCES tasks(id) ON DELETE SET NULL,
    code                VARCHAR(50) NOT NULL, -- e.g., TC-01
    title               VARCHAR(255) NOT NULL,
    description         TEXT,
    status              VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (
                            status IN ('pending', 'passed', 'failed', 'blocked', 'skipped')
                        ),
    last_executed_at    TIMESTAMPTZ,
    execution_details   JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (project_id, code)
);

CREATE INDEX idx_tests_project_id ON tests(project_id);
CREATE INDEX idx_tests_requirement_id ON tests(requirement_id);
CREATE INDEX idx_tests_status ON tests(status);

CREATE TRIGGER trg_tests_updated_at
    BEFORE UPDATE ON tests FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 13. RISKS (Automated Risk Detection & Rationale - FR-20, FR-21)
-- =============================================================================
CREATE TABLE risks (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title               VARCHAR(255) NOT NULL,
    rationale           TEXT NOT NULL, -- Explainability (FR-21)
    severity            VARCHAR(20) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    probability         VARCHAR(20) NOT NULL CHECK (probability IN ('low', 'medium', 'high')),
    status              VARCHAR(30) NOT NULL DEFAULT 'open' CHECK (
                            status IN ('open', 'mitigating', 'mitigated', 'dismissed')
                        ),
    affected_entities   JSONB NOT NULL DEFAULT '{}'::jsonb, -- e.g., {"task_ids": [...], "module_ids": [...]}
    detected_by_ai      BOOLEAN NOT NULL DEFAULT TRUE,
    reviewed_by         UUID REFERENCES users(id) ON DELETE SET NULL,
    resolution_notes    TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_risks_project_id ON risks(project_id);
CREATE INDEX idx_risks_status ON risks(status);

CREATE TRIGGER trg_risks_updated_at
    BEFORE UPDATE ON risks FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 14. CLIENT REQUESTS (Client Portal - FR-22, FR-23, FR-24)
-- =============================================================================
CREATE TABLE client_requests (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id          UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    client_id           UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    title               VARCHAR(255) NOT NULL,
    description         TEXT NOT NULL,
    category            VARCHAR(40) NOT NULL DEFAULT 'feature' CHECK (
                            category IN ('feature', 'change_request', 'bug_report', 'question', 'other')
                        ),
    language            VARCHAR(10) NOT NULL DEFAULT 'en',
    ai_summary          TEXT,
    status              VARCHAR(30) NOT NULL DEFAULT 'submitted' CHECK (
                            status IN ('submitted', 'under_review', 'linked_to_change', 'resolved', 'rejected')
                        ),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_client_requests_project_id ON client_requests(project_id);
CREATE INDEX idx_client_requests_client_id ON client_requests(client_id);

CREATE TRIGGER trg_client_requests_updated_at
    BEFORE UPDATE ON client_requests FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- =============================================================================
-- 15. REQUIREMENT CHANGES (Impact Analysis & Human Approval Gate - FR-05, FR-24..26)
-- =============================================================================
CREATE TABLE requirement_changes (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id              UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    requirement_id          UUID NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
    client_request_id       UUID REFERENCES client_requests(id) ON DELETE SET NULL, -- FR-24
    proposed_by             UUID NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    proposed_title          VARCHAR(255),
    proposed_description    TEXT NOT NULL,
    impact_report           JSONB NOT NULL DEFAULT '{}'::jsonb, -- Affected modules, tasks, tests (FR-25)
    status                  VARCHAR(30) NOT NULL DEFAULT 'pending_approval' CHECK (
                                status IN ('pending_approval', 'approved', 'rejected')
                            ),
    reviewed_by             UUID REFERENCES users(id) ON DELETE SET NULL,
    review_rationale        TEXT,
    reviewed_at             TIMESTAMPTZ,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_req_changes_project_id ON requirement_changes(project_id);
CREATE INDEX idx_req_changes_requirement_id ON requirement_changes(requirement_id);
CREATE INDEX idx_req_changes_status ON requirement_changes(status);

CREATE TRIGGER trg_req_changes_updated_at
    BEFORE UPDATE ON requirement_changes FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE requirement_versions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    requirement_id      UUID NOT NULL REFERENCES requirements(id) ON DELETE CASCADE,
    version             INTEGER NOT NULL,
    title               VARCHAR(255) NOT NULL,
    description         TEXT NOT NULL,
    changed_by          UUID REFERENCES users(id) ON DELETE SET NULL,
    change_id           UUID REFERENCES requirement_changes(id) ON DELETE SET NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (requirement_id, version)
);

-- =============================================================================
-- 16. AUDIT LOGS (Accountability & AI Action Governance - FR-15, FR-38)
-- =============================================================================
CREATE TABLE audit_logs (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    company_id          UUID NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
    project_id          UUID REFERENCES projects(id) ON DELETE SET NULL,
    actor_id            UUID REFERENCES users(id) ON DELETE SET NULL,
    actor_type          VARCHAR(20) NOT NULL CHECK (actor_type IN ('human', 'ai_assistant', 'system')),
    action              VARCHAR(100) NOT NULL, -- e.g., 'requirement.approve', 'plan.override', 'risk.dismiss'
    entity_type         VARCHAR(50) NOT NULL,
    entity_id           UUID,
    ai_suggested        BOOLEAN NOT NULL DEFAULT FALSE,
    approval_status     VARCHAR(30) CHECK (
                            approval_status IN ('not_applicable', 'pending', 'approved', 'rejected')
                        ) DEFAULT 'not_applicable',
    details             JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_logs_company_id ON audit_logs(company_id);
CREATE INDEX idx_audit_logs_project_id ON audit_logs(project_id);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at DESC);

CREATE TABLE assistant_messages (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id      UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role            VARCHAR(30) NOT NULL CHECK (role IN ('pm', 'developer', 'tester', 'client', 'admin')),
    message         TEXT NOT NULL,
    answer          TEXT NOT NULL,
    citations       JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_assistant_messages_user_project
    ON assistant_messages(user_id, project_id, created_at);