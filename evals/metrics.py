"""Custom DocuMentor metrics: page-exact citation accuracy and not-found precision.

Ragas covers faithfulness, answer relevancy, and context precision/recall. The
two numbers below are DocuMentor-specific and per ``context/spec.md`` §7.2 they
are hard launch gates.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .loader import Citation, GoldenRow
from .stub_generator import GenerationResult
from .thresholds import NOT_FOUND_SENTINEL


def _citation_set(citations: Sequence[Citation]) -> set[tuple[str, int]]:
    return {(c.doc_id, c.page) for c in citations}


def citation_accuracy(row: GoldenRow, result: GenerationResult) -> float:
    """Page-exact citation accuracy.

    For rows that do expect citations, score = ``|expected ∩ predicted| /
    |expected|``. OOC-rejection rows expect zero citations and are excluded
    from the average via :func:`is_citation_scorable`.
    """
    expected = _citation_set(row.expected_citations)
    if not expected:
        return 1.0
    predicted = _citation_set(result.citations)
    return len(expected & predicted) / len(expected)


def is_citation_scorable(row: GoldenRow) -> bool:
    return bool(row.expected_citations)


def is_not_found_row(row: GoldenRow) -> bool:
    return row.expected_confidence == "not_found"


def refused_correctly(row: GoldenRow, result: GenerationResult) -> bool:
    """True when an OOC-rejection row receives the not-found sentinel."""
    if not is_not_found_row(row):
        return False
    return result.answer.strip() == NOT_FOUND_SENTINEL


def not_found_precision(rows: Sequence[GoldenRow], results: Sequence[GenerationResult]) -> float:
    """Precision of the 'not found' branch across the dataset.

    Of all rows the system answered as 'not found', what fraction were
    genuinely OOC? A high score means the system is not over-refusing.
    """
    refused = [
        (row, result)
        for row, result in zip(rows, results, strict=True)
        if result.answer.strip() == NOT_FOUND_SENTINEL
    ]
    if not refused:
        return 1.0
    correct = sum(1 for row, _ in refused if is_not_found_row(row))
    return correct / len(refused)


@dataclass(frozen=True)
class CitationReport:
    average: float
    scored: int
    skipped: int


def average_citation_accuracy(
    rows: Sequence[GoldenRow], results: Sequence[GenerationResult]
) -> CitationReport:
    scores: list[float] = []
    skipped = 0
    for row, result in zip(rows, results, strict=True):
        if not is_citation_scorable(row):
            skipped += 1
            continue
        scores.append(citation_accuracy(row, result))
    if not scores:
        return CitationReport(average=1.0, scored=0, skipped=skipped)
    return CitationReport(
        average=sum(scores) / len(scores),
        scored=len(scores),
        skipped=skipped,
    )
