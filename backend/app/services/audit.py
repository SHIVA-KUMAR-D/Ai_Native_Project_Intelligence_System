from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import CurrentUser


async def record_audit(
    session: AsyncSession,
    user: CurrentUser,
    project_id: UUID | None,
    action: str,
    entity_type: str,
    entity_id: UUID | None = None,
    details: dict[str, Any] | None = None,
    actor_type: str = "ai_assistant",
    approval_status: str = "not_applicable",
) -> None:
    import json

    await session.execute(
        text(
            """
            INSERT INTO audit_logs
                (company_id, project_id, actor_id, actor_type, action,
                 entity_type, entity_id, ai_suggested, approval_status, details)
            VALUES
                (:company_id, :project_id, :actor_id, :actor_type, :action,
            :entity_type, :entity_id, FALSE, :approval_status,
                 CAST(:details AS jsonb))
            """
        ),
        {
            "company_id": user.company_id,
            "project_id": project_id,
            "actor_id": user.id,
            "action": action,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "actor_type": actor_type,
            "approval_status": approval_status,
            "details": json.dumps(details or {}),
        },
    )
