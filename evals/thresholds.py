"""Eval score thresholds — single source of truth.

Mirrors ``context/spec.md`` §7.2 (launch gates) and §7.4 (regression deltas).
Edit this file in the same PR as a spec change; do not duplicate the numbers
elsewhere in the runner code.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Thresholds:
    faithfulness: float
    answer_relevancy: float
    context_precision: float
    context_recall: float
    citation_accuracy: float
    not_found_precision: float


# v0.1 launch gates (spec §7.2).
V01_LAUNCH = Thresholds(
    faithfulness=0.80,
    answer_relevancy=0.75,
    context_precision=0.70,
    context_recall=0.75,
    citation_accuracy=0.85,
    not_found_precision=0.90,
)

# v0.2 paid-launch gates (spec §7.2).
V02_PAID = Thresholds(
    faithfulness=0.90,
    answer_relevancy=0.85,
    context_precision=0.85,
    context_recall=0.85,
    citation_accuracy=0.95,
    not_found_precision=0.95,
)

# Regression deltas that block a PR merge (spec §7.4).
REGRESSION_BLOCK = {
    "faithfulness_drop": 0.05,
    "citation_accuracy_drop": 0.03,
    "latency_p95_increase": 0.30,
}

# Confidence-gate threshold from spec §5.2 step 6 — mirrored here so eval code
# does not need to import the agent package.
RERANK_GATE = 0.65

# Promptfoo PR smoke budget (seconds) per spec §7.3.
SMOKE_TIME_BUDGET_SEC = 90

NOT_FOUND_SENTINEL = "I couldn't find this in the uploaded documents."
