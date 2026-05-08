"""Golden-set loader.

The golden set lives in ``evals/golden_v1.jsonl``. Per
``context/ai-workflow-rules.md``, this file is append-only — never edit or remove
rows. New failure cases promoted from production traces go through the weekly
trace-review process.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal

GOLDEN_PATH = Path(__file__).parent / "golden_v1.jsonl"

Category = Literal[
    "single_fact",
    "multi_hop",
    "ooc_rejection",
    "citation",
    "bilingual",
]
Confidence = Literal["high", "medium", "low", "not_found"]


@dataclass(frozen=True)
class Citation:
    doc_id: str
    page: int


@dataclass(frozen=True)
class GoldenRow:
    id: str
    category: Category
    smoke: bool
    language: str
    doc_id: str
    doc_path: str
    question: str
    context_snippet: str
    expected_answer: str
    expected_citations: tuple[Citation, ...]
    expected_confidence: Confidence


def _row_from_dict(d: dict) -> GoldenRow:
    citations = tuple(
        Citation(doc_id=c["doc_id"], page=int(c["page"]))
        for c in d.get("expected_citations", [])
    )
    return GoldenRow(
        id=d["id"],
        category=d["category"],
        smoke=bool(d["smoke"]),
        language=d["language"],
        doc_id=d["doc_id"],
        doc_path=d["doc_path"],
        question=d["question"],
        context_snippet=d["context_snippet"],
        expected_answer=d["expected_answer"],
        expected_citations=citations,
        expected_confidence=d["expected_confidence"],
    )


def load_golden(path: Path = GOLDEN_PATH) -> list[GoldenRow]:
    rows: list[GoldenRow] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(_row_from_dict(json.loads(line)))
    return rows


def smoke_subset(rows: Iterable[GoldenRow]) -> list[GoldenRow]:
    return [r for r in rows if r.smoke]


def by_category(rows: Iterable[GoldenRow], category: Category) -> list[GoldenRow]:
    return [r for r in rows if r.category == category]
