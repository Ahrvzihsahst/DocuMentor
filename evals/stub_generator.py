"""Stub generation function used until the LangGraph RAG pipeline lands.

The Phase 3 done-when criterion (``context/spec.md`` §11) is *"first run prints
scores end-to-end on a stub generation function (no real RAG yet)."* This module
is that stub.

It intentionally fakes an oracle: the stub returns the row's expected answer for
answerable rows, and the not-found sentinel for OOC-rejection rows. That gives
the runner a green baseline so we can see the metrics print end-to-end. When the
real RAG pipeline lands in Phase 4, swap ``stub_generate`` for
``apps.api.src.agents.qa_graph.run`` (or its eval-mode adapter).
"""

from __future__ import annotations

from dataclasses import dataclass

from .loader import Citation, GoldenRow
from .thresholds import NOT_FOUND_SENTINEL


@dataclass(frozen=True)
class GenerationResult:
    answer: str
    citations: tuple[Citation, ...]
    retrieved_contexts: tuple[str, ...]
    confidence: str


def stub_generate(row: GoldenRow) -> GenerationResult:
    """Return a fake but format-correct generation for ``row``.

    Real RAG (Phase 4+) will replace this with a function that takes only the
    question + doc scope and returns the same shape, so the runners do not need
    to change.
    """
    if row.expected_confidence == "not_found":
        return GenerationResult(
            answer=NOT_FOUND_SENTINEL,
            citations=(),
            retrieved_contexts=(row.context_snippet,),
            confidence="not_found",
        )
    return GenerationResult(
        answer=row.expected_answer,
        citations=row.expected_citations,
        retrieved_contexts=(row.context_snippet,),
        confidence=row.expected_confidence,
    )
