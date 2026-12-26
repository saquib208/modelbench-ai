"""Shared FastAPI dependencies."""

from typing import Annotated

from fastapi import Depends, Request

from modelbench.config import Settings
from modelbench.database.connection import Database


def get_app_settings(request: Request) -> Settings:
    """Return the settings instance bound to the running application."""

    settings: Settings = request.app.state.settings
    return settings


def get_database(request: Request) -> Database:
    """Return the database handle bound to the running application."""

    database: Database = request.app.state.database
    return database


SettingsDependency = Annotated[Settings, Depends(get_app_settings)]
DatabaseDependency = Annotated[Database, Depends(get_database)]
