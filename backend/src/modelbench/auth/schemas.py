"""Authentication and user management request schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    """Email and password login payload."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)


class SetupRequest(BaseModel):
    """First-run admin creation payload."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=1, max_length=1024)


class PasswordChangeRequest(BaseModel):
    """Self-service password change payload."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(min_length=1, max_length=1024)
    new_password: str = Field(min_length=1, max_length=1024)


class UserCreateRequest(BaseModel):
    """Admin user creation payload."""

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=160)
    role: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=1024)


class UserUpdateRequest(BaseModel):
    """Partial user update payload."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    role: str | None = Field(default=None, min_length=1, max_length=32)
    is_active: bool | None = None


class ResetPasswordRequest(BaseModel):
    """Admin password reset payload."""

    model_config = ConfigDict(extra="forbid")

    new_password: str = Field(min_length=1, max_length=1024)
