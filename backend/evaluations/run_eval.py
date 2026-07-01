"""
evaluations/run_eval.py
========================
Main entry point for the SRA evaluation pipeline.

Usage
-----
Run all suites:
    python -m evaluations.run_eval

Run specific suites:
    python -m evaluations.run_eval --suites student general
    python -m evaluations.run_eval --suites edge

Run with tag filter:
    python -m evaluations.run_eval --tags admin negative

Options:
    --suites    student | general | edge | all (default: all)
    --tags      filter test cases by tag (space-separated)
    --no-llm    skip LLM judge metrics (only run deterministic metrics)
    --quiet     suppress per-test verbose output

Prerequisites
-------------
1. MySQL running with internmind database seeded
2. student_records service running on port 8001:
       uvicorn student_records.main:app --port 8001
3. SRA agent service running on port 8000 (optional, only needed for /chat):
       uvicorn app.main:app --port 8000
4. Ollama running with mistral model pulled:
       ollama pull mistral
"""

import argparse
import sys
import os

# Ensure backend root is importable
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from evaluations.golden_tests.student_tests import STUDENT_TESTS
from evaluations.golden_tests.general_queries import GENERAL_QUERY_TESTS
from evaluations.golden_tests.edge_cases import EDGE_CASE_TESTS
from evaluations.models import GoldenTestCase
from evaluations.runner import run_evaluation
from evaluations.reporter import save_report, print_summary


# ─────────────────────────────────────────────────────────────────────────────
# Suite registry — add new suites here without touching the runner
# ─────────────────────────────────────────────────────────────────────────────

SUITES: dict[str, list[GoldenTestCase]] = {
    "student": STUDENT_TESTS,
    "general": GENERAL_QUERY_TESTS,
    "edge":    EDGE_CASE_TESTS,
}


def _filter_by_tags(
    tests: list[GoldenTestCase],
    tags: list[str],
) -> list[GoldenTestCase]:
    if not tags:
        return tests
    return [t for t in tests if any(tag in t.tags for tag in tags)]


def main():
    parser = argparse.ArgumentParser(description="SRA Agent Evaluation Runner")
    parser.add_argument(
        "--suites",
        nargs="+",
        choices=[*SUITES.keys(), "all"],
        default=["all"],
        help="Which test suites to run (default: all)",
    )
    parser.add_argument(
        "--tags",
        nargs="+",
        default=[],
        help="Only run tests that have at least one of these tags",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Skip LLM judge metrics (answer_relevancy, answer_correctness)",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress per-test verbose output",
    )
    args = parser.parse_args()

    # ── Patch runner to skip LLM metrics if --no-llm ─────────────────────
    if args.no_llm:
        import evaluations.runner as _runner_mod

        def _noop_relevancy(query, actual_answer, **_):
            return 0.0, "skipped (--no-llm)"

        def _noop_correctness(query, actual_answer, expected_answer, **_):
            return 0.0, "skipped (--no-llm)"

        _runner_mod.score_answer_relevancy = _noop_relevancy
        _runner_mod.score_answer_correctness = _noop_correctness
        print("  ⚠  LLM judge metrics disabled (--no-llm flag).")

    # ── Collect test cases ────────────────────────────────────────────────
    selected_suites = list(SUITES.keys()) if "all" in args.suites else args.suites
    all_tests: list[GoldenTestCase] = []
    for suite in selected_suites:
        all_tests.extend(SUITES[suite])

    all_tests = _filter_by_tags(all_tests, args.tags)

    if not all_tests:
        print("No test cases matched the given filters. Exiting.")
        sys.exit(0)

    suite_label = "+".join(selected_suites)
    if args.tags:
        suite_label += f" [tags: {', '.join(args.tags)}]"

    print(f"\n  Suites   : {', '.join(selected_suites)}")
    print(f"  Tests    : {len(all_tests)}")
    if args.tags:
        print(f"  Tags     : {', '.join(args.tags)}")

    # ── Run evaluation ────────────────────────────────────────────────────
    report = run_evaluation(
        test_cases=all_tests,
        suite_name=f"SRA Evaluation — {suite_label}",
        verbose=not args.quiet,
    )

    # ── Console summary table ─────────────────────────────────────────────
    print_summary(report, suite_name=f"SRA Evaluation — {suite_label}")

    # ── Save JSON report ──────────────────────────────────────────────────
    save_report(report, suite_name="sra_eval")

    # ── Exit code: non-zero if any test failed ────────────────────────────
    sys.exit(0 if report.failed == 0 else 1)


if __name__ == "__main__":
    main()
