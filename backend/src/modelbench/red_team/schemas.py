"""Red Team API request schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class RedTeamPackImportRequest(BaseModel):
    """Optional overrides when importing a scenario pack as a dataset."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    version_label: str | None = Field(default=None, max_length=32)
    change_summary: str | None = Field(default=None, max_length=255)
