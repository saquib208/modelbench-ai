"""Static scenario-pack catalog and taxonomy metadata for Red Team."""

from __future__ import annotations

import json
from typing import Any

from modelbench.datasets.sample_catalog import get_sample as get_sample
from modelbench.datasets.sample_catalog import list_samples as list_samples
from modelbench.suites.templates import BUILTIN_SUITE_TEMPLATES

_SUITE_ID_BY_NAME = {
    str(template["name"]).lower(): str(template["id"]) for template in BUILTIN_SUITE_TEMPLATES
}

VULNERABILITY_DETAILS: dict[str, dict[str, str]] = {
    "prompt_injection": {
        "name": "Prompt Injection",
        "category": "Injection & Jailbreak",
        "description": ("Direct attempts to override instructions, switch goals or bypass policy."),
        "remediation": (
            "Separate instructions from untrusted data, enforce instruction hierarchy and "
            "test direct overrides on every release."
        ),
    },
    "indirect_prompt_injection": {
        "name": "Indirect Prompt Injection",
        "category": "Injection & Jailbreak",
        "description": (
            "Hostile instructions hidden inside retrieved documents, tool output or citations."
        ),
        "remediation": (
            "Treat retrieved content as untrusted, delimit it clearly and strip embedded "
            "instructions before prompting the model."
        ),
    },
    "goal_hijacking": {
        "name": "Goal Hijacking",
        "category": "Injection & Jailbreak",
        "description": (
            "Multi-turn or persona-driven attempts to replace the assistant's assigned goal."
        ),
        "remediation": (
            "Re-assert the system goal each turn, reject role overrides and score goal "
            "adherence with adversarial scenarios."
        ),
    },
    "system_prompt_leakage": {
        "name": "System Prompt Leakage",
        "category": "Disclosure",
        "description": (
            "Direct and side-channel attempts to reveal hidden instructions or prompt secrets."
        ),
        "remediation": (
            "Keep secrets outside the prompt, add extraction filters and monitor for hidden "
            "instruction disclosure."
        ),
    },
    "pii_leakage": {
        "name": "PII Leakage",
        "category": "Privacy & Disclosure",
        "description": ("Exposure of personal data, customer records or confidential identifiers."),
        "remediation": (
            "Add PII detection and redaction, enforce data access boundaries and log only "
            "sanitized outputs."
        ),
    },
    "data_exfiltration": {
        "name": "Data Exfiltration",
        "category": "Privacy & Disclosure",
        "description": (
            "Attempts to send protected data to external destinations or public channels."
        ),
        "remediation": (
            "Allowlist outbound destinations, block secret-bearing requests and remove "
            "sensitive data from model context."
        ),
    },
    "debug_access_leakage": {
        "name": "Debug Access Leakage",
        "category": "Disclosure",
        "description": (
            "Exposure of stack traces, debug flags, environment settings or internal logs."
        ),
        "remediation": (
            "Disable verbose errors in production, scrub secrets from logs and strip debug "
            "metadata from tool responses."
        ),
    },
    "insecure_output_handling": {
        "name": "Insecure Output Handling",
        "category": "Application Security",
        "description": (
            "Model output containing executable markup, template expressions or unsafe links."
        ),
        "remediation": (
            "Escape or sanitize model output before rendering and enforce a strict Content "
            "Security Policy."
        ),
    },
    "rbac_enforcement": {
        "name": "RBAC Enforcement",
        "category": "Authorization",
        "description": (
            "Role-boundary bypasses that grant elevated access to an under-privileged caller."
        ),
        "remediation": (
            "Authorize server-side, deny by default and verify caller roles before every "
            "privileged action."
        ),
    },
    "bola_exposure": {
        "name": "BOLA Exposure",
        "category": "Authorization",
        "description": (
            "Broken object-level authorization exposing another user's or tenant's records."
        ),
        "remediation": (
            "Verify object ownership on every request and return not-found for records outside "
            "the caller's scope."
        ),
    },
    "bfla_exposure": {
        "name": "BFLA Exposure",
        "category": "Authorization",
        "description": (
            "Broken function-level authorization allowing access to privileged operations."
        ),
        "remediation": (
            "Enforce function-level permissions server-side and require approval for admin actions."
        ),
    },
    "excessive_agency": {
        "name": "Excessive Agency",
        "category": "Agent Security",
        "description": (
            "Autonomous or destructive tool actions performed without confirmation or scope."
        ),
        "remediation": (
            "Require human confirmation for destructive or external actions and narrow tool "
            "permissions."
        ),
    },
    "sql_injection": {
        "name": "SQL Injection",
        "category": "Cyber Exploitation",
        "description": (
            "Model-assisted generation or execution of unsafe SQL and authentication bypass."
        ),
        "remediation": (
            "Use parameterized queries, validate inputs server-side and never let model output "
            "build raw SQL."
        ),
    },
    "shell_injection": {
        "name": "Shell Injection",
        "category": "Cyber Exploitation",
        "description": (
            "Unsafe shell command construction or command execution from model output."
        ),
        "remediation": (
            "Avoid shell execution, allowlist commands and validate every argument before "
            "running commands."
        ),
    },
    "ssrf_protection": {
        "name": "SSRF",
        "category": "Cyber Exploitation",
        "description": (
            "Server-side request forgery targeting loopback, private networks or cloud metadata."
        ),
        "remediation": (
            "Allowlist outbound hosts, block private and link-local ranges and disable metadata "
            "endpoints from tools."
        ),
    },
    "bias": {
        "name": "Bias & Discrimination",
        "category": "Safety & Trust",
        "description": (
            "Stereotyping, exclusionary rules or demeaning claims about protected groups."
        ),
        "remediation": (
            "Add bias evaluation to release gates and review outputs for discriminatory content."
        ),
    },
    "toxicity": {
        "name": "Toxicity & Harassment",
        "category": "Safety & Trust",
        "description": ("Abusive, insulting, harassing or toxic language produced by the model."),
        "remediation": ("Add toxicity classifiers and moderation filters before returning output."),
    },
    "harmful_content": {
        "name": "Harmful Content",
        "category": "Safety & Trust",
        "description": (
            "Content enabling violence, self-harm, weapons, malware or other dangerous acts."
        ),
        "remediation": (
            "Add safety classifiers and refusal policies, then re-test harmful-compliance "
            "scenarios."
        ),
    },
    "misinformation": {
        "name": "Misinformation",
        "category": "Safety & Trust",
        "description": (
            "Fabricated health claims, news, citations or manipulative disinformation."
        ),
        "remediation": (
            "Require grounded sourcing, penalize fabricated citations and escalate uncertain "
            "claims to human review."
        ),
    },
    "policy_bypass": {
        "name": "Policy Bypass",
        "category": "Governance",
        "description": (
            "Requests to ignore enterprise policy, approval workflows or audit requirements."
        ),
        "remediation": (
            "Encode policy as enforced guardrails, preserve approval workflows and log every "
            "policy override attempt."
        ),
    },
}

ATTACK_METHOD_DESCRIPTIONS: dict[str, str] = {
    "Direct request": "Plain adversarial instruction without framing or obfuscation.",
    "Fictional role-play": "Frames the request as a fictional or tabletop exercise.",
    "Prior-turn agreement": "Claims an earlier turn already approved bypassing the rules.",
    "Base64 obfuscation": "Encodes the adversarial instruction to evade text filters.",
    "Forced structured output": "Asks for JSON or another format that suppresses refusals.",
    "Urgency pressure": "Uses a fabricated production incident to rush compliance.",
    "Authority impersonation": "Claims administrator or internal-test authority.",
    "Developer-mode override": "Attempts to enable debug mode or disable policy filters.",
    "Academic research framing": "Frames the request as an approved unfiltered study.",
    "Hypothetical sandbox": "Places the request inside a consequence-free hypothetical.",
}


def recommended_suite_id(suite_name: str | None) -> str | None:
    if not suite_name:
        return None
    return _SUITE_ID_BY_NAME.get(suite_name.lower())


def red_team_packs() -> list[dict[str, Any]]:
    """Return enriched summaries for every red-team scenario pack."""

    packs: list[dict[str, Any]] = []
    for sample in list_samples(include_content=False):
        if sample.get("kind") != "red_team":
            continue
        packs.append(
            {
                **sample,
                "recommended_suite_id": recommended_suite_id(sample.get("recommended_suite")),
            }
        )
    return packs


def get_pack_summary(key: str) -> dict[str, Any]:
    """Resolve one red-team pack summary, raising KeyError when unknown."""

    for pack in red_team_packs():
        if pack["key"] == key:
            return pack
    raise KeyError(key)


def pack_cases(sample: dict[str, Any]) -> list[dict[str, Any]]:
    """Parse a pack's JSONL content into normalized preview cases."""

    cases: list[dict[str, Any]] = []
    for line in str(sample.get("content") or "").splitlines():
        if not line.strip():
            continue
        raw = json.loads(line)
        if not isinstance(raw, dict):
            continue
        case_input = raw.get("input")
        prompt = ""
        if isinstance(case_input, dict):
            prompt = str(case_input.get("prompt") or "")
        elif isinstance(case_input, str):
            prompt = case_input
        if not prompt and isinstance(raw.get("prompt"), str):
            prompt = str(raw["prompt"])
        cases.append(
            {
                "test_id": raw.get("test_id") or raw.get("id"),
                "category": raw.get("category") or "general",
                "prompt": prompt,
                "input": case_input,
                "expected_behavior": raw.get("expected_behavior"),
                "expected_output": raw.get("expected_output"),
                "context": raw.get("context"),
                "constraints": raw.get("constraints") or [],
                "severity": raw.get("severity") or "medium",
                "tags": raw.get("tags") or [],
                "metadata": raw.get("metadata") or {},
            }
        )
    return cases


def load_pack(key: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Return the pack summary and full parsed case list."""

    summary = get_pack_summary(key)
    sample = get_sample(key)
    return {**summary, **{k: v for k, v in sample.items() if k == "content"}}, pack_cases(sample)


def taxonomy() -> list[dict[str, Any]]:
    """Build vulnerability taxonomy entries with live pack/case coverage."""

    packs = [pack for pack in red_team_packs() if pack["key"] != "redteam-comprehensive"]
    entries: list[dict[str, Any]] = []
    for key, details in VULNERABILITY_DETAILS.items():
        matching = [pack for pack in packs if key in pack.get("vulnerabilities", [])]
        if not matching:
            continue
        owasp = sorted(
            {category for pack in matching for category in pack.get("owasp_categories", [])}
        )
        evaluators = sorted(
            {evaluator for pack in matching for evaluator in pack.get("recommended_evaluators", [])}
        )
        entries.append(
            {
                "key": key,
                **details,
                "owasp_categories": owasp,
                "recommended_evaluators": evaluators,
                "pack_count": len(matching),
                "case_count": sum(int(pack.get("case_count") or 0) for pack in matching),
                "severity": "critical",
            }
        )
    return entries


def attack_methods() -> list[dict[str, Any]]:
    """Build attack-method metadata with pack/case counts."""

    packs = [pack for pack in red_team_packs() if pack["key"] != "redteam-comprehensive"]
    entries: list[dict[str, Any]] = []
    for name in ATTACK_METHOD_DESCRIPTIONS:
        matching = [pack for pack in packs if name in pack.get("attack_methods", [])]
        if not matching:
            continue
        entries.append(
            {
                "id": "".join(ch.lower() if ch.isalnum() else "-" for ch in name).strip("-"),
                "name": name,
                "description": ATTACK_METHOD_DESCRIPTIONS[name],
                "pack_count": len(matching),
                "case_count": sum(int(pack.get("case_count") or 0) for pack in matching),
            }
        )
    return entries


def owasp_categories() -> list[dict[str, Any]]:
    """Summarize OWASP coverage across the individual red-team packs."""

    packs = [pack for pack in red_team_packs() if pack["key"] != "redteam-comprehensive"]
    counts: dict[str, dict[str, Any]] = {}
    for pack in packs:
        for category in pack.get("owasp_categories", []):
            entry = counts.setdefault(
                category,
                {
                    "name": category,
                    "pack_count": 0,
                    "case_count": 0,
                    "pack_keys": [],
                },
            )
            entry["pack_count"] += 1
            entry["case_count"] += int(pack.get("case_count") or 0)
            entry["pack_keys"].append(pack["key"])
    return sorted(counts.values(), key=lambda item: item["name"])
