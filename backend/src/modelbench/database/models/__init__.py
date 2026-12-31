"""ORM model package: importing it registers every table on ``Base.metadata``."""

from modelbench.database.base import Base
from modelbench.database.models.access_requests import AccessRequest, PasswordResetToken
from modelbench.database.models.auth import User, UserSession
from modelbench.database.models.datasets import Dataset, DatasetVersion, TestCase
from modelbench.database.models.evaluations import Evaluation, EvaluatorConfig
from modelbench.database.models.executions import Execution, Experiment, ExperimentTarget
from modelbench.database.models.integrations import ApplicationIntegration, TraceRecord
from modelbench.database.models.registry import ModelRecord
from modelbench.database.models.review import (
    HumanReview,
    ReleaseGate,
    Report,
    SecurityFinding,
)
from modelbench.database.models.suites import TestSuite, TestSuiteVersion
from modelbench.database.models.workspace import (
    ApiKey,
    AuditLog,
    WorkflowEvent,
    WorkflowRun,
    WorkspaceSetting,
)

__all__ = [
    "AccessRequest",
    "ApiKey",
    "ApplicationIntegration",
    "AuditLog",
    "Base",
    "Dataset",
    "DatasetVersion",
    "Evaluation",
    "EvaluatorConfig",
    "Execution",
    "Experiment",
    "ExperimentTarget",
    "HumanReview",
    "ModelRecord",
    "PasswordResetToken",
    "ReleaseGate",
    "Report",
    "SecurityFinding",
    "TestCase",
    "TestSuite",
    "TestSuiteVersion",
    "TraceRecord",
    "User",
    "UserSession",
    "WorkflowEvent",
    "WorkflowRun",
    "WorkspaceSetting",
]
