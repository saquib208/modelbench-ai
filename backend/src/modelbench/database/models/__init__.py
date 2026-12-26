"""ORM model package: importing it registers every table on ``Base.metadata``."""

from modelbench.database.base import Base
from modelbench.database.models.datasets import Dataset, DatasetVersion, TestCase
from modelbench.database.models.executions import Execution, Experiment, ExperimentTarget
from modelbench.database.models.registry import ModelRecord

__all__ = [
    "Base",
    "Dataset",
    "DatasetVersion",
    "Execution",
    "Experiment",
    "ExperimentTarget",
    "ModelRecord",
    "TestCase",
]
