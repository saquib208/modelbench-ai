"""Evaluator registry and service package."""

from .registry import BUILTIN_EVALUATORS, evaluate_definition, get_definition

__all__ = ["BUILTIN_EVALUATORS", "evaluate_definition", "get_definition"]
