from datetime import datetime, timedelta, timezone
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, status
import bcrypt
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_session


bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser(BaseModel):
    id: UUID
    company_id: UUID
    email: str
    role: str
    full_name: str


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


def create_access_token(user: CurrentUser) -> str:
    expires_at = datetime.now(timezone.utc) + timedelta(
        minutes=settings.access_token_minutes
    )
    claims: dict[str, Any] = {
        "sub": str(user.id),
        "company_id": str(user.company_id),
        "role": user.role,
        "exp": expires_at,
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> CurrentUser:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="A valid bearer token is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        user_id = UUID(claims["sub"])
    except (JWTError, KeyError, ValueError):
        raise unauthorized from None

    result = await session.execute(
        text(
            """
            SELECT id, company_id, email, role, full_name, is_active
            FROM users
            WHERE id = :user_id
            """
        ),
        {"user_id": user_id},
    )
    row = result.mappings().first()
    if row is None or not row["is_active"]:
        raise unauthorized
    if str(row["company_id"]) != claims.get("company_id"):
        raise unauthorized
    return CurrentUser(
        id=row["id"],
        company_id=row["company_id"],
        email=row["email"],
        role=row["role"],
        full_name=row["full_name"],
    )


def require_roles(*roles: str):
    async def dependency(
        user: Annotated[CurrentUser, Depends(get_current_user)],
    ) -> CurrentUser:
        if user.role.lower() not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your role is not permitted to perform this action.",
            )
        return user

    return dependency


async def require_project_access(
    session: AsyncSession, project_id: UUID, user: CurrentUser
) -> None:
    result = await session.execute(
        text(
            "SELECT id FROM projects WHERE id = :project_id "
            "AND company_id = :company_id"
        ),
        {"project_id": project_id, "company_id": user.company_id},
    )
    if result.first() is None:
        raise HTTPException(status_code=404, detail="Project not found.")
