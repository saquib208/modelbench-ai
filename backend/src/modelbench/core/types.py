"""Shared typing helpers."""

from __future__ import annotations

from typing import Any

# Arbitrary JSON-compatible data. Using an alias keeps strict linters from
# flagging every payload helper that legitimately accepts dynamic JSON.
JsonValue = Any

__all__ = ["JsonValue"]
