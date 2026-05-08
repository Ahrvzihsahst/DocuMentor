"""Promptfoo Python provider that calls the DocuMentor stub generator.

Promptfoo invokes ``call_api`` for every test case. The smoke YAML passes
``row_id`` as a var; we look it up in the golden set, run ``stub_generate``,
and return the answer in promptfoo's expected shape.

When the real RAG pipeline lands in Phase 4, swap ``stub_generate`` for a thin
wrapper around ``apps.api.src.agents.qa_graph.run`` and the smoke set will
exercise real generation under the same CI budget.
"""

from __future__ import annotations

from typing import Any

from .loader import load_golden
from .stub_generator import stub_generate

_ROWS_BY_ID = {row.id: row for row in load_golden()}


def call_api(prompt: str, options: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
    vars_ = context.get("vars", {}) if context else {}
    row_id = vars_.get("row_id")
    if not row_id:
        return {"error": "missing row_id var"}
    row = _ROWS_BY_ID.get(row_id)
    if row is None:
        return {"error": f"unknown row_id: {row_id}"}
    result = stub_generate(row)
    citation_str = " ".join(
        f"[doc:{c.doc_id}, page:{c.page}]" for c in result.citations
    )
    output = result.answer if not citation_str else f"{result.answer} {citation_str}"
    return {
        "output": output,
        "metadata": {
            "row_id": row.id,
            "category": row.category,
            "confidence": result.confidence,
        },
    }
