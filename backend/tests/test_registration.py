import pytest
from pydantic import ValidationError

from app.schemas import RegistrationInviteCreate, RegistrationRequest


def test_pm_registration_requires_workspace_and_first_project() -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(
            full_name="Project Manager",
            email="PM@Example.com",
            password="very-secure-password",
            role="pm",
        )

    request = RegistrationRequest(
        full_name="Project Manager",
        email=" PM@Example.com ",
        password="very-secure-password",
        role="pm",
        company_name="Example Workspace",
        project_name="First Project",
        project_description="A project workspace for the new team.",
    )
    assert request.email == "pm@example.com"


def test_pm_registration_rejects_blank_workspace_fields() -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(
            full_name="Project Manager",
            email="pm@example.com",
            password="very-secure-password",
            role="pm",
            company_name="  ",
            project_name="First Project",
            project_description="A project workspace for the new team.",
        )


@pytest.mark.parametrize("role", ["developer", "tester", "client"])
def test_team_registration_requires_a_role_specific_invite(role: str) -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(
            full_name="Team Member",
            email="member@example.com",
            password="very-secure-password",
            role=role,
        )


def test_developer_registration_requires_specialization_and_invite() -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(
            full_name="Developer",
            email="developer@example.com",
            password="very-secure-password",
            role="developer",
            invite_code="a" * 32,
        )


def test_admin_cannot_self_register_and_bcrypt_byte_limit_is_enforced() -> None:
    base = {
        "full_name": "New User",
        "email": "new@example.com",
        "password": "very-secure-password",
    }
    with pytest.raises(ValidationError):
        RegistrationRequest(**base, role="admin")
    with pytest.raises(ValidationError):
        RegistrationRequest(**{**base, "role": "pm", "password": "é" * 37})


def test_invite_role_and_email_are_normalized_and_limited() -> None:
    invite = RegistrationInviteCreate(
        role="tester",
        email=" Tester@Example.com ",
        expires_in_days=14,
    )
    assert invite.email == "tester@example.com"
    with pytest.raises(ValidationError):
        RegistrationInviteCreate(role="admin")
