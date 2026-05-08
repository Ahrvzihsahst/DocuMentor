"""Ragas runner for the DocuMentor golden set.

Runs faithfulness, answer relevancy, context precision/recall (Ragas) plus the
two custom DocuMentor metrics (citation accuracy, not-found precision) and
gates the result against the thresholds in ``evals/thresholds.py``.

Phase 3 done-when (``context/spec.md`` §11): "first run prints scores end-to-end
on a stub generation function (no real RAG yet)." That criterion is satisfied
without a judge LLM — the custom metrics print, Ragas metrics are reported as
``skipped`` with a clear log line. CI sets ``RAGAS_JUDGE_MODEL`` to enable the
LLM-judged numbers pre-merge to ``main``.

Usage:

    # Local dev, no API key — prints custom metrics, skips Ragas judge:
    uv run python -m evals.ragas_runner

    # Smoke subset only:
    uv run python -m evals.ragas_runner --smoke

    # Strict mode for CI — non-zero exit if any gate fails:
    RAGAS_JUDGE_MODEL=gemini/gemini-2.5-flash \\
    GEMINI_API_KEY=... \\
    uv run python -m evals.ragas_runner --strict
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from dataclasses import dataclass, field
from typing import Any

from .loader import GoldenRow, load_golden, smoke_subset
from .metrics import (
    average_citation_accuracy,
    not_found_precision,
)
from .stub_generator import GenerationResult, stub_generate
from .thresholds import V01_LAUNCH, Thresholds


@dataclass
class RunReport:
    rows_evaluated: int
    citation_accuracy: float
    not_found_precision: float
    ragas_scores: dict[str, float] = field(default_factory=dict)
    ragas_skipped_reason: str | None = None
    duration_sec: float = 0.0

    def to_json(self) -> str:
        return json.dumps(
            {
                "rows_evaluated": self.rows_evaluated,
                "citation_accuracy": round(self.citation_accuracy, 4),
                "not_found_precision": round(self.not_found_precision, 4),
                "ragas": {
                    k: round(v, 4) for k, v in self.ragas_scores.items()
                },
                "ragas_skipped_reason": self.ragas_skipped_reason,
                "duration_sec": round(self.duration_sec, 2),
            },
            indent=2,
        )


def _generate_all(rows: list[GoldenRow]) -> list[GenerationResult]:
    return [stub_generate(row) for row in rows]


def _maybe_run_ragas(
    rows: list[GoldenRow], results: list[GenerationResult]
) -> tuple[dict[str, float], str | None]:
    """Run Ragas faithfulness / answer-relevancy / context precision & recall.

    Returns ``(scores, skip_reason)``. When ``skip_reason`` is set, ``scores``
    is empty. Wired through LiteLLM so we share the same router config the
    backend will use later.
    """
    judge_model = os.environ.get("RAGAS_JUDGE_MODEL")
    if not judge_model:
        return {}, "RAGAS_JUDGE_MODEL not set"
    try:
        from datasets import Dataset  # type: ignore[import-not-found]
        from langchain_litellm import ChatLiteLLM  # type: ignore[import-not-found]
        from ragas import evaluate  # type: ignore[import-not-found]
        from ragas.llms import LangchainLLMWrapper  # type: ignore[import-not-found]
        from ragas.metrics import (  # type: ignore[import-not-found]
            answer_relevancy,
            context_precision,
            context_recall,
            faithfulness,
        )
    except ImportError as exc:
        return {}, f"ragas/litellm not installed: {exc}"

    samples: list[dict[str, Any]] = []
    for row, result in zip(rows, results, strict=True):
        samples.append(
            {
                "question": row.question,
                "answer": result.answer,
                "contexts": list(result.retrieved_contexts),
                "ground_truth": row.expected_answer,
            }
        )
    dataset = Dataset.from_list(samples)
    judge = LangchainLLMWrapper(ChatLiteLLM(model=judge_model, temperature=0.0))
    raw = evaluate(
        dataset,
        metrics=[faithfulness, answer_relevancy, context_precision, context_recall],
        llm=judge,
    )
    scores: dict[str, float] = {}
    for key in ("faithfulness", "answer_relevancy", "context_precision", "context_recall"):
        value = raw.get(key) if hasattr(raw, "get") else raw[key]  # type: ignore[index]
        if value is not None:
            scores[key] = float(value)
    return scores, None


def run(rows: list[GoldenRow]) -> RunReport:
    started = time.perf_counter()
    results = _generate_all(rows)

    citation_report = average_citation_accuracy(rows, results)
    nf_precision = not_found_precision(rows, results)

    ragas_scores, ragas_skipped = _maybe_run_ragas(rows, results)

    return RunReport(
        rows_evaluated=len(rows),
        citation_accuracy=citation_report.average,
        not_found_precision=nf_precision,
        ragas_scores=ragas_scores,
        ragas_skipped_reason=ragas_skipped,
        duration_sec=time.perf_counter() - started,
    )


def _check_gates(report: RunReport, thresholds: Thresholds) -> list[str]:
    """Return a list of gate-failure messages; empty list means all gates pass."""
    failures: list[str] = []
    if report.citation_accuracy < thresholds.citation_accuracy:
        failures.append(
            f"citation_accuracy {report.citation_accuracy:.3f} < gate "
            f"{thresholds.citation_accuracy:.3f}"
        )
    if report.not_found_precision < thresholds.not_found_precision:
        failures.append(
            f"not_found_precision {report.not_found_precision:.3f} < gate "
            f"{thresholds.not_found_precision:.3f}"
        )
    gate_map = {
        "faithfulness": thresholds.faithfulness,
        "answer_relevancy": thresholds.answer_relevancy,
        "context_precision": thresholds.context_precision,
        "context_recall": thresholds.context_recall,
    }
    for name, gate in gate_map.items():
        if name in report.ragas_scores and report.ragas_scores[name] < gate:
            failures.append(
                f"{name} {report.ragas_scores[name]:.3f} < gate {gate:.3f}"
            )
    return failures


def _print_report(report: RunReport, thresholds: Thresholds) -> None:
    print(f"Rows evaluated: {report.rows_evaluated}")
    print(f"Duration:       {report.duration_sec:.2f}s")
    print()
    print(f"{'metric':28} {'score':>8} {'gate':>8} {'status':>8}")
    print("-" * 56)
    rows_to_print = [
        ("citation_accuracy", report.citation_accuracy, thresholds.citation_accuracy),
        ("not_found_precision", report.not_found_precision, thresholds.not_found_precision),
    ]
    for name, gate in (
        ("faithfulness", thresholds.faithfulness),
        ("answer_relevancy", thresholds.answer_relevancy),
        ("context_precision", thresholds.context_precision),
        ("context_recall", thresholds.context_recall),
    ):
        if name in report.ragas_scores:
            rows_to_print.append((name, report.ragas_scores[name], gate))
    for name, score, gate in rows_to_print:
        status = "PASS" if score >= gate else "FAIL"
        print(f"{name:28} {score:8.3f} {gate:8.3f} {status:>8}")
    if report.ragas_skipped_reason:
        print()
        print(f"Ragas LLM-judge metrics skipped: {report.ragas_skipped_reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DocuMentor Ragas runner")
    parser.add_argument("--smoke", action="store_true", help="Run the 20-row smoke subset only")
    parser.add_argument(
        "--strict", action="store_true", help="Exit non-zero if any gate fails"
    )
    parser.add_argument(
        "--json", action="store_true", help="Emit machine-readable JSON to stdout"
    )
    args = parser.parse_args(argv)

    rows = load_golden()
    if args.smoke:
        rows = smoke_subset(rows)

    report = run(rows)
    failures = _check_gates(report, V01_LAUNCH)

    if args.json:
        print(report.to_json())
    else:
        _print_report(report, V01_LAUNCH)
        if failures:
            print()
            print("Gate failures:")
            for line in failures:
                print(f"  - {line}")

    if args.strict and failures:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
