"""Access-request and password-setup request schemas."""

from __future__ import annotations

import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

from modelbench.core.rbac import ROLE_PERMISSIONS

ALLOWED_REQUEST_ROLES = frozenset(ROLE_PERMISSIONS)
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _required_text(value: object, *, field: str) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be text.")
    text = value.strip()
    if not text:
        raise ValueError(f"{field} is required.")
    return text


class AccessRequestSubmitRequest(BaseModel):
    """Public account-request form payload."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    email: str = Field(min_length=3, max_length=320)
    company: str = Field(min_length=1, max_length=200)
    role_requested: str = Field(min_length=1, max_length=32)
    phone: str = Field(min_length=1, max_length=50)
    message: str = Field(min_length=1, max_length=5000)
    website: str = Field(default="", max_length=200)

    @field_validator("name", "company", "phone", "message", mode="before")
    @classmethod
    def strip_required_fields(cls, value: object) -> str:
        return _required_text(value, field="field")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Enter a valid email address.")
        email = value.strip().lower()
        if not _EMAIL_PATTERN.match(email):
            raise ValueError("Enter a valid email address.")
        return email

    @field_validator("role_requested", mode="before")
    @classmethod
    def normalize_role(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Choose a valid role.")
        role = value.strip().lower()
        if role not in ALLOWED_REQUEST_ROLES:
            raise ValueError("Choose a valid role.")
        return role


class AccessRequestUpdateRequest(BaseModel):
    """Admin review payload for rejecting or annotating a request."""

    model_config = ConfigDict(extra="forbid")

    status: str | None = Field(default=None, min_length=1, max_length=20)
    admin_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("status")
    @classmethod
    def normalize_status(cls, value: str | None) -> str | None:
        return value.strip().lower() if value is not None else None


class AccessRequestApproveRequest(BaseModel):
    """Optional overrides when approving an access request."""

    model_config = ConfigDict(extra="forbid")

    role: str | None = Field(default=None, min_length=1, max_length=32)
    admin_notes: str | None = Field(default=None, max_length=2000)

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str | None) -> str | None:
        if value is None:
            return None
        role = value.strip().lower()
        if role not in ALLOWED_REQUEST_ROLES:
            raise ValueError("Choose a valid role.")
        return role


class PasswordSetupRequest(BaseModel):
    """Set a password from a one-time password-setting link."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=512)
    new_password: str = Field(min_length=1, max_length=1024)
