import json
import hashlib
import re
import secrets
from datetime import datetime, timedelta, timezone
from contextlib import asynccontextmanager
from typing import Annotated, TypeAlias
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    CurrentUser,
    create_access_token,
    get_current_user,
    hash_password,
    require_project_access,
    require_roles,
    verify_password,
)
from app.config import settings
from app.database import engine, get_session
from app.schemas import (
    AssistantHistoryItem,
    ChangeDecision,
    ChatRequest,
    ChatResponse,
    Citation,
    ClientRequestCreate,
    DecisionRequest,
    DecisionCreate,
    DecisionUpdate,
    DocumentUpdate,
    ImpactAnalysis,
    ImpactRequest,
    LoginRequest,
    LanguageRequest,
    RegistrationInviteCreate,
    RegistrationInviteResponse,
    RegistrationRequest,
    ProjectImpactRequest,
    RequirementCreate,
    RequirementAnalysisRequest,
    RequirementAnalysisOutput,
    RequirementReview,
    ModuleCreate,
    TaskCreate,
    ReportOutput,
    ReportRequest,
    SimulatedCommit,
    SimulatedTest,
    TaskUpdate,
    TokenResponse,
    UserResponse,
)
from app.services.audit import record_audit
from app.services.generation import generate_structured, normalize_markdown_newlines
from app.services.rag_service import (
    HIGH_IMPACT_PATTERN,
    answer_from_context,
    index_source as _rag_index_source,
    retrieve_context,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title="AI-Native Project Intelligence & Orchestration System",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
SessionDep: TypeAlias = Annotated[AsyncSession, Depends(get_session)]
UserDep: TypeAlias = Annotated[CurrentUser, Depends(get_current_user)]
ManagerDep: TypeAlias = Annotated[
    CurrentUser,
    Depends(require_roles("admin", "pm")),
]


async def index_source(
    session: AsyncSession,
    *,
    project_id: UUID,
    source_type: str,
    source_id: UUID,
    title: str,
    content: str,
    allowed_roles: list[str] | None = None,
) -> int:
    try:
        return await _rag_index_source(
            session,
            project_id=project_id,
            source_type=source_type,
            source_id=source_id,
            title=title,
            content=content,
            allowed_roles=allowed_roles,
        )
    except RuntimeError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not index {source_type} in project knowledge: {exc}",
        ) from exc


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/auth/login", response_model=TokenResponse)
async def login(request: LoginRequest, session: SessionDep) -> TokenResponse:
    result = await session.execute(
        text(
            """
            SELECT id, company_id, email, full_name, role, password_hash, is_active
            FROM users
            WHERE lower(email) = lower(:email)
            """
        ),
        {"email": request.email},
    )
    row = result.mappings().first()
    if (
        row is None
        or not row["is_active"]
        or not verify_password(request.password, row["password_hash"])
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    user = CurrentUser(
        id=row["id"],
        company_id=row["company_id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
    )
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        ),
    )


@app.post("/api/v1/auth/register", response_model=TokenResponse, status_code=201)
async def register(
    request: RegistrationRequest, session: SessionDep
) -> TokenResponse:
    profile_details: dict[str, object] = {}
    if request.role == "pm":
        company_name = request.company_name.strip()
        slug_base = re.sub(r"[^a-z0-9]+", "-", company_name.lower()).strip("-")
        slug = f"{(slug_base or 'workspace')[:70]}-{uuid4().hex[:8]}"
        company_result = await session.execute(
            text(
                """
                INSERT INTO companies (name, slug)
                VALUES (:name, :slug)
                RETURNING id
                """
            ),
            {"name": company_name, "slug": slug},
        )
        company_id = company_result.scalar_one()
        profile_details = {"job_title": request.job_title}
    else:
        token_hash = hashlib.sha256(request.invite_code.encode("utf-8")).hexdigest()
        invite_result = await session.execute(
            text(
                """
                UPDATE registration_invites
                SET used_at = NOW()
                WHERE token_hash = :token_hash
                  AND role = :role
                  AND used_at IS NULL
                  AND expires_at > NOW()
                  AND (email IS NULL OR lower(email) = :email)
                RETURNING id, company_id
                """
            ),
            {
                "token_hash": token_hash,
                "role": request.role,
                "email": request.email,
            },
        )
        invite = invite_result.mappings().first()
        if invite is None:
            await session.rollback()
            raise HTTPException(
                status_code=400,
                detail="Invite code is invalid, expired, already used, or not assigned to this email and role.",
            )
        company_id = invite["company_id"]
        if request.role == "developer":
            profile_details = {
                "specialization": request.specialization,
                "technology_stack": request.technology_stack,
            }
        elif request.role == "tester":
            profile_details = {
                "testing_focus": request.testing_focus,
                "testing_tools": request.testing_tools,
            }
        else:
            profile_details = {
                "client_organization": request.client_organization,
                "client_project_reference": request.client_project_reference,
            }

    user_result = await session.execute(
        text(
            """
            INSERT INTO users
                (company_id, email, password_hash, full_name, role, profile_details)
            VALUES
                (:company_id, :email, :password_hash, :full_name, :role,
                 CAST(:profile_details AS jsonb))
            ON CONFLICT (email) DO NOTHING
            RETURNING id, company_id, email, full_name, role
            """
        ),
        {
            "company_id": company_id,
            "email": request.email,
            "password_hash": hash_password(request.password),
            "full_name": request.full_name,
            "role": request.role,
            "profile_details": json.dumps(profile_details),
        },
    )
    row = user_result.mappings().first()
    if row is None:
        await session.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    user = CurrentUser(
        id=row["id"],
        company_id=row["company_id"],
        email=row["email"],
        full_name=row["full_name"],
        role=row["role"],
    )
    project_id = None
    if request.role == "pm":
        project_result = await session.execute(
            text(
                """
                INSERT INTO projects
                    (company_id, created_by, name, raw_description, status)
                VALUES
                    (:company_id, :created_by, :name, :description, 'active')
                RETURNING id
                """
            ),
            {
                "company_id": company_id,
                "created_by": user.id,
                "name": request.project_name.strip(),
                "description": request.project_description.strip(),
            },
        )
        project_id = project_result.scalar_one()
    await record_audit(
        session,
        user,
        project_id,
        "user.registered",
        "user",
        user.id,
        {"role": user.role},
        actor_type="human",
    )
    await session.commit()
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
        ),
    )


@app.post(
    "/api/v1/auth/invitations",
    response_model=RegistrationInviteResponse,
    status_code=201,
)
async def create_registration_invite(
    request: RegistrationInviteCreate,
    session: SessionDep,
    user: ManagerDep,
) -> RegistrationInviteResponse:
    invite_code = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=request.expires_in_days)
    result = await session.execute(
        text(
            """
            INSERT INTO registration_invites
                (company_id, created_by, email, role, token_hash, expires_at)
            VALUES
                (:company_id, :created_by, :email, :role, :token_hash, :expires_at)
            RETURNING id
            """
        ),
        {
            "company_id": user.company_id,
            "created_by": user.id,
            "email": request.email,
            "role": request.role,
            "token_hash": hashlib.sha256(invite_code.encode("utf-8")).hexdigest(),
            "expires_at": expires_at,
        },
    )
    invite_id = result.scalar_one()
    await record_audit(
        session,
        user,
        None,
        "registration.invite_created",
        "registration_invite",
        invite_id,
        {"role": request.role, "email": request.email, "expires_at": expires_at.isoformat()},
        actor_type="human",
    )
    await session.commit()
    return RegistrationInviteResponse(
        invite_code=invite_code,
        role=request.role,
        email=request.email,
        expires_at=expires_at,
    )


async def _chat(
    project_id: UUID,
    request: ChatRequest,
    session: AsyncSession,
    user: CurrentUser,
) -> ChatResponse:
    await require_project_access(session, project_id, user)
    role = user.role.lower()
    if role not in {"pm", "developer", "tester", "client", "admin"}:
        raise HTTPException(status_code=403, detail="This role cannot use project chat.")

    if HIGH_IMPACT_PATTERN.search(request.message):
        await record_audit(
            session,
            user,
            project_id,
            "assistant.high_impact_action_blocked",
            "assistant_message",
            details={"message": request.message[:1000], "role": role},
        )
        await session.commit()
        return ChatResponse(
            answer=(
                "I can’t perform that high-impact action. Explicit manual "
                "authorization through the appropriate project workflow is required."
            ),
            citations=[],
            requires_approval=True,
        )

    try:
        context = await retrieve_context(
            session,
            project_id=project_id,
            role=role,
            query=request.message,
            limit=5,
        )
        answer = await answer_from_context(
            role=role,
            message=request.message,
            language=request.language,
            context=context,
        )
        citations = [
            Citation(
                source_type=row["source_type"],
                source_id=str(row["source_id"]),
                title=row["title"],
                snippet=row["chunk_text"][:300],
            )
            for row in context
        ]
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"AI assistant failed: {exc}") from exc

    await session.execute(
        text(
            """
            INSERT INTO assistant_messages
                (project_id, user_id, role, message, answer, citations)
            VALUES
                (:project_id, :user_id, :role, :message, :answer,
                 CAST(:citations AS jsonb))
            """
        ),
        {
            "project_id": project_id,
            "user_id": user.id,
            "role": role,
            "message": request.message,
            "answer": answer,
            "citations": json.dumps(
                [item.model_dump() for item in citations]
            ),
        },
    )
    await session.commit()
    return ChatResponse(
        answer=answer,
        citations=citations,
        requires_approval=False,
    )


@app.post(
    "/api/v1/projects/{project_id}/chat",
    response_model=ChatResponse,
)
async def chat(
    project_id: UUID,
    request: ChatRequest,
    session: SessionDep,
    user: UserDep,
) -> ChatResponse:
    return await _chat(project_id, request, session, user)


@app.post(
    "/api/v1/projects/{project_id}/assistant/query",
    response_model=ChatResponse,
)
async def assistant_query(
    project_id: UUID,
    request: ChatRequest,
    session: SessionDep,
    user: UserDep,
) -> ChatResponse:
    return await _chat(project_id, request, session, user)


@app.get(
    "/api/v1/projects/{project_id}/chat/history",
    response_model=list[AssistantHistoryItem],
)
async def chat_history(
    project_id: UUID,
    session: SessionDep,
    user: UserDep,
    limit: int = 50,
) -> list[AssistantHistoryItem]:
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, message, answer, citations, created_at
            FROM assistant_messages
            WHERE project_id = :project_id AND user_id = :user_id
            ORDER BY created_at DESC
            LIMIT :limit
            """
        ),
        {"project_id": project_id, "user_id": user.id, "limit": min(max(limit, 1), 100)},
    )
    return [AssistantHistoryItem(**dict(row)) for row in result.mappings().all()]


@app.get("/api/v1/projects")
async def list_projects(session: SessionDep, user: UserDep):
    result = await session.execute(
        text(
            """
            SELECT id, name, status, health_score, created_at
            FROM projects
            WHERE company_id = :company_id
            ORDER BY created_at DESC
            """
        ),
        {"company_id": user.company_id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}")
async def get_project(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer", "tester")),
    ],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text("SELECT * FROM projects WHERE id = :project_id"),
        {"project_id": project_id},
    )
    return dict(result.mappings().one())


async def _fetch_health_data(session: AsyncSession, project_id: UUID) -> dict:
    result = await session.execute(
        text(
            """
            SELECT
                (SELECT count(*) FROM tasks WHERE project_id = :project_id) AS tasks_total,
                (SELECT count(*) FROM tasks WHERE project_id = :project_id
                    AND status = 'done') AS tasks_done,
                (SELECT count(*) FROM tests WHERE project_id = :project_id) AS tests_total,
                (SELECT count(*) FROM tests WHERE project_id = :project_id
                    AND status = 'passed') AS tests_passed,
                (SELECT count(*) FROM commits WHERE project_id = :project_id
                    AND committed_at >= NOW() - INTERVAL '14 days') AS recent_commits
            """
        ),
        {"project_id": project_id},
    )
    return dict(result.mappings().one())


async def _detect_risks(session: AsyncSession, project_id: UUID) -> list[dict]:
    candidates = await session.execute(
        text(
            """
            SELECT
                'Overdue blocker: ' || t.title AS title,
                'Task "' || t.title || '" was due ' || t.due_date::text
                    || ' and blocks ' || count(d.target_task_id)::text
                    || ' dependent task(s).' AS rationale,
                'high' AS severity,
                jsonb_build_object(
                    'task_ids', jsonb_build_array(t.id),
                    'dependent_task_ids',
                    jsonb_agg(d.target_task_id)
                ) AS affected_entities
            FROM tasks t
            JOIN dependencies d
              ON d.project_id = t.project_id
             AND d.entity_type = 'task'
             AND d.dependency_type = 'blocks'
             AND d.source_task_id = t.id
            WHERE t.project_id = :project_id
              AND t.due_date < CURRENT_DATE
              AND t.status <> 'done'
            GROUP BY t.id, t.title, t.due_date
            UNION ALL
            SELECT
                'Failed test for completed task: ' || t.title AS title,
                'Task "' || t.title || '" is marked done while test '
                    || test.code || ' is failed.' AS rationale,
                'high' AS severity,
                jsonb_build_object(
                    'task_ids', jsonb_build_array(t.id),
                    'test_ids', jsonb_build_array(test.id)
                ) AS affected_entities
            FROM tasks t
            JOIN tests test ON test.task_id = t.id AND test.status = 'failed'
            WHERE t.project_id = :project_id AND t.status = 'done'
            UNION ALL
            SELECT
                'Client request awaiting review: ' || cr.title AS title,
                'Client request "' || cr.title
                    || '" has status ' || cr.status || ' and is awaiting review.' AS rationale,
                'medium' AS severity,
                jsonb_build_object('client_request_ids', jsonb_build_array(cr.id))
                    AS affected_entities
            FROM client_requests cr
            WHERE cr.project_id = :project_id
              AND cr.status IN ('submitted', 'under_review')
            UNION ALL
            SELECT
                'Requirement change awaiting approval' AS title,
                'Requirement change for requirement ' || rc.requirement_id::text
                    || ' is pending approval.' AS rationale,
                'medium' AS severity,
                jsonb_build_object('requirement_change_ids',
                    jsonb_build_array(rc.id)) AS affected_entities
            FROM requirement_changes rc
            WHERE rc.project_id = :project_id
              AND rc.status = 'pending_approval'
            """
        ),
        {"project_id": project_id},
    )
    detected: list[dict] = []
    for item in candidates.mappings().all():
        row = dict(item)
        existing = await session.execute(
            text(
                """
                SELECT id, status FROM risks
                WHERE project_id = :project_id AND title = :title
                ORDER BY created_at DESC LIMIT 1
                """
            ),
            {"project_id": project_id, "title": row["title"]},
        )
        found = existing.mappings().first()
        if found is not None and found["status"] not in {"dismissed", "mitigated"}:
            row["id"] = found["id"]
            row["status"] = found["status"]
        elif found is None:
            inserted = await session.execute(
                text(
                    """
                    INSERT INTO risks
                        (project_id, title, rationale, severity, probability,
                         status, affected_entities, detected_by_ai)
                    VALUES
                        (:project_id, :title, :rationale, :severity, 'medium',
                         'open', CAST(:affected_entities AS jsonb), TRUE)
                    RETURNING id, status
                    """
                ),
                {
                    "project_id": project_id,
                    "title": row["title"],
                    "rationale": row["rationale"],
                    "severity": row["severity"],
                    "affected_entities": json.dumps(row["affected_entities"]),
                },
            )
            added = inserted.mappings().one()
            row["id"] = added["id"]
            row["status"] = added["status"]
        else:
            continue
        if row["status"] not in {"dismissed", "mitigated"}:
            vector_exists = await session.execute(
                text(
                    """
                    SELECT 1 FROM embeddings
                    WHERE source_type = 'risk' AND source_id = :risk_id
                    LIMIT 1
                    """
                ),
                {"risk_id": row["id"]},
            )
            if vector_exists.first() is None:
                try:
                    await _rag_index_source(
                        session,
                        project_id=project_id,
                        source_type="risk",
                        source_id=row["id"],
                        title=row["title"],
                        content=row["rationale"],
                    )
                except RuntimeError as exc:
                    row["index_warning"] = str(exc)
        detected.append(row)
    return detected


async def _health_report(session: AsyncSession, project_id: UUID) -> dict:
    signals = await _fetch_health_data(session, project_id)
    risks = await _detect_risks(session, project_id)
    trend_result = await session.execute(
        text(
            """
            SELECT days.day::date AS day,
                   count(DISTINCT c.id) AS commits,
                   count(DISTINCT t.id) AS test_runs
            FROM generate_series(
                CURRENT_DATE - INTERVAL '6 days', CURRENT_DATE, INTERVAL '1 day'
            ) AS days(day)
            LEFT JOIN commits c ON c.project_id = :project_id
                AND c.committed_at::date = days.day::date
            LEFT JOIN tests t ON t.project_id = :project_id
                AND t.last_executed_at::date = days.day::date
            GROUP BY days.day ORDER BY days.day
            """
        ),
        {"project_id": project_id},
    )
    trend = [
        {
            "date": row["day"].isoformat(),
            "commits": row["commits"],
            "test_runs": row["test_runs"],
        }
        for row in trend_result.mappings().all()
    ]

    task_ratio = (
        signals["tasks_done"] / signals["tasks_total"]
        if signals["tasks_total"]
        else None
    )
    test_ratio = (
        signals["tests_passed"] / signals["tests_total"]
        if signals["tests_total"]
        else None
    )
    vcs_score = min(signals["recent_commits"] * 10, 100) if signals["recent_commits"] else None

    available: list[tuple[float, float]] = []
    if task_ratio is not None:
        available.append((0.5, task_ratio * 100))
    if test_ratio is not None:
        available.append((0.3, test_ratio * 100))
    if vcs_score is not None:
        available.append((0.2, float(vcs_score)))
    health_score = (
        round(sum(weight * score for weight, score in available)
              / sum(weight for weight, _ in available), 1)
        if available
        else None
    )
    missing = []
    if task_ratio is None:
        missing.append("task")
    if test_ratio is None:
        missing.append("test")
    if vcs_score is None:
        missing.append("recent VCS activity")
    fallback_notice = (
        "No data is available for " + ", ".join(missing)
        + "; remaining health-signal weights were re-normalized."
        if missing
        else None
    )
    index_warnings = [
        risk["index_warning"]
        for risk in risks
        if risk.get("index_warning")
    ]
    if index_warnings:
        indexing_notice = (
            "Risk knowledge indexing is unavailable: "
            + "; ".join(dict.fromkeys(index_warnings))
        )
        fallback_notice = (
            f"{fallback_notice} {indexing_notice}"
            if fallback_notice
            else indexing_notice
        )
    await session.execute(
        text(
            """
            UPDATE projects
            SET health_score = :health_score,
                health_signals = CAST(:health_signals AS jsonb)
            WHERE id = :project_id
            """
        ),
        {
            "project_id": project_id,
            "health_score": health_score,
            "health_signals": json.dumps(
                {
                    "tasks_completed_pct": None if task_ratio is None else task_ratio * 100,
                    "tests_passing_pct": None if test_ratio is None else test_ratio * 100,
                    "recent_commits_14d": signals["recent_commits"],
                    "vcs_activity_score": vcs_score,
                }
            ),
        },
    )
    await session.commit()
    return {
        "project_id": str(project_id),
        "health_score": health_score,
        "signals": {
            "tasks_completed_pct": None if task_ratio is None else round(task_ratio * 100, 1),
            "tests_passing_pct": None if test_ratio is None else round(test_ratio * 100, 1),
            "vcs_activity_status": "active" if vcs_score is not None else "no_recent_data",
            "recent_commits_14d": signals["recent_commits"],
            "vcs_activity_score": vcs_score,
        },
        "fallback_notice": fallback_notice,
        "trend": trend,
        "open_risks": [
            {
                "id": str(risk["id"]),
                "title": risk["title"],
                "severity": risk["severity"],
                "rationale": risk["rationale"],
                "status": risk["status"],
            }
            for risk in risks
        ],
    }


@app.get("/api/v1/projects/{project_id}/health")
async def project_health(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer", "tester", "stakeholder")),
    ],
):
    await require_project_access(session, project_id, user)
    return await _health_report(session, project_id)


@app.patch("/api/v1/projects/{project_id}/risks/{risk_id}")
async def resolve_risk(
    project_id: UUID,
    risk_id: UUID,
    request: DecisionRequest,
    session: SessionDep,
    user: ManagerDep,
):
    await require_project_access(session, project_id, user)
    status_value = "dismissed" if request.status == "REJECT" else "mitigated"
    result = await session.execute(
        text(
            """
            UPDATE risks SET status = :status, reviewed_by = :user_id,
                resolution_notes = :rationale
            WHERE id = :risk_id AND project_id = :project_id
            RETURNING id, status
            """
        ),
        {
            "status": status_value,
            "user_id": user.id,
            "rationale": request.rationale,
            "risk_id": risk_id,
            "project_id": project_id,
        },
    )
    risk = result.mappings().first()
    if risk is None:
        raise HTTPException(status_code=404, detail="Risk not found.")
    if status_value == "dismissed":
        await session.execute(
            text(
                "DELETE FROM embeddings WHERE source_type = 'risk' "
                "AND source_id = :risk_id"
            ),
            {"risk_id": risk_id},
        )
    await record_audit(
        session, user, project_id, f"risk.{status_value}", "risk", risk_id,
        {"rationale": request.rationale}, actor_type="human",
        approval_status="approved" if status_value == "mitigated" else "rejected",
    )
    await session.commit()
    return {"id": str(risk["id"]), "status": risk["status"]}


@app.post("/api/v1/projects/{project_id}/simulate/commit", status_code=201)
async def simulate_commit(
    project_id: UUID,
    request: SimulatedCommit,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "developer"))],
):
    await require_project_access(session, project_id, user)
    task = await session.execute(
        text("SELECT id, status FROM tasks WHERE id = :id AND project_id = :project_id"),
        {"id": request.task_id, "project_id": project_id},
    )
    task_row = task.mappings().first()
    if task_row is None:
        raise HTTPException(status_code=404, detail="Task not found in this project.")
    commit_hash = __import__("secrets").token_hex(20)
    committed_at = datetime.now(timezone.utc)
    result = await session.execute(
        text(
            """
            INSERT INTO commits
                (project_id, task_id, repo_name, branch, commit_hash,
                 author_email, message, committed_at)
            VALUES
                (:project_id, :task_id, :repo_name, 'demo/evidence', :commit_hash,
                 :author_email, :message, :committed_at)
            RETURNING id
            """
        ),
        {
            "project_id": project_id,
            "task_id": request.task_id,
            "repo_name": request.repo_name,
            "commit_hash": commit_hash,
            "author_email": user.email,
            "message": request.message,
            "committed_at": committed_at,
        },
    )
    commit = result.mappings().one()
    if task_row["status"] == "todo":
        await session.execute(
            text("UPDATE tasks SET status = 'in_progress' WHERE id = :task_id"),
            {"task_id": request.task_id},
        )
    await session.commit()
    health = await _health_report(session, project_id)
    return {"id": str(commit["id"]), "task_id": str(request.task_id), "health": health}


@app.post("/api/v1/projects/{project_id}/simulate/test-run", status_code=201)
async def simulate_test(
    project_id: UUID,
    request: SimulatedTest,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "tester"))],
):
    await require_project_access(session, project_id, user)
    for entity_name, entity_id, table in (
        ("task_id", request.task_id, "tasks"),
        ("requirement_id", request.requirement_id, "requirements"),
    ):
        if entity_id:
            exists = await session.execute(
                text(f"SELECT id FROM {table} WHERE id = :id AND project_id = :project_id"),
                {"id": entity_id, "project_id": project_id},
            )
            if exists.first() is None:
                raise HTTPException(status_code=404, detail=f"{entity_name} is not in this project.")
    result = await session.execute(
        text(
            """
            INSERT INTO tests
                (project_id, task_id, requirement_id, code, title, status, last_executed_at)
            VALUES
                (:project_id, :task_id, :requirement_id, :code, :title, :status, NOW())
            ON CONFLICT (project_id, code) DO UPDATE
                SET task_id = EXCLUDED.task_id,
                    requirement_id = EXCLUDED.requirement_id,
                    title = EXCLUDED.title,
                    status = EXCLUDED.status,
                    last_executed_at = EXCLUDED.last_executed_at
            RETURNING id, code, status
            """
        ),
        {
            "project_id": project_id,
            "task_id": request.task_id,
            "requirement_id": request.requirement_id,
            "code": request.code,
            "title": request.title,
            "status": request.status.lower(),
        },
    )
    test = result.mappings().one()
    await session.commit()
    health = await _health_report(session, project_id)
    return {"id": str(test["id"]), "code": test["code"], "status": test["status"], "health": health}


@app.post("/api/v1/requirements/{requirement_id}/impact-analysis", status_code=201)
async def impact_analysis(
    requirement_id: UUID,
    request: ImpactRequest,
    session: SessionDep,
    user: ManagerDep,
):
    requirement_result = await session.execute(
        text(
            """
            SELECT r.*, p.company_id
            FROM requirements r JOIN projects p ON p.id = r.project_id
            WHERE r.id = :requirement_id AND p.company_id = :company_id
            """
        ),
        {"requirement_id": requirement_id, "company_id": user.company_id},
    )
    requirement = requirement_result.mappings().first()
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found.")
    project_id = requirement["project_id"]

    module_rows = await session.execute(
        text(
            """
            SELECT DISTINCT m.* FROM modules m
            LEFT JOIN tasks t ON t.module_id = m.id
            WHERE m.project_id = :project_id
              AND (m.id = :module_id OR t.requirement_id = :requirement_id)
            ORDER BY m.name
            """
        ),
        {
            "project_id": project_id,
            "module_id": requirement["module_id"],
            "requirement_id": requirement_id,
        },
    )
    modules = [dict(row) for row in module_rows.mappings().all()]
    module_ids = [row["id"] for row in modules]

    linked_tasks_result = await session.execute(
        text(
            """
            SELECT DISTINCT t.* FROM tasks t
            WHERE t.project_id = :project_id
              AND (t.requirement_id = :requirement_id
                   OR t.module_id = ANY(:module_ids))
            ORDER BY t.title
            """
        ),
        {
            "project_id": project_id,
            "requirement_id": requirement_id,
            "module_ids": module_ids,
        },
    )
    linked_tasks = [dict(row) for row in linked_tasks_result.mappings().all()]
    linked_task_ids = [row["id"] for row in linked_tasks]
    dependent_result = await session.execute(
        text(
            """
            SELECT DISTINCT t.* FROM tasks t
            JOIN dependencies d ON d.project_id = t.project_id
                AND d.entity_type = 'task' AND d.source_task_id = ANY(:task_ids)
                AND d.target_task_id = t.id
            WHERE t.project_id = :project_id
            """
        ),
        {"task_ids": linked_task_ids, "project_id": project_id},
    )
    dependent_tasks = [dict(row) for row in dependent_result.mappings().all()]
    task_map = {row["id"]: row for row in linked_tasks + dependent_tasks}
    tasks = list(task_map.values())
    task_ids = list(task_map)
    test_result = await session.execute(
        text(
            """
            SELECT * FROM tests
            WHERE project_id = :project_id
              AND (requirement_id = :requirement_id OR task_id = ANY(:task_ids))
            ORDER BY code
            """
        ),
        {
            "project_id": project_id,
            "requirement_id": requirement_id,
            "task_ids": task_ids,
        },
    )
    tests = [dict(row) for row in test_result.mappings().all()]
    exact_records = {
        "requirement": dict(requirement),
        "proposed_change": request.model_dump(mode="json"),
        "linked_modules": modules,
        "linked_tasks": linked_tasks,
        "dependent_tasks": dependent_tasks,
        "linked_tests": tests,
    }
    prompt = (
        "Proposed change and exact linked records follow as JSON. Only cite IDs "
        "present in these records.\n" + json.dumps(exact_records, default=str)
    )
    try:
        report = await generate_structured(
            prompt=prompt,
            system_instruction=(
                "You are a Software Architect performing Change Impact Analysis. "
                "Assess severity, schedule delay in days, summary, affected module/"
                "task/test IDs and actions, plus retesting. Never invent IDs."
            ),
            response_schema=ImpactAnalysis,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Impact analysis failed: {exc}") from exc

    valid_ids = {
        ("MODULE", str(row["id"])) for row in modules
    } | {
        ("TASK", str(row["id"])) for row in tasks
    } | {
        ("TEST", str(row["id"])) for row in tests
    }
    report.affected_items = [
        item for item in report.affected_items
        if (item.entity_type, item.entity_id) in valid_ids
    ]
    if request.client_request_id is not None:
        client_request = await session.execute(
            text(
                "SELECT id FROM client_requests "
                "WHERE id = :id AND project_id = :project_id"
            ),
            {"id": request.client_request_id, "project_id": project_id},
        )
        if client_request.first() is None:
            raise HTTPException(status_code=404, detail="Client request not found.")

    change_result = await session.execute(
        text(
            """
            INSERT INTO requirement_changes
                (project_id, requirement_id, client_request_id, proposed_by,
                 proposed_title, proposed_description, impact_report, status)
            VALUES
                (:project_id, :requirement_id, :client_request_id, :proposed_by,
                 :proposed_title, :proposed_description, CAST(:impact_report AS jsonb),
                 'pending_approval')
            RETURNING id, status
            """
        ),
        {
            "project_id": project_id,
            "requirement_id": requirement_id,
            "client_request_id": request.client_request_id,
            "proposed_by": user.id,
            "proposed_title": request.proposed_title,
            "proposed_description": request.proposed_description,
            "impact_report": report.model_dump_json(),
        },
    )
    change = change_result.mappings().one()
    await record_audit(
        session, user, project_id, "requirement_change.proposed",
        "requirement_change", change["id"], report.model_dump(mode="json"),
        actor_type="ai_assistant", approval_status="pending",
    )
    await session.commit()
    return {
        "id": str(change["id"]),
        "status": change["status"],
        "impact_report": report.model_dump(mode="json"),
    }


@app.post("/api/v1/projects/{project_id}/requirement-changes", status_code=201)
async def create_project_impact_analysis(
    project_id: UUID,
    request: ProjectImpactRequest,
    session: SessionDep,
    user: ManagerDep,
):
    await require_project_access(session, project_id, user)
    return await impact_analysis(
        request.requirement_id,
        ImpactRequest(
            proposed_description=request.proposed_description,
            proposed_title=request.proposed_title,
            client_request_id=request.client_request_id,
        ),
        session,
        user,
    )


@app.post("/api/v1/requirement-changes/{change_id}/decision")
async def decide_requirement_change(
    change_id: UUID,
    request: ChangeDecision,
    session: SessionDep,
    user: ManagerDep,
):
    change_result = await session.execute(
        text(
            """
            SELECT rc.*, p.company_id, r.title AS current_title,
                   r.description AS current_description, r.version AS current_version
            FROM requirement_changes rc
            JOIN projects p ON p.id = rc.project_id
            JOIN requirements r ON r.id = rc.requirement_id
            WHERE rc.id = :change_id AND p.company_id = :company_id
            """
        ),
        {"change_id": change_id, "company_id": user.company_id},
    )
    change = change_result.mappings().first()
    if change is None:
        raise HTTPException(status_code=404, detail="Requirement change not found.")
    if change["status"] != "pending_approval":
        raise HTTPException(status_code=409, detail="This change has already been reviewed.")
    decision = request.decision.lower()
    new_version = None
    if decision == "approve":
        new_version = change["current_version"] + 1
        await session.execute(
            text(
                """
                INSERT INTO requirement_versions
                    (requirement_id, version, title, description, changed_by, change_id)
                VALUES
                    (:requirement_id, :version, :title, :description, :changed_by, :change_id)
                """
            ),
            {
                "requirement_id": change["requirement_id"],
                "version": change["current_version"],
                "title": change["current_title"],
                "description": change["current_description"],
                "changed_by": user.id,
                "change_id": change_id,
            },
        )
        await session.execute(
            text(
                """
                UPDATE requirements
                SET title = COALESCE(:title, title),
                    description = :description,
                    version = :version,
                    approved_by = :approved_by,
                    approved_at = NOW()
                WHERE id = :requirement_id
                """
            ),
            {
                "title": change["proposed_title"],
                "description": change["proposed_description"],
                "version": new_version,
                "approved_by": user.id,
                "requirement_id": change["requirement_id"],
            },
        )
        await index_source(
            session,
            project_id=change["project_id"],
            source_type="requirement",
            source_id=change["requirement_id"],
            title=change["proposed_title"] or change["current_title"],
            content=change["proposed_description"],
        )
    await session.execute(
        text(
            """
            UPDATE requirement_changes
            SET status = :status, reviewed_by = :reviewed_by,
                review_rationale = :rationale, reviewed_at = NOW()
            WHERE id = :change_id
            """
        ),
        {
            "status": "approved" if decision == "approve" else "rejected",
            "reviewed_by": user.id,
            "rationale": request.rationale,
            "change_id": change_id,
        },
    )
    decision_status = "approved" if decision == "approve" else "rejected"
    await record_audit(
        session, user, change["project_id"],
        f"requirement_change.{decision_status}", "requirement_change", change_id,
        {"rationale": request.rationale}, actor_type="human",
        approval_status=decision_status,
    )
    await session.commit()
    return {
        "id": str(change_id),
        "status": "approved" if decision == "approve" else "rejected",
        "requirement_new_version": new_version,
    }


@app.post("/api/v1/projects/{project_id}/client-requests", status_code=201)
async def create_client_request(
    project_id: UUID,
    request: ClientRequestCreate,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "client"))],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            INSERT INTO client_requests
                (project_id, client_id, title, description, category, language, status)
            VALUES (:project_id, :client_id, :title, :description,
                    'change_request', :language, 'submitted')
            RETURNING id, status
            """
        ),
        {
            "project_id": project_id,
            "client_id": user.id,
            "title": request.title,
            "description": request.description,
            "language": request.language.lower(),
        },
    )
    item = result.mappings().one()
    indexing_warning = None
    try:
        await index_source(
            session,
            project_id=project_id,
            source_type="client_request",
            source_id=item["id"],
            title=request.title,
            content=request.description,
            allowed_roles=["admin", "pm", "client"],
        )
    except HTTPException as exc:
        indexing_warning = exc.detail
    await session.commit()
    return {
        "id": str(item["id"]),
        "status": item["status"],
        "title": request.title,
        "indexing_warning": indexing_warning,
    }


@app.get("/api/v1/projects/{project_id}/client-requests")
async def list_client_requests(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "client"))],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, client_id, title, description, category, status, created_at
            FROM client_requests
            WHERE project_id = :project_id
              AND (:role <> 'client' OR client_id = :user_id)
            ORDER BY created_at DESC
            """
        ),
        {"project_id": project_id, "role": user.role.lower(), "user_id": user.id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}/audit-logs")
async def project_audit_logs(
    project_id: UUID,
    session: SessionDep,
    user: ManagerDep,
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, actor_type, actor_id, action, entity_type, entity_id,
                   ai_suggested, approval_status, details, created_at
            FROM audit_logs
            WHERE project_id = :project_id AND company_id = :company_id
            ORDER BY created_at DESC
            LIMIT 500
            """
        ),
        {"project_id": project_id, "company_id": user.company_id},
    )
    return {"items": [dict(row) for row in result.mappings().all()]}


@app.post("/api/v1/projects/{project_id}/generate-sdlc", status_code=201)
async def generate_sdlc(
    project_id: UUID,
    request: LanguageRequest,
    session: SessionDep,
    user: ManagerDep,
):
    await require_project_access(session, project_id, user)
    project_result = await session.execute(
        text("SELECT name FROM projects WHERE id = :id"),
        {"id": project_id},
    )
    project = project_result.mappings().one()
    requirements_result = await session.execute(
        text(
            """
            SELECT code, title, description, priority FROM requirements
            WHERE project_id = :project_id AND status = 'approved'
            ORDER BY code
            """
        ),
        {"project_id": project_id},
    )
    requirements = [dict(row) for row in requirements_result.mappings().all()]
    content = (
        f"# {project['name']} — SDLC Baseline\n\n"
        f"## Scope\n\nGenerated from {len(requirements)} approved requirements.\n\n"
        "## Architecture\n\nThe system architecture is derived from the approved "
        "requirements and the project implementation plan.\n\n"
        "## Modules\n\n"
    )
    modules = await session.execute(
        text("SELECT name, description FROM modules WHERE project_id = :id ORDER BY name"),
        {"id": project_id},
    )
    content += "\n".join(
        f"- **{row['name']}**: {row['description'] or 'Description pending.'}"
        for row in modules.mappings().all()
    ) or "- Modules have not been planned yet."
    content += "\n\n## Milestones\n\n"
    milestones = await session.execute(
        text("SELECT name, target_date, status FROM milestones WHERE project_id = :id ORDER BY target_date"),
        {"id": project_id},
    )
    content += "\n".join(
        f"- {row['name']} — {row['status']} ({row['target_date'] or 'date not set'})"
        for row in milestones.mappings().all()
    ) or "- Milestones have not been planned yet."
    content += "\n\n## Requirements\n\n" + "\n".join(
        f"- **{item['code']} — {item['title']}** ({item['priority']}): {item['description']}"
        for item in requirements
    )
    content += "\n\n## Test Plan\n\nValidate each approved requirement with linked test cases; review failed and pending tests before release.\n"
    result = await session.execute(
        text(
            """
            INSERT INTO documents
                (project_id, created_by, title, doc_type, content, language, ai_generated)
            VALUES (:project_id, :created_by, :title, 'sdlc', :content, :language, TRUE)
            RETURNING id
            """
        ),
        {
            "project_id": project_id,
            "created_by": user.id,
            "title": f"{project['name']} SDLC Baseline",
            "content": content,
            "language": request.language.lower(),
        },
    )
    document = result.mappings().one()
    await index_source(
        session, project_id=project_id, source_type="document",
        source_id=document["id"], title=f"{project['name']} SDLC Baseline",
        content=content,
    )
    await session.commit()
    return {"document_id": str(document["id"]), "content": content}


async def _generate_project_report(
    project_id: UUID,
    request: ReportRequest,
    session: AsyncSession,
    user: CurrentUser,
    doc_type: str,
):
    await require_project_access(session, project_id, user)
    if user.role.lower() == "client" and request.audience != "CLIENT":
        raise HTTPException(status_code=403, detail="Clients may generate client-facing reports only.")
    health = await _health_report(session, project_id)
    tasks = await session.execute(
        text(
            "SELECT id, title, status, priority FROM tasks "
            "WHERE project_id = :project_id ORDER BY priority DESC, title"
        ),
        {"project_id": project_id},
    )
    risks = await session.execute(
        text(
            """
            SELECT title, rationale, severity FROM risks
            WHERE project_id = :project_id AND status IN ('open', 'mitigating')
            ORDER BY severity DESC
            """
        ),
        {"project_id": project_id},
    )
    role = user.role.lower()
    task_records = [dict(row) for row in tasks.mappings().all()]
    risk_records = [dict(row) for row in risks.mappings().all()]
    if role == "client" or request.audience == "CLIENT":
        risk_records = []
        task_records = [{key: value for key, value in task.items() if key != "id"} for task in task_records]
    health_metrics = dict(health)
    if role == "client" or request.audience == "CLIENT":
        health_metrics.pop("open_risks", None)
    payload = {
        "health": health_metrics,
        "tasks": task_records,
        "risks": risk_records,
        "audience": request.audience,
        "language": request.language or "English",
    }
    try:
        output = await generate_structured(
            prompt=json.dumps(payload, default=str),
            system_instruction=(
                "You are a Project Communications Assistant. Return a concise "
                "status report and exactly 6 slides with title, short bullets, "
                "and natural speaker notes. Only state metrics in the input. "
                "For CLIENT, use plain business language and exclude internal risks."
            ),
            response_schema=ReportOutput,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Report generation failed: {exc}") from exc
    if output.audience != request.audience:
        raise HTTPException(status_code=502, detail="Generated audience does not match request.")
    if len(output.slides) != 6:
        raise HTTPException(
            status_code=502,
            detail=f"Generated presentation must contain 6 slides; received {len(output.slides)}.",
        )
    content = normalize_markdown_newlines(output.status_report_markdown)
    metadata = {
        "slides": [slide.model_dump() for slide in output.slides],
        "audience": output.audience,
    }
    result = await session.execute(
        text(
            """
            INSERT INTO documents
                (project_id, created_by, title, doc_type, content, metadata,
                 language, ai_generated)
            VALUES (:project_id, :created_by, :title, :doc_type, :content,
                    CAST(:metadata AS jsonb), :language, TRUE)
            RETURNING id
            """
        ),
        {
            "project_id": project_id,
            "created_by": user.id,
            "title": f"{request.audience.title()} project {doc_type}",
            "doc_type": doc_type,
            "content": content,
            "metadata": json.dumps(metadata),
            "language": (request.language or "English").lower(),
        },
    )
    document = result.mappings().one()
    await index_source(
        session, project_id=project_id, source_type="document",
        source_id=document["id"], title=f"{request.audience.title()} project {doc_type}",
        content=content,
        allowed_roles=["admin", "pm", "developer", "tester", "client"]
        if request.audience == "CLIENT"
        else ["admin", "pm", "developer", "tester"],
    )
    await session.commit()
    return {
        "document_id": str(document["id"]),
        "audience": output.audience,
        "status_report_markdown": content,
        "slides": metadata["slides"],
    }


@app.post("/api/v1/projects/{project_id}/generate-report", status_code=201)
async def generate_report(
    project_id: UUID,
    request: ReportRequest,
    session: SessionDep,
    user: UserDep,
):
    return await _generate_project_report(project_id, request, session, user, "report")


@app.post("/api/v1/projects/{project_id}/generate-presentation", status_code=201)
async def generate_presentation(
    project_id: UUID,
    request: ReportRequest,
    session: SessionDep,
    user: UserDep,
):
    return await _generate_project_report(
        project_id, request, session, user, "presentation"
    )


@app.get("/api/v1/projects/{project_id}/documents")
async def list_project_documents(
    project_id: UUID,
    session: SessionDep,
    user: UserDep,
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, title, doc_type, content, metadata, language, created_at
            FROM documents
            WHERE project_id = :project_id
              AND (
                :role <> 'client'
                OR (doc_type IN ('report', 'presentation')
                    AND metadata->>'audience' = 'CLIENT')
              )
            ORDER BY created_at DESC
            """
        ),
        {"project_id": project_id, "role": user.role.lower()},
    )
    documents = [dict(row) for row in result.mappings().all()]
    for document in documents:
        if document["doc_type"] in {"report", "presentation"}:
            document["content"] = normalize_markdown_newlines(document["content"])
    return documents


@app.patch("/api/v1/documents/{document_id}")
async def update_document(
    document_id: UUID,
    request: DocumentUpdate,
    session: SessionDep,
    user: ManagerDep,
):
    result = await session.execute(
        text(
            """
            SELECT d.*, p.company_id
            FROM documents d JOIN projects p ON p.id = d.project_id
            WHERE d.id = :document_id AND p.company_id = :company_id
            """
        ),
        {"document_id": document_id, "company_id": user.company_id},
    )
    document = result.mappings().first()
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    await session.execute(
        text("UPDATE documents SET content = :content WHERE id = :document_id"),
        {"content": request.content, "document_id": document_id},
    )
    await index_source(
        session,
        project_id=document["project_id"],
        source_type="document",
        source_id=document_id,
        title=document["title"],
        content=request.content,
        allowed_roles=(
            ["admin", "pm", "developer", "tester", "client"]
            if document["metadata"].get("audience") == "CLIENT"
            else ["admin", "pm", "developer", "tester"]
        ),
    )
    await record_audit(
        session, user, document["project_id"], "document.updated",
        "document", document_id, actor_type="human",
    )
    await session.commit()
    return {"id": str(document_id), "updated": True}


@app.post("/api/v1/projects/{project_id}/decisions", status_code=201)
async def create_decision(
    project_id: UUID,
    request: DecisionCreate,
    session: SessionDep,
    user: ManagerDep,
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            INSERT INTO decisions
                (project_id, title, description, status, created_by)
            VALUES (:project_id, :title, :description, 'proposed', :created_by)
            RETURNING id, status
            """
        ),
        {
            "project_id": project_id,
            "title": request.title,
            "description": request.description,
            "created_by": user.id,
        },
    )
    decision = result.mappings().one()
    await index_source(
        session,
        project_id=project_id,
        source_type="decision",
        source_id=decision["id"],
        title=request.title,
        content=request.description,
    )
    await record_audit(
        session, user, project_id, "decision.proposed", "decision",
        decision["id"], actor_type="human", approval_status="pending",
    )
    await session.commit()
    return {"id": str(decision["id"]), "status": decision["status"]}


@app.patch("/api/v1/decisions/{decision_id}")
async def update_decision(
    decision_id: UUID,
    request: DecisionUpdate,
    session: SessionDep,
    user: ManagerDep,
):
    result = await session.execute(
        text(
            """
            SELECT d.*, p.company_id
            FROM decisions d JOIN projects p ON p.id = d.project_id
            WHERE d.id = :decision_id AND p.company_id = :company_id
            """
        ),
        {"decision_id": decision_id, "company_id": user.company_id},
    )
    decision = result.mappings().first()
    if decision is None:
        raise HTTPException(status_code=404, detail="Decision not found.")
    title = request.title or decision["title"]
    description = request.description or decision["description"]
    status_value = request.status.lower() if request.status else decision["status"]
    await session.execute(
        text(
            """
            UPDATE decisions SET title = :title, description = :description,
                status = :status WHERE id = :decision_id
            """
        ),
        {
            "title": title,
            "description": description,
            "status": status_value,
            "decision_id": decision_id,
        },
    )
    if status_value == "approved":
        await index_source(
            session, project_id=decision["project_id"], source_type="decision",
            source_id=decision_id, title=title, content=description,
        )
    else:
        await session.execute(
            text(
                "DELETE FROM embeddings WHERE source_type = 'decision' "
                "AND source_id = :decision_id"
            ),
            {"decision_id": decision_id},
        )
    await record_audit(
        session,
        user,
        decision["project_id"],
        f"decision.{status_value}",
        "decision",
        decision_id,
        actor_type="human",
        approval_status="approved" if status_value == "approved" else "rejected",
    )
    await session.commit()
    return {"id": str(decision_id), "status": status_value}


@app.get("/api/v1/projects/{project_id}/requirements")
async def list_requirements(
    project_id: UUID,
    session: SessionDep,
    user: UserDep,
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, module_id, code, title, description, category, priority,
                   status, version, created_at
            FROM requirements
            WHERE project_id = :project_id
              AND (:role <> 'client' OR status = 'approved')
            ORDER BY code
            """
        ),
        {"project_id": project_id, "role": user.role.lower()},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}/tasks")
async def list_tasks(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer", "tester")),
    ],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT t.id, t.module_id, t.requirement_id, t.title, t.description,
                   t.status, t.priority, t.due_date, t.estimated_hours,
                   COALESCE(jsonb_agg(jsonb_build_object(
                     'id', d.target_task_id, 'title', dependent.title
                   )) FILTER (WHERE d.id IS NOT NULL), '[]'::jsonb) AS dependents
            FROM tasks t
            LEFT JOIN dependencies d ON d.source_task_id = t.id
                AND d.entity_type = 'task' AND d.dependency_type = 'blocks'
            LEFT JOIN tasks dependent ON dependent.id = d.target_task_id
            WHERE t.project_id = :project_id
            GROUP BY t.id ORDER BY t.due_date NULLS LAST, t.title
            """
        ),
        {"project_id": project_id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}/client-summary")
async def client_project_summary(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "client"))],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT p.name, p.status,
                   count(DISTINCT t.id) AS tracked_items,
                   count(DISTINCT t.id) FILTER (WHERE t.status = 'done') AS completed_items,
                   count(DISTINCT m.id) AS milestones,
                   count(DISTINCT m.id) FILTER (WHERE m.status = 'completed')
                       AS completed_milestones
            FROM projects p
            LEFT JOIN tasks t ON t.project_id = p.id
            LEFT JOIN milestones m ON m.project_id = p.id
            WHERE p.id = :project_id
            GROUP BY p.id
            """
        ),
        {"project_id": project_id},
    )
    return dict(result.mappings().one())


@app.get("/api/v1/projects/{project_id}/modules")
async def list_modules(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer", "tester")),
    ],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text("SELECT * FROM modules WHERE project_id = :project_id ORDER BY name"),
        {"project_id": project_id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}/milestones")
async def list_milestones(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer", "tester")),
    ],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text("SELECT * FROM milestones WHERE project_id = :project_id ORDER BY target_date"),
        {"project_id": project_id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.get("/api/v1/projects/{project_id}/risks")
async def list_risks(
    project_id: UUID,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "developer", "tester"))],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            SELECT id, title, rationale, severity, probability, status,
                   affected_entities, created_at
            FROM risks WHERE project_id = :project_id
              AND status IN ('open', 'mitigating')
            ORDER BY severity DESC, created_at DESC
            """
        ),
        {"project_id": project_id},
    )
    return [dict(row) for row in result.mappings().all()]


@app.post("/api/v1/projects/{project_id}/requirements", status_code=201)
async def create_requirement(
    project_id: UUID,
    request: RequirementCreate,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "ba"))],
):
    await require_project_access(session, project_id, user)
    if request.module_id is not None:
        module = await session.execute(
            text(
                "SELECT id FROM modules WHERE id = :module_id "
                "AND project_id = :project_id"
            ),
            {"module_id": request.module_id, "project_id": project_id},
        )
        if module.first() is None:
            raise HTTPException(status_code=404, detail="Module not found in this project.")
    result = await session.execute(
        text(
            """
            INSERT INTO requirements
                (project_id, module_id, code, title, description, category,
                 priority, status, ai_generated)
            VALUES
                (:project_id, :module_id, :code, :title, :description,
                 :category, :priority, 'pending_review', FALSE)
            RETURNING id, status, version
            """
        ),
        {
            "project_id": project_id,
            "module_id": request.module_id,
            "code": request.code,
            "title": request.title,
            "description": request.description,
            "category": request.category.lower(),
            "priority": request.priority.lower(),
        },
    )
    requirement = result.mappings().one()
    await index_source(
        session,
        project_id=project_id,
        source_type="requirement",
        source_id=requirement["id"],
        title=request.title,
        content=request.description,
        allowed_roles=["admin", "pm", "developer", "tester"],
    )
    await record_audit(
        session,
        user,
        project_id,
        "requirement.created",
        "requirement",
        requirement["id"],
        {"code": request.code},
        actor_type="human",
    )
    await session.commit()
    return {"id": str(requirement["id"]), "status": requirement["status"], "version": requirement["version"]}


@app.post("/api/v1/projects/{project_id}/requirements/analyze", status_code=201)
async def analyze_requirements(
    project_id: UUID,
    request: RequirementAnalysisRequest,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "ba"))],
):
    await require_project_access(session, project_id, user)
    project_result = await session.execute(
        text(
            """
            SELECT name, raw_description FROM projects
            WHERE id = :project_id AND company_id = :company_id
            """
        ),
        {"project_id": project_id, "company_id": user.company_id},
    )
    project = project_result.mappings().one()
    existing_result = await session.execute(
        text("SELECT code FROM requirements WHERE project_id = :project_id"),
        {"project_id": project_id},
    )
    existing_codes = [row["code"] for row in existing_result.mappings().all()]
    prompt = json.dumps(
        {
            "project_name": project["name"],
            "project_description": project["raw_description"],
            "additional_context": request.additional_context,
            "existing_requirement_codes": existing_codes,
        }
    )
    try:
        output = await generate_structured(
            prompt=prompt,
            system_instruction=(
                "You are a Senior Business Analyst. Convert the project idea into "
                "clear, testable functional and non-functional requirements. Do not "
                "invent unrelated features. If ambiguous, use MEDIUM priority and "
                "add a short clarification note. Do not repeat existing codes."
            ),
            response_schema=RequirementAnalysisOutput,
        )
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=f"Requirement analysis failed: {exc}") from exc
    codes = [item.code.casefold() for item in output.requirements]
    if len(codes) != len(set(codes)) or any(
        item.code in existing_codes for item in output.requirements
    ):
        raise HTTPException(status_code=502, detail="Generated requirement codes must be unique.")
    created: list[dict[str, str]] = []
    for item in output.requirements:
        result = await session.execute(
            text(
                """
                INSERT INTO requirements
                    (project_id, code, title, description, category, priority,
                     status, ai_generated)
                VALUES
                    (:project_id, :code, :title, :description, :category, :priority,
                     'pending_review', TRUE)
                RETURNING id, status
                """
            ),
            {
                "project_id": project_id,
                "code": item.code,
                "title": item.title,
                "description": item.description,
                "category": item.category.lower(),
                "priority": item.priority.lower(),
            },
        )
        requirement = result.mappings().one()
        await index_source(
            session,
            project_id=project_id,
            source_type="requirement",
            source_id=requirement["id"],
            title=item.title,
            content=item.description,
            allowed_roles=["admin", "pm", "developer", "tester"],
        )
        created.append(
            {
                "id": str(requirement["id"]),
                "code": item.code,
                "title": item.title,
                "status": requirement["status"],
            }
        )
    await session.commit()
    return {
        "project_id": str(project_id),
        "project_summary": output.project_summary,
        "generated_count": len(created),
        "requirements": created,
    }


@app.patch("/api/v1/requirements/{requirement_id}/review")
async def review_requirement(
    requirement_id: UUID,
    request: RequirementReview,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "ba"))],
):
    result = await session.execute(
        text(
            """
            SELECT r.*, p.company_id
            FROM requirements r JOIN projects p ON p.id = r.project_id
            WHERE r.id = :requirement_id AND p.company_id = :company_id
            """
        ),
        {"requirement_id": requirement_id, "company_id": user.company_id},
    )
    requirement = result.mappings().first()
    if requirement is None:
        raise HTTPException(status_code=404, detail="Requirement not found.")
    status_value = request.status.lower()
    approved_at = datetime.now(timezone.utc) if status_value == "approved" else None
    await session.execute(
        text(
            """
            UPDATE requirements
            SET title = COALESCE(:title, title),
                priority = COALESCE(:priority, priority),
                status = :status,
                approved_by = CASE WHEN :status = 'approved' THEN :user_id
                                   ELSE approved_by END,
                approved_at = CASE WHEN :status = 'approved' THEN :approved_at
                                   ELSE approved_at END
            WHERE id = :requirement_id
            """
        ),
        {
            "title": request.title,
            "priority": request.priority.lower() if request.priority else None,
            "status": status_value,
            "user_id": user.id,
            "approved_at": approved_at,
            "requirement_id": requirement_id,
        },
    )
    if status_value == "approved":
        await index_source(
            session,
            project_id=requirement["project_id"],
            source_type="requirement",
            source_id=requirement_id,
            title=request.title or requirement["title"],
            content=requirement["description"],
        )
    await record_audit(
        session,
        user,
        requirement["project_id"],
        f"requirement.{status_value}",
        "requirement",
        requirement_id,
        {"status": status_value},
        actor_type="human",
        approval_status="approved" if status_value == "approved" else "rejected",
    )
    await session.commit()
    return {
        "id": str(requirement_id),
        "status": status_value,
        "version": requirement["version"],
        "approved_at": approved_at,
    }


@app.post("/api/v1/projects/{project_id}/modules", status_code=201)
async def create_module(
    project_id: UUID,
    request: ModuleCreate,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm"))],
):
    await require_project_access(session, project_id, user)
    result = await session.execute(
        text(
            """
            INSERT INTO modules (project_id, name, description, ai_generated)
            VALUES (:project_id, :name, :description, FALSE)
            RETURNING id
            """
        ),
        {"project_id": project_id, "name": request.name, "description": request.description},
    )
    module = result.mappings().one()
    await index_source(
        session,
        project_id=project_id,
        source_type="module",
        source_id=module["id"],
        title=request.name,
        content=request.description,
    )
    await record_audit(
        session, user, project_id, "module.created", "module", module["id"],
        actor_type="human",
    )
    await session.commit()
    return {"id": str(module["id"]), "name": request.name}


@app.post("/api/v1/projects/{project_id}/tasks", status_code=201)
async def create_task(
    project_id: UUID,
    request: TaskCreate,
    session: SessionDep,
    user: Annotated[CurrentUser, Depends(require_roles("admin", "pm", "developer"))],
):
    await require_project_access(session, project_id, user)
    module = await session.execute(
        text("SELECT id FROM modules WHERE id = :id AND project_id = :project_id"),
        {"id": request.module_id, "project_id": project_id},
    )
    if module.first() is None:
        raise HTTPException(status_code=404, detail="Module not found in this project.")
    if request.requirement_id is not None:
        requirement = await session.execute(
            text(
                "SELECT id FROM requirements WHERE id = :id "
                "AND project_id = :project_id"
            ),
            {"id": request.requirement_id, "project_id": project_id},
        )
        if requirement.first() is None:
            raise HTTPException(status_code=404, detail="Requirement not found in this project.")
    result = await session.execute(
        text(
            """
            INSERT INTO tasks
                (project_id, module_id, requirement_id, title, description,
                 priority, due_date, estimated_hours, assignee_id, ai_generated)
            VALUES
                (:project_id, :module_id, :requirement_id, :title, :description,
                 :priority, :due_date, :estimated_hours, :assignee_id, FALSE)
            RETURNING id, status
            """
        ),
        {
            "project_id": project_id,
            "module_id": request.module_id,
            "requirement_id": request.requirement_id,
            "title": request.title,
            "description": request.description,
            "priority": request.priority.lower(),
            "due_date": request.due_date.date() if request.due_date else None,
            "estimated_hours": request.estimated_hours,
            "assignee_id": user.id if user.role == "developer" else None,
        },
    )
    task = result.mappings().one()
    await index_source(
        session,
        project_id=project_id,
        source_type="task",
        source_id=task["id"],
        title=request.title,
        content=request.description,
    )
    await record_audit(
        session, user, project_id, "task.created", "task", task["id"],
        actor_type="human",
    )
    await session.commit()
    return {"id": str(task["id"]), "status": task["status"]}


@app.patch("/api/v1/tasks/{task_id}")
async def update_task(
    task_id: UUID,
    request: TaskUpdate,
    session: SessionDep,
    user: Annotated[
        CurrentUser,
        Depends(require_roles("admin", "pm", "developer")),
    ],
):
    result = await session.execute(
        text(
            """
            SELECT t.*, p.company_id
            FROM tasks t JOIN projects p ON p.id = t.project_id
            WHERE t.id = :task_id AND p.company_id = :company_id
            """
        ),
        {"task_id": task_id, "company_id": user.company_id},
    )
    task = result.mappings().first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if request.status in {"in_progress", "in_review", "done"}:
        blockers = await session.execute(
            text(
                """
                SELECT source.id, source.title, source.status
                FROM dependencies d
                JOIN tasks source ON source.id = d.source_task_id
                WHERE d.project_id = :project_id
                  AND d.entity_type = 'task'
                  AND d.dependency_type = 'blocks'
                  AND d.target_task_id = :task_id
                  AND source.status <> 'done'
                ORDER BY source.title
                """
            ),
            {"project_id": task["project_id"], "task_id": task_id},
        )
        blocked_by = [
            {
                "id": str(row["id"]),
                "title": row["title"],
                "status": row["status"],
            }
            for row in blockers.mappings().all()
        ]
        if blocked_by:
            raise HTTPException(
                status_code=409,
                detail={"message": "Task is blocked by incomplete dependencies.", "blocked_by": blocked_by},
            )
    await session.execute(
        text(
            """
            UPDATE tasks SET status = :status,
                completed_at = CASE WHEN CAST(:status AS varchar) = 'done'
                    THEN NOW() ELSE NULL END
            WHERE id = :task_id
            """
        ),
        {"status": request.status, "task_id": task_id},
    )
    await index_source(
        session,
        project_id=task["project_id"],
        source_type="task",
        source_id=task_id,
        title=task["title"],
        content=f"{task['title']}. {task['description'] or ''} Status: {request.status}.",
    )
    await record_audit(
        session, user, task["project_id"], "task.status_updated", "task",
        task_id, {"status": request.status}, actor_type="human",
    )
    await session.commit()
    return {"id": str(task_id), "status": request.status}
