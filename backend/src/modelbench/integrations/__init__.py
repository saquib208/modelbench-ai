"""External application integration domain package."""

from .adapters import IntegrationError, build_application_adapter

__all__ = ["IntegrationError", "build_application_adapter"]
