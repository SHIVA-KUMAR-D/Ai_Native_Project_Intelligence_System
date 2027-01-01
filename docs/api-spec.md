# REST API Specification

**AI-Native Project Intelligence & Orchestration System**

All endpoints are prefixed with `/api/v1`. Every request (except authentication) requires a Bearer JWT token (`Authorization: Bearer <token>`). Tenant (`company_id`) and RBAC permissions (FR-37) are enforced from the authenticated token.

---

## 1. Project & Requirement Management (FR-01 – FR-05)

### `POST /api/v1/projects`

Creates a new project from an unstructured description (FR-01, FR-02).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:**

```json
{
  "name": "FinTrack Mobile App",
  "raw_description": "A personal finance app with expense tracking, bank sync, and AI budgeting insights.",
  "target_start_date": "2027-01-15",
  "target_end_date": "2027-06-30"
}
```

**Response (`201 Created`):**

```json
{
  "id": "b3a1c9d0-1234-4f5a-9b8c-000000000001",
  "name": "FinTrack Mobile App",
  "status": "draft",
  "created_at": "2026-12-31T11:26:00Z"
}
```

### `POST /api/v1/projects/{project_id}/requirements/analyze`

Triggers AI Requirement Analysis to generate structured functional and non-functional requirements (FR-03).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:** `{}` (Uses the project's `raw_description`, or optional `{"additional_context": "..."}`)

**Response (`201 Created`):**

```json
{
  "project_id": "b3a1c9d0-1234-4f5a-9b8c-000000000001",
  "generated_count": 2,
  "requirements": [
    {
      "id": "req-001",
      "code": "FR-01",
      "title": "Expense Logging",
      "category": "functional",
      "priority": "high",
      "status": "pending_review",
      "ai_generated": true
    }
  ]
}
```

### `PATCH /api/v1/requirements/{requirement_id}/review`

Reviews, edits, approves, or rejects an AI-generated requirement (FR-04).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:**

```json
{
  "status": "approved",
  "title": "Manual & Automated Expense Logging",
  "priority": "critical"
}
```

**Response (`200 OK`):**

```json
{
  "id": "req-001",
  "status": "approved",
  "version": 1,
  "approved_at": "2026-12-31T11:30:00Z"
}
```

---

## 2. SDLC Generation & Planning (FR-06 – FR-11)

### `POST /api/v1/projects/{project_id}/sdlc/generate`

Generates draft SDLC documentation from approved requirements (FR-06).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:**

```json
{
  "sections": ["architecture", "database_design", "testing_strategy"],
  "language": "en"
}
```

**Response (`201 Created`):**

```json
{
  "document_id": "doc-101",
  "doc_type": "sdlc",
  "title": "FinTrack SDLC Baseline v1",
  "version": 1,
  "ai_generated": true
}
```

### `POST /api/v1/projects/{project_id}/plan/generate`

Generates proposed modules, milestones, tasks, dependencies, and team-role estimates (FR-07, FR-08, FR-10).\
**Roles:** `admin`, `pm`

**Request Body:**

```json
{
  "team_size_constraint": 5
}
```

**Response (`201 Created`):**

```json
{
  "modules_created": 4,
  "milestones_created": 3,
  "tasks_created": 18,
  "suggested_roles": [
    { "role": "developer", "headcount": 3 },
    { "role": "tester", "headcount": 1 },
    { "role": "designer", "headcount": 1 }
  ]
}
```

### `POST /api/v1/projects/{project_id}/dependencies`

Defines a dependency between two tasks or two modules (FR-09).\
**Roles:** `admin`, `pm`, `developer`

**Request Body:**

```json
{
  "entity_type": "task",
  "source_task_id": "task-101",
  "target_task_id": "task-102",
  "dependency_type": "blocks"
}
```

**Response (`201 Created`):**

```json
{
  "id": "dep-501",
  "entity_type": "task",
  "source_task_id": "task-101",
  "target_task_id": "task-102",
  "dependency_type": "blocks"
}
```

---

## 3. Role-Specific AI Assistants & RAG (FR-12 – FR-15, FR-34 – FR-35)

### `POST /api/v1/projects/{project_id}/assistant/query`

Queries a role-scoped AI assistant grounded in the project's `pgvector` embeddings, returning source citations and respecting language preferences. High-impact actions are never auto-executed (FR-15).\
**Roles:** `pm`, `developer`, `tester`, `client` (scoped automatically)

**Request Body:**

```json
{
  "assistant_type": "developer",
  "query": "What authentication method is required for the API Auth task?",
  "language": "auto"
}
```

**Response (`200 OK`):**

```json
{
  "detected_language": "en",
  "answer": "The API Auth task requires JWT Bearer tokens with RBAC enforcement as specified in Requirement NFR-04.",
  "sources": [
    {
      "source_type": "requirement",
      "source_id": "req-004",
      "excerpt": "All API endpoints must authenticate via JWT and enforce role-based access control."
    }
  ],
  "proposed_action": null
}
```

---

## 4. Evidence-Based Monitoring & Risk Detection (FR-16 – FR-21)

### `POST /api/v1/projects/{project_id}/evidence/commits`

Ingests VCS commit/PR activity as a progress-evidence source (FR-17).\
**Roles:** `devops`, `developer`, `system` (webhook)

**Request Body:**

```json
{
  "task_id": "task-101",
  "repo_name": "fintrack-backend",
  "branch": "feat/auth",
  "commit_hash": "a1b2c3d4e5f6",
  "author_email": "dev@company.com",
  "message": "Implement JWT middleware for task-101",
  "pr_number": 42,
  "pr_status": "merged",
  "committed_at": "2026-12-31T10:00:00Z"
}
```

**Response (`201 Created`):**

```json
{
  "id": "commit-901",
  "task_id": "task-101",
  "ingested_at": "2026-12-31T10:01:00Z"
}
```

### `POST /api/v1/projects/{project_id}/evidence/tests`

Ingests test execution results linked to requirements (FR-18).\
**Roles:** `tester`, `devops`, `system` (CI/CD webhook)

**Request Body:**

```json
{
  "requirement_id": "req-001",
  "code": "TC-01",
  "title": "Verify expense creation endpoint",
  "status": "passed",
  "last_executed_at": "2026-12-31T10:15:00Z"
}
```

**Response (`200 OK`):**

```json
{
  "id": "test-301",
  "code": "TC-01",
  "status": "passed"
}
```

### `GET /api/v1/projects/{project_id}/health`

Returns the multi-signal project health indicator and active flagged risks with rationale (FR-19, FR-20, FR-21).\
**Roles:** `admin`, `pm`, `developer`, `tester`, `stakeholder`

**Response (`200 OK`):**

```json
{
  "project_id": "b3a1c9d0-1234-4f5a-9b8c-000000000001",
  "health_score": 78.5,
  "signals": {
    "tasks_completed_pct": 62.0,
    "vcs_activity_status": "active",
    "tests_passing_pct": 91.0
  },
  "open_risks": [
    {
      "id": "risk-201",
      "title": "Overdue blocking task: API Auth",
      "severity": "high",
      "rationale": "Task 'API Auth' is 2 days overdue and blocks 3 dependent tasks in Module 2.",
      "status": "open"
    }
  ]
}
```

---

## 5. Client Portal & Requirement-Change Impact Analysis (FR-22 – FR-26)

### `POST /api/v1/projects/{project_id}/client-requests`

Submits a client request through the portal; automatically logs and categorizes it (FR-22, FR-23).\
**Roles:** `client`, `pm`

**Request Body:**

```json
{
  "title": "Add multi-currency support",
  "description": "Users should be able to log expenses in EUR and INR in addition to USD.",
  "language": "en"
}
```

**Response (`201 Created`):**

```json
{
  "id": "creq-401",
  "category": "change_request",
  "status": "submitted",
  "ai_summary": "Request to extend expense logging to support EUR and INR currencies."
}
```

### `POST /api/v1/projects/{project_id}/requirement-changes`

Proposes a requirement change (optionally linked to a client request) and triggers automated impact analysis across modules, tasks, and tests (FR-24, FR-25).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:**

```json
{
  "requirement_id": "req-001",
  "client_request_id": "creq-401",
  "proposed_description": "Users shall log expenses in USD, EUR, or INR with automatic exchange-rate conversion."
}
```

**Response (`201 Created`):**

```json
{
  "id": "rc-601",
  "status": "pending_approval",
  "impact_report": {
    "affected_modules": ["mod-01"],
    "affected_tasks": ["task-101", "task-105"],
    "affected_tests": ["TC-01", "TC-04"],
    "estimated_effort_delta_hours": 12
  }
}
```

### `PATCH /api/v1/requirement-changes/{change_id}/decision`

Human approval gate to apply or reject a requirement change (FR-26).\
**Roles:** `admin`, `pm`, `ba`

**Request Body:**

```json
{
  "decision": "approved",
  "review_rationale": "Approved for Milestone 2; buffer accommodates 12 extra hours."
}
```

**Response (`200 OK`):**

```json
{
  "id": "rc-601",
  "status": "approved",
  "requirement_new_version": 2,
  "reviewed_at": "2026-12-31T11:45:00Z"
}
```

---

## 6. Reporting, Presentations & Interactive AI Presenter (FR-27 – FR-33, FR-36)

### `POST /api/v1/projects/{project_id}/artifacts/generate`

Generates a status report or slide-deck presentation in the requested language (FR-27, FR-28, FR-36).\
**Roles:** `admin`, `pm`, `ba`, `client` (reports only)

**Request Body:**

```json
{
  "doc_type": "presentation",
  "audience": "client",
  "language": "en"
}
```

**Response (`201 Created`):**

```json
{
  "document_id": "doc-205",
  "doc_type": "presentation",
  "title": "FinTrack Q1 Status Deck",
  "slide_count": 8
}
```

### `POST /api/v1/presentations/{document_id}/interrupt`

Handles an interactive presentation interruption: pauses playback, retrieves project context, answers the question, and tracks confirmation before resuming (FR-29 – FR-33).\
**Roles:** All authenticated project members

**Request Body:**

```json
{
  "current_slide_index": 3,
  "question": "Why is the API Auth task delayed?",
  "language": "en"
}
```

**Response (`200 OK`):**

```json
{
  "state": "confirming_understanding",
  "paused_at_slide": 3,
  "answer": "API Auth is delayed by 2 days due to pending OAuth provider configuration, which is currently flagged as a high-severity risk.",
  "sources": [{ "source_type": "risk", "source_id": "risk-201" }],
  "confirmation_prompt": "Does that answer your question, or would you like me to explain further before resuming Slide 3?"
}
```

---

## 7. Audit Logs (FR-38)

### `GET /api/v1/projects/{project_id}/audit-logs`

Retrieves the audit trail of significant actions, including AI-suggested changes and their approval status.\
**Roles:** `admin`, `pm`

**Response (`200 OK`):**

```json
{
  "items": [
    {
      "id": "aud-901",
      "actor_type": "human",
      "action": "requirement_change.approved",
      "entity_type": "requirement_change",
      "entity_id": "rc-601",
      "ai_suggested": true,
      "approval_status": "approved",
      "created_at": "2026-12-31T11:45:00Z"
    }
  ]
}
```