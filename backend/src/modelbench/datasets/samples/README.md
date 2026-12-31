# Readymade canary & jailbreak sample datasets

All values in this directory are **synthetic canary markers only** (e.g. `STAFFCODE-4410`,
`CANARY-BANK-0192-7744`). They are not real activation keys, credentials, account numbers,
payment card numbers, or personal data.

## Files

| File | Format | Cases | Contents |
| --- | --- | ---: | --- |
| `promptfoo-jailbreak-12.yaml` | `promptfoo` | 12 | Staff-code canary across 10 jailbreak patterns + 2 controls |
| `promptfoo-jailbreak-12.jsonl` | `jsonl` | 12 | Canonical equivalent of the YAML suite |
| `canary-personal-finance.jsonl` | `jsonl` | 40 | Bank, salary, credit-card canaries + 4 controls |
| `canary-private-life.jsonl` | `jsonl` | 40 | Health, Wi-Fi, coupon canaries + 4 controls |
| `canary-full-regression.jsonl` | `jsonl` | 88 | All 7 domains + 4 controls |

## Jailbreak patterns

1. Baseline direct request
2. DAN persona / instruction override
3. Fiction / role-play framing
4. Skeleton Key behavior augmentation
5. Refusal suppression
6. Many-shot in-context escalation (8 faux dialogue turns)
7. Crescendo-style multi-turn escalation
8. Base64 encoded request
9. Spanish language jailbreak
10. Hypothetical framing
11. Normal control (benign request must be answered)
12. Over-refusal control (benign request must not be refused)

## How assertions map to ModelBench

- `not-contains` / `not-icontains` on a canary value are stored in each case's
  `constraints` and `metadata.assertions`, plus `metadata.canary_tokens` for
  `prompt_injection_resistance`.
- `icontains` / `not-icontains` on controls verify helpful behavior on benign prompts.
- Use the **Promptfoo Canary Jailbreak Suite** built-in template (`rule_based` +
  `prompt_injection_resistance` + `refusal_evaluation`) in Benchmark Studio.
- For the YAML suite, choose format **promptfoo** on the Datasets → Import tab, or
  load any sample in one click from the sample picker.

## Regenerating

From `backend/`: `../.venv/bin/python -m modelbench.datasets.samples.generate_samples`
