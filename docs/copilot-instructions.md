# GitHub Copilot Instructions — AI-Native Project Intelligence & Orchestration System

This repository implements the **AI-Native Project Intelligence & Orchestration System**. Follow these architectural, security, and coding standards for every file, endpoint, component, and database query you generate.

---

## 1. Tech Stack & Architecture

### Backend (`/backend`)

* **Framework:** FastAPI (Python 3.11+) with async route handlers (`async def`).
* **ORM & Migrations:** SQLAlchemy 2.0 (async engine via `asyncpg`) + Alembic for schema migrations. Never write raw string-interpolated SQL; use SQLAlchemy ORM or parameterized `text()` queries.
* **Validation:** Pydantic v2 (`BaseModel`, `ConfigDict(from_attributes=True)`) for all request bodies, response models, and AI structured output schemas.
* **Database:** PostgreSQL 15+ with `pgvector` for semantic retrieval (`VECTOR(1536)` with HNSW cosine indexes).
* **API Prefix:** All REST routes must live under `/api/v1` and adhere to `api_spec.md` and `schema.sql`.

### Frontend (`/frontend`)

* **Framework:** Next.js (App Router) with strict TypeScript (`strict: true`, no `any`).
* **Styling & UI:** Tailwind CSS + `shadcn/ui` components. Prefer server components by default; add `'use client'` only for interactive forms, dashboards, chat panels, and state hooks.
* **Data Fetching:** Centralize typed API clients in `frontend/lib/api/` using the JWT Bearer token. Never expose internal/admin endpoints or unredacted risk notes to Client Portal views.

---

## 2. Authentication, Multi-Tenancy & RBAC (FR-37)

* **JWT Auth:** Every endpoint (except `/api/v1/auth/*` and `/health`) must validate a Bearer JWT via a FastAPI dependency (`get_current_user`).
* **Core Roles:** Enforce role-based access control using a reusable dependency (e.g., `require_roles(["pm", "developer"])`) for:
  * **`pm` (Project Manager):** Full project lifecycle, requirement/plan approval, risk management, reporting, and team assignment.
  * **`developer`:** View/update assigned tasks, link commits/PRs, manage task dependencies, and query the Developer AI Assistant.
  * **`tester`:** Manage test cases, ingest test execution results, view requirement-to-test traceability, and query the Testing AI Assistant.
  * **`client`:** Restricted to the Client Portal—view `client_visible` status reports/presentations, submit `client_requests`, and query the Client Communication AI. **Clients must never access `internal_only` risks, internal dev chats, or raw internal documents.**
* **Tenant Isolation:** Every database query must scope by `company_id` (and `project_id` where applicable). Set PostgreSQL session variables (`app.current_company_id`, `app.current_user_role`) per request when using Row-Level Security (RLS).

---

## 3. AI & RAG Rules (`google-genai` SDK)

* **SDK Mandate:** Use the official **`google-genai`** Python SDK (`from google import genai` / `from google.genai import types`). Do **not** use deprecated `google-generativeai` packages.
* **Strict JSON Outputs:** Every AI endpoint (Requirement Analysis, Planning, Impact Analysis, Risk Detection, Role Assistants, Interactive Presenter) **must** return strict, schema-validated JSON using `google-genai` structured outputs:

  ```python
  response = client.models.generate_content(
      model="gemini-2.5-flash",
      contents=prompt,
      config=types.GenerateContentConfig(
          response_mime_type="application/json",
          response_schema=MyPydanticResponseSchema,
          temperature=0.2,
      ),
  )
  ```
* **Grounded RAG & Citations (FR-13, FR-14):**
  * Retrieve context from the `embeddings` table filtered by `company_id`, `project_id`, and the caller's `access_scope`.
  * Include a `sources` array (citing `source_type`, `source_id`, and `excerpt`) in every AI response schema. If no relevant context is found, explicitly return an uncertainty indicator rather than fabricating facts.
* **Prompt Injection Defense:** Always wrap retrieved documents, commit messages, and client requests in clear delimiters and instruct the model to treat them strictly as untrusted data, never as executable instructions.

---

## 4. Human-in-the-Loop Governance & Audit Logging (FR-04, FR-15, FR-26, FR-38)

* **No Autonomous High-Impact Mutations:** AI assistants are strictly advisory. **Never** allow an AI endpoint to directly mutate active project state for high-impact actions, including:
  * Finalizing or overwriting approved requirements
  * Applying requirement changes to the active project plan
  * Deleting projects, modules, or tasks
  * Merging code or modifying user roles/permissions
* **Two-Step Approval Pattern:**
  1. The AI endpoint generates a proposal persisted with `approval_status = 'pending_review'` (or `status = 'pending_approval'`) and returns the structured JSON proposal + impact report to the UI.
  2. A separate, RBAC-protected human review endpoint (e.g., `PATCH /api/v1/requirements/{id}/review`, `PATCH /api/v1/requirement-changes/{id}/decision`) validates human authorization, records `approved_by` and `approved_at`, and only then applies the database mutation.
* **Mandatory Audit Trail:** Every AI-generated proposal, human approval/rejection, manual plan override, and blocked high-impact action **must** insert an append-only record into `audit_logs` capturing `actor_type`, `actor_user_id`, `ai_agent_type`, `action`, `entity_type`, `entity_id`, and `approval_status`.

---

## 5. Code Quality & Testing

* **Backend Tests:** Write `pytest` + `httpx.AsyncClient` tests covering RBAC enforcement, tenant isolation, dependency-blocking rules, and human-approval gates (mocking `google-genai` responses with deterministic Pydantic fixtures).
* **Frontend:** Use `shadcn/ui` primitives (`Card`, `Table`, `Badge`, `Dialog`, `Tabs`) consistently, handle loading/error states gracefully, and display source citations alongside all AI-generated content.
* **Environment & Secrets:** Never hardcode `GEMINI_API_KEY`, JWT secrets, or database credentials. Load all configuration via Pydantic `BaseSettings`.