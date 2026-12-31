"""Cost estimation helpers.

Costs are always estimates derived from provider-reported token usage and
explicitly configured pricing. Missing usage or missing pricing yields ``None``
rather than a fabricated number.
"""

from __future__ import annotations

from typing import Any


def resolve_pricing(
    pricing: dict[str, Any] | None,
    *,
    target_id: str | None = None,
    label: str | None = None,
) -> dict[str, float] | None:
    """Resolve per-million input/output rates for a target."""

    if not isinstance(pricing, dict) or not pricing:
        return None
    candidates: list[Any] = []
    by_target = pricing.get("by_target")
    if isinstance(by_target, dict):
        for key in (target_id, label):
            if key and key in by_target:
                candidates.append(by_target[key])
    if isinstance(pricing.get("models"), dict):
        for key in (target_id, label):
            if key and key in pricing["models"]:
                candidates.append(pricing["models"][key])
    candidates.append(pricing.get("default", pricing))
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        input_rate = candidate.get("input_per_million")
        output_rate = candidate.get("output_per_million")
        if isinstance(input_rate, (int, float)) and isinstance(output_rate, (int, float)):
            return {
                "input_per_million": float(input_rate),
                "output_per_million": float(output_rate),
            }
    return None


def estimate_cost_usd(
    usage: dict[str, Any] | None,
    pricing: dict[str, float] | None,
) -> float | None:
    """Estimate cost from token usage, returning ``None`` when data is incomplete."""

    if not isinstance(usage, dict) or pricing is None:
        return None
    input_tokens = usage.get("input_tokens")
    output_tokens = usage.get("output_tokens")
    if not isinstance(input_tokens, int) or not isinstance(output_tokens, int):
        return None
    cost = (input_tokens / 1_000_000) * pricing["input_per_million"] + (
        output_tokens / 1_000_000
    ) * pricing["output_per_million"]
    return round(max(0.0, cost), 8)
