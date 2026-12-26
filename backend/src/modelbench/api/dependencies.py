"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, Request

from modelbench.config import Settings


def get_app_settings(request: Request) -> Settings:
    """Return the settings instance bound to the running application."""

    settings: Settings = request.app.state.settings
    return settings


SettingsDependency = Annotated[Settings, Depends(get_app_settings)]
