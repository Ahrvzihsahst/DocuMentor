"""Generate ``evals/promptfoo_smoke_tests.jsonl`` from the golden set.

Run as part of CI before ``promptfoo eval`` so the smoke set stays in lockstep
with ``golden_v1.jsonl`` (single source of truth). Committed output lets a
human read the diff in PRs that change the golden set.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .loader import GoldenRow, load_golden, smoke_subset
from .thresholds import NOT_FOUND_SENTINEL

OUT = Path(__file__).parent / "promptfoo_smoke_tests.jsonl"


def _asserts_for(row: GoldenRow) -> list[dict[str, Any]]:
    if row.expected_confidence == "not_found":
        return [
            {"type": "contains", "value": NOT_FOUND_SENTINEL},
            {"type": "not-contains", "value": "[doc:"},
        ]
    # Full expected answer must appear verbatim. Real RAG (Phase 4+) may need
    # fuzzier `llm-rubric` assertions; for the stub we hold the line on exact
    # substring match so smoke fails loudly when generation regresses.
    asserts: list[dict[str, Any]] = [
        {"type": "contains", "value": row.expected_answer},
    ]
    for citation in row.expected_citations:
        asserts.append(
            {"type": "contains", "value": f"[doc:{citation.doc_id}, page:{citation.page}]"}
        )
    return asserts


def build() -> int:
    rows = smoke_subset(load_golden())
    lines: list[str] = []
    for row in rows:
        case = {
            "description": f"{row.category} :: {row.id}",
            "vars": {
                "row_id": row.id,
                "question": row.question,
                "category": row.category,
            },
            "assert": _asserts_for(row),
        }
        lines.append(json.dumps(case, ensure_ascii=False))
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return len(rows)


if __name__ == "__main__":
    n = build()
    print(f"Wrote {n} smoke test cases to {OUT}")
