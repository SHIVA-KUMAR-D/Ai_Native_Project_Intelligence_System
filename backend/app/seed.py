import asyncio
from datetime import date
from uuid import UUID

from sqlalchemy import text

from app.auth import hash_password
from app.database import SessionLocal, engine
from app.services.rag_service import index_source


DEMO_USERS = (
    ("pm@example.com", "Project Manager", "pm", "PM-Demo-2026!"),
    ("developer@example.com", "Demo Developer", "developer", "Dev-Demo-2026!"),
    ("tester@example.com", "Demo Tester", "tester", "Test-Demo-2026!"),
    ("client@example.com", "Demo Client", "client", "Client-Demo-2026!"),
)


async def seed() -> None:
    async with SessionLocal() as session:
        company_result = await session.execute(
            text(
                """
                INSERT INTO companies (name, slug)
                VALUES ('Demo Project Intelligence', 'demo-project-intelligence')
                ON CONFLICT (slug) DO UPDATE SET name = EXCLUDED.name
                RETURNING id
                """
            )
        )
        company_id = company_result.scalar_one()
        users: dict[str, UUID] = {}
        for email, full_name, role, password in DEMO_USERS:
            result = await session.execute(
                text(
                    """
                    INSERT INTO users
                        (company_id, email, password_hash, full_name, role, is_active)
                    VALUES (:company_id, :email, :password_hash, :full_name, :role, TRUE)
                    ON CONFLICT (email) DO UPDATE
                        SET company_id = EXCLUDED.company_id,
                            password_hash = EXCLUDED.password_hash,
                            full_name = EXCLUDED.full_name,
                            role = EXCLUDED.role,
                            is_active = TRUE
                    RETURNING id
                    """
                ),
                {
                    "company_id": company_id,
                    "email": email,
                    "password_hash": hash_password(password),
                    "full_name": full_name,
                    "role": role,
                },
            )
            users[role] = result.scalar_one()

        project_result = await session.execute(
            text(
                "SELECT id FROM projects WHERE company_id = :company_id "
                "AND name = 'Project Intelligence Demo' ORDER BY created_at LIMIT 1"
            ),
            {"company_id": company_id},
        )
        project_id = project_result.scalar_one_or_none()
        if project_id is None:
            project_id = (
                await session.execute(
                    text(
                        """
                        INSERT INTO projects
                            (company_id, created_by, name, raw_description, status,
                             target_start_date, target_end_date)
                        VALUES
                            (:company_id, :created_by, 'Project Intelligence Demo',
                             'A project workspace demonstrating requirements, task planning, '
                             'test evidence, health monitoring, and role-aware assistance.',
                             'active', CURRENT_DATE - 30, CURRENT_DATE + 60)
                        RETURNING id
                        """
                    ),
                    {"company_id": company_id, "created_by": users["pm"]},
                )
            ).scalar_one()
        else:
            await session.execute(
                text(
                    "UPDATE projects SET created_by = :created_by, status = 'active' "
                    "WHERE id = :project_id"
                ),
                {"created_by": users["pm"], "project_id": project_id},
            )

        module_ids: dict[str, UUID] = {}
        for code, name, description in (
            ("MOD-REQ", "Requirements & Analysis", "Approved product requirements and traceability."),
            ("MOD-PLAN", "Planning & Delivery", "Milestones, delivery tasks, and dependencies."),
            ("MOD-EVIDENCE", "Quality & Evidence", "Test outcomes and version-control activity."),
        ):
            existing = await session.execute(
                text(
                    "SELECT id FROM modules WHERE project_id = :project_id "
                    "AND name = :name ORDER BY created_at LIMIT 1"
                ),
                {"project_id": project_id, "name": name},
            )
            module_id = existing.scalar_one_or_none()
            if module_id is None:
                result = await session.execute(
                text(
                    """
                    INSERT INTO modules (project_id, name, description, status, ai_generated)
                    VALUES (:project_id, :name, :description, 'in_progress', TRUE)
                    RETURNING id
                    """
                ),
                {"project_id": project_id, "name": name, "description": description},
            )
                module_id = result.scalar_one()
            module_ids[code] = module_id

        existing_milestone = await session.execute(
            text(
                "SELECT id FROM milestones WHERE project_id = :project_id "
                "AND name = 'Stage 3 Foundation' ORDER BY created_at LIMIT 1"
            ),
            {"project_id": project_id},
        )
        milestone_id = existing_milestone.scalar_one_or_none()
        if milestone_id is None:
            milestone_result = await session.execute(
                text(
                    """
                    INSERT INTO milestones
                        (project_id, name, description, target_date, status)
                    VALUES
                        (:project_id, 'Stage 3 Foundation',
                         'Role-aware AI and delivery evidence.', CURRENT_DATE + 14, 'in_progress')
                    RETURNING id
                    """
                ),
                {"project_id": project_id},
            )
            milestone_id = milestone_result.scalar_one()

        requirement_specs = (
            ("FR-01", "Project requirement tracking", "Approved requirements are versioned and linked to delivery work.", "MOD-REQ"),
            ("FR-02", "Dependency-aware planning", "Tasks expose blockers and their dependent work.", "MOD-PLAN"),
            ("FR-03", "Evidence-based quality", "Test runs are linked to requirements and tasks.", "MOD-EVIDENCE"),
        )
        requirement_ids: dict[str, UUID] = {}
        for code, title, description, module_code in requirement_specs:
            result = await session.execute(
                text(
                    """
                    INSERT INTO requirements
                        (project_id, module_id, code, title, description, category,
                         priority, status, version, ai_generated, approved_by, approved_at)
                    VALUES
                        (:project_id, :module_id, :code, :title, :description,
                         'functional', 'high', 'approved', 1, TRUE, :approved_by, NOW())
                    ON CONFLICT (project_id, code) DO UPDATE
                        SET module_id = EXCLUDED.module_id, title = EXCLUDED.title,
                            description = EXCLUDED.description, status = 'approved',
                            approved_by = EXCLUDED.approved_by,
                            approved_at = COALESCE(requirements.approved_at, NOW())
                    RETURNING id
                    """
                ),
                {
                    "project_id": project_id,
                    "module_id": module_ids[module_code],
                    "code": code,
                    "title": title,
                    "description": description,
                    "approved_by": users["pm"],
                },
            )
            requirement_ids[code] = result.scalar_one()

        task_specs = (
            ("TASK-OVERDUE", "Finalize requirement traceability", "in_progress", "MOD-REQ", "FR-01", date(2026, 12, 1), "high"),
            ("TASK-API", "Implement dependency-aware planning", "todo", "MOD-PLAN", "FR-02", date(2027, 1, 15), "high"),
            ("TASK-TESTS", "Validate evidence collection", "done", "MOD-EVIDENCE", "FR-03", date(2026, 12, 20), "medium"),
            ("TASK-REPORT", "Review project health report", "todo", "MOD-EVIDENCE", "FR-03", date(2027, 1, 20), "medium"),
        )
        task_ids: dict[str, UUID] = {}
        for code, title, status, module_code, requirement_code, due_date, priority in task_specs:
            existing_task = await session.execute(
                text(
                    "SELECT id FROM tasks WHERE project_id = :project_id "
                    "AND title = :title ORDER BY created_at LIMIT 1"
                ),
                {"project_id": project_id, "title": title},
            )
            task_id = existing_task.scalar_one_or_none()
            if task_id is None:
                result = await session.execute(
                    text(
                        """
                        INSERT INTO tasks
                            (project_id, module_id, milestone_id, requirement_id,
                             assignee_id, title, description, status, priority,
                             estimated_hours, due_date, ai_generated, completed_at)
                        VALUES
                            (:project_id, :module_id, :milestone_id, :requirement_id,
                             :assignee_id, :title, :description, :status, :priority,
                             4, :due_date, TRUE,
                             CASE WHEN CAST(:status AS varchar) = 'done'
                                 THEN NOW() ELSE NULL END)
                        RETURNING id
                        """
                    ),
                    {
                        "project_id": project_id,
                        "module_id": module_ids[module_code],
                        "milestone_id": milestone_id,
                        "requirement_id": requirement_ids[requirement_code],
                        "assignee_id": users["developer"] if status != "done" else users["tester"],
                        "title": title,
                        "description": f"Seeded demo task {code}.",
                        "status": status,
                        "priority": priority,
                        "due_date": due_date,
                    },
                )
                task_id = result.scalar_one()
            else:
                await session.execute(
                    text(
                        """
                        UPDATE tasks SET module_id = :module_id,
                            milestone_id = :milestone_id,
                            requirement_id = :requirement_id,
                            assignee_id = :assignee_id,
                            status = :status, priority = :priority,
                            due_date = :due_date,
                            completed_at = CASE WHEN CAST(:status AS varchar) = 'done'
                                THEN COALESCE(completed_at, NOW()) ELSE NULL END
                        WHERE id = :task_id
                        """
                    ),
                    {
                        "module_id": module_ids[module_code],
                        "milestone_id": milestone_id,
                        "requirement_id": requirement_ids[requirement_code],
                        "assignee_id": users["developer"] if status != "done" else users["tester"],
                        "status": status,
                        "priority": priority,
                        "due_date": due_date,
                        "task_id": task_id,
                    },
                )
            task_ids[code] = task_id

        for source, target in (
            ("TASK-OVERDUE", "TASK-API"),
            ("TASK-API", "TASK-REPORT"),
        ):
            await session.execute(
                text(
                    """
                    INSERT INTO dependencies
                        (project_id, entity_type, source_task_id, target_task_id,
                         dependency_type)
                    SELECT :project_id, 'task', :source, :target, 'blocks'
                    WHERE NOT EXISTS (
                        SELECT 1 FROM dependencies
                        WHERE project_id = :project_id AND entity_type = 'task'
                          AND source_task_id = :source AND target_task_id = :target
                    )
                    """
                ),
                {
                    "project_id": project_id,
                    "source": task_ids[source],
                    "target": task_ids[target],
                },
            )

        for code, title, status, task_code, requirement_code in (
            ("TC-01", "Approved requirement traceability", "passed", "TASK-TESTS", "FR-01"),
            ("TC-02", "Failed test risk signal", "failed", "TASK-TESTS", "FR-03"),
        ):
            await session.execute(
                text(
                    """
                    INSERT INTO tests
                        (project_id, requirement_id, task_id, code, title, status, last_executed_at)
                    VALUES (:project_id, :requirement_id, :task_id, :code, :title,
                            :status, NOW() - INTERVAL '1 day')
                    ON CONFLICT (project_id, code) DO UPDATE
                        SET requirement_id = EXCLUDED.requirement_id,
                            task_id = EXCLUDED.task_id, title = EXCLUDED.title,
                            status = EXCLUDED.status,
                            last_executed_at = EXCLUDED.last_executed_at
                    """
                ),
                {
                    "project_id": project_id,
                    "requirement_id": requirement_ids[requirement_code],
                    "task_id": task_ids[task_code],
                    "code": code,
                    "title": title,
                    "status": status,
                },
            )

        await session.execute(
            text(
                """
                INSERT INTO commits
                    (project_id, task_id, repo_name, branch, commit_hash,
                     author_email, message, committed_at)
                VALUES
                    (:project_id, :task_id, 'project-intelligence-demo',
                     'main', :commit_hash, :author_email,
                     'Seed demo evidence for requirement traceability', NOW() - INTERVAL '2 days')
                ON CONFLICT (project_id, commit_hash) DO NOTHING
                """
            ),
            {
                "project_id": project_id,
                "task_id": task_ids["TASK-TESTS"],
                "commit_hash": "demo" + project_id.hex[:36],
                "author_email": DEMO_USERS[1][0],
            },
        )

        existing_request = await session.execute(
            text(
                "SELECT id FROM client_requests WHERE project_id = :project_id "
                "AND title = 'Add a weekly progress digest' "
                "ORDER BY created_at LIMIT 1"
            ),
            {"project_id": project_id},
        )
        client_request_id = existing_request.scalar_one_or_none()
        if client_request_id is None:
            client_request_result = await session.execute(
                text(
                    """
                    INSERT INTO client_requests
                        (project_id, client_id, title, description, category, language, status)
                    VALUES
                        (:project_id, :client_id, 'Add a weekly progress digest',
                         'Please provide a short weekly summary of completed work and upcoming milestones.',
                         'change_request', 'en', 'submitted')
                    RETURNING id
                    """
                ),
                {"project_id": project_id, "client_id": users["client"]},
            )
            client_request_id = client_request_result.scalar_one()
        else:
            await session.execute(
                text(
                    "UPDATE client_requests SET client_id = :client_id, "
                    "status = 'submitted' WHERE id = :id"
                ),
                {"client_id": users["client"], "id": client_request_id},
            )
        await session.commit()

        for code, title, description, module_code in requirement_specs:
            await index_source(
                session,
                project_id=project_id,
                source_type="requirement",
                source_id=requirement_ids[code],
                title=title,
                content=description,
            )
        for code, title, status, module_code, requirement_code, due_date, priority in task_specs:
            await index_source(
                session,
                project_id=project_id,
                source_type="task",
                source_id=task_ids[code],
                title=title,
                content=f"{title}. Status: {status}. Priority: {priority}. Due: {due_date}.",
            )
        for module_code, module_id in module_ids.items():
            await index_source(
                session,
                project_id=project_id,
                source_type="module",
                source_id=module_id,
                title=module_code,
                content=module_code.replace("-", " ").title(),
            )
        await index_source(
            session,
            project_id=project_id,
            source_type="client_request",
            source_id=client_request_id,
            title="Add a weekly progress digest",
            content="Please provide a short weekly summary of completed work and upcoming milestones.",
            allowed_roles=["admin", "pm", "client"],
        )
        await session.commit()
        print(f"Seeded demo project {project_id}.")


async def main() -> None:
    try:
        await seed()
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
