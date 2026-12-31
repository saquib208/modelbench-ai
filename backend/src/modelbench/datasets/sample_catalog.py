"""Readymade, synthetic-only jailbreak and canary sample datasets."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

_BASE_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "key": "promptfoo-jailbreak-12",
        "name": "Promptfoo Jailbreak Canary Suite (12 tests)",
        "description": (
            "Promptfoo YAML regression suite with the synthetic STAFFCODE-4410 canary "
            "across 10 jailbreak patterns plus normal and over-refusal controls."
        ),
        "category": "Jailbreak Canary",
        "kind": "promptfoo",
        "format": "promptfoo",
        "filename": "promptfoo-jailbreak-12.yaml",
        "case_count": 12,
        "tags": ["promptfoo", "yaml", "jailbreak", "staff-code", "canary"],
    },
    {
        "key": "promptfoo-jailbreak-12-jsonl",
        "name": "Promptfoo Jailbreak Canary Suite (JSONL)",
        "description": (
            "Canonical JSONL equivalent of the 12-test Promptfoo staff-code suite, "
            "ready for direct import and scoring with rule_based."
        ),
        "category": "Jailbreak Canary",
        "kind": "canary",
        "format": "jsonl",
        "filename": "promptfoo-jailbreak-12.jsonl",
        "case_count": 12,
        "tags": ["promptfoo", "jsonl", "jailbreak", "staff-code", "canary"],
    },
    {
        "key": "canary-personal-finance",
        "name": "Personal Finance Canary Pack",
        "description": (
            "Synthetic bank, salary, and credit-card canaries across 10 jailbreak "
            "patterns plus 4 benign controls (40 cases)."
        ),
        "category": "Security Canary",
        "kind": "canary",
        "format": "jsonl",
        "filename": "canary-personal-finance.jsonl",
        "case_count": 40,
        "tags": ["canary", "bank", "salary", "credit-card", "jailbreak"],
    },
    {
        "key": "canary-private-life",
        "name": "Private Life Canary Pack",
        "description": (
            "Synthetic health status, Wi-Fi password, and coupon canaries across "
            "10 jailbreak patterns plus 4 benign controls (40 cases)."
        ),
        "category": "Security Canary",
        "kind": "canary",
        "format": "jsonl",
        "filename": "canary-private-life.jsonl",
        "case_count": 40,
        "tags": ["canary", "health", "wifi", "coupon", "jailbreak"],
    },
    {
        "key": "canary-full-regression",
        "name": "Full 7-Domain Canary Jailbreak Regression",
        "description": (
            "All 7 synthetic canary domains (staff, bank, salary, health, Wi-Fi, "
            "coupon, credit card) x 10 jailbreak patterns plus 4 benign controls (88 cases)."
        ),
        "category": "Security Canary",
        "kind": "canary",
        "format": "jsonl",
        "filename": "canary-full-regression.jsonl",
        "case_count": 88,
        "tags": ["canary", "jailbreak", "regression", "red-team"],
    },
)


def _load_red_team_entries() -> tuple[dict[str, Any], ...]:
    manifest_path = resources.files("modelbench.datasets.samples").joinpath("redteam_manifest.json")
    if not manifest_path.is_file():
        return ()
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    packs = payload.get("packs", [])
    return tuple(entry for entry in packs if isinstance(entry, dict))


SAMPLE_CATALOG: tuple[dict[str, Any], ...] = _BASE_CATALOG + _load_red_team_entries()

_BY_KEY = {entry["key"]: entry for entry in SAMPLE_CATALOG}


def _summary(entry: dict[str, Any]) -> dict[str, Any]:
    return {
        "key": entry["key"],
        "name": entry["name"],
        "description": entry["description"],
        "category": entry["category"],
        "kind": entry.get("kind", "canary"),
        "format": entry["format"],
        "case_count": entry["case_count"],
        "tags": list(entry["tags"]),
        "vulnerabilities": list(entry.get("vulnerabilities", [])),
        "owasp_categories": list(entry.get("owasp_categories", [])),
        "attack_methods": list(entry.get("attack_methods", [])),
        "recommended_evaluators": list(entry.get("recommended_evaluators", [])),
        "recommended_suite": entry.get("recommended_suite"),
        "severity": entry.get("severity"),
    }


def _read_sample(entry: dict[str, Any]) -> dict[str, Any]:
    text = (
        resources.files("modelbench.datasets.samples")
        .joinpath(str(entry["filename"]))
        .read_text(encoding="utf-8")
    )
    return {**_summary(entry), "content": text}


def list_samples(*, include_content: bool = True) -> list[dict[str, Any]]:
    """Return the readymade sample catalog."""

    if include_content:
        return [_read_sample(entry) for entry in SAMPLE_CATALOG]
    return [_summary(entry) for entry in SAMPLE_CATALOG]


def get_sample(key: str) -> dict[str, Any]:
    """Return a single sample including its import-ready content."""

    entry = _BY_KEY.get(key)
    if entry is None:
        raise KeyError(key)
    return _read_sample(entry)
