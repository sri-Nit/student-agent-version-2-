"""
evaluations/test_single.py
===========================
Interactive tester — run a single question or retry all failed tests
from the latest JSON report.

Usage
-----
# Ask any question directly (no golden test needed):
    python -m evaluations.test_single --ask "What is Yahvi Soman's CGPA?" --role admin

# Re-run a specific test by ID:
    python -m evaluations.test_single --id ST-05

# Re-run all failed tests from the latest report:
    python -m evaluations.test_single --failed

# Re-run failed tests from a specific report file:
    python -m evaluations.test_single --failed --report evaluations/results/sra_eval_2026-06-29T15-49-46.json

# Re-run a failed test WITH the LLM judge score:
    python -m evaluations.test_single --id ST-05 --judge

Prerequisites
-------------
  student_records service on :8001   →  uvicorn student_records.main:app --port 8001
  Ollama running with mistral         →  ollama serve   (only needed for --judge)
"""

import argparse
import json
import os
import sys
import glob

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _latest_report() -> str | None:
    """Return the path to the most recent JSON report, or None."""
    pattern = os.path.join(
        os.path.dirname(__file__), "results", "sra_eval_*.json"
    )
    files = sorted(glob.glob(pattern))
    return files[-1] if files else None


def _load_report(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _find_golden(test_id: str):
    """Find a GoldenTestCase by ID across all suites."""
    from evaluations.golden_tests.student_tests import STUDENT_TESTS
    from evaluations.golden_tests.general_queries import GENERAL_QUERY_TESTS
    from evaluations.golden_tests.edge_cases import EDGE_CASE_TESTS

    for tc in STUDENT_TESTS + GENERAL_QUERY_TESTS + EDGE_CASE_TESTS:
        if tc.test_id == test_id:
            return tc
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Run and print a single question
# ─────────────────────────────────────────────────────────────────────────────

def run_question(
    query: str,
    role: str = "admin",
    expected_answer: str = "",
    test_id: str = "",
    with_judge: bool = False,
) -> None:
    """Run one query through the agent and print a full diagnostic."""
    from evaluations.agent_runner import run_instrumented_agent
    from evaluations.metrics.execution_metrics import (
        score_task_completion,
        score_step_efficiency,
    )

    W = 70

    print(f"\n  {'─' * W}")
    if test_id:
        print(f"  Test ID  : {test_id}")
    print(f"  Query    : {query}")
    print(f"  Role     : {role}")
    print(f"  {'─' * W}")

    run = run_instrumented_agent(query=query, role=role, user_id="debug_user")

    # ── Response ─────────────────────────────────────────────────────────
    print(f"\n  RESPONSE:")
    resp_lines = (run.response or "").split("\n")
    for line in resp_lines:
        print(f"    {line}")

    # ── Tool calls ────────────────────────────────────────────────────────
    print(f"\n  TOOL CALLS ({len(run.tool_calls)}):")
    if run.tool_calls:
        for tc in run.tool_calls:
            print(f"    [{tc.step + 1}] {tc.tool_name:<28} {tc.execution_time_ms:>7.0f} ms")
            for k, v in (tc.tool_args or {}).items():
                print(f"         {k} = {v!r}")
            output_preview = str(tc.tool_output)[:120].replace("\n", " ")
            print(f"         → {output_preview}")
    else:
        print("    (no tools called)")

    # ── Execution metrics ─────────────────────────────────────────────────
    print(f"\n  METRICS:")
    tc_passed, tc_reason = score_task_completion(run)
    print(f"    Task completion   : {'✓ PASS' if tc_passed else '✗ FAIL'}  —  {tc_reason}")
    print(f"    Total latency     : {run.total_execution_time_ms:.0f} ms")

    # ── Golden comparison (if available) ─────────────────────────────────
    if expected_answer:
        print(f"\n  EXPECTED ANSWER:")
        print(f"    {expected_answer}")

    # ── LLM judge (optional) ─────────────────────────────────────────────
    if with_judge:
        print(f"\n  LLM JUDGE (mistral):")
        try:
            from evaluations.metrics.answer_relevancy import score_answer_relevancy
            rel_score, rel_reason = score_answer_relevancy(
                query=query,
                actual_answer=run.response,
                judge_model="mistral",
            )
            print(f"    Answer relevancy  : {rel_score:.2f}  —  {rel_reason[:100]}")

            if expected_answer:
                from evaluations.metrics.answer_correctness import score_answer_correctness
                cor_score, cor_reason = score_answer_correctness(
                    query=query,
                    actual_answer=run.response,
                    expected_answer=expected_answer,
                    judge_model="mistral",
                )
                print(f"    Answer correctness: {cor_score:.2f}  —  {cor_reason[:100]}")
        except Exception as exc:
            print(f"    LLM judge error: {exc}")

    print(f"\n  {'─' * W}\n")


# ─────────────────────────────────────────────────────────────────────────────
# Re-run failed tests from a report
# ─────────────────────────────────────────────────────────────────────────────

def run_failed(report_path: str, with_judge: bool = False) -> None:
    """Load a report and re-run all failed test IDs."""
    report = _load_report(report_path)
    failures = report.get("failures", [])

    if not failures:
        print(f"\n  ✓ No failures in {os.path.basename(report_path)}")
        return

    print(f"\n  Re-running {len(failures)} failed test(s) from:")
    print(f"  {report_path}")
    print(f"  Run ID: {report.get('run_id', '?')}")

    for entry in failures:
        test_id = entry["test_id"]
        query   = entry["query"]
        reasons = entry.get("failures", [])

        # Print the original failure reasons from the report
        print(f"\n  ┌─ {test_id}: {query[:60]}")
        print(f"  │  Previous failures:")
        for r in reasons:
            print(f"  │    • {r[:100]}")
        print(f"  └─ Re-running now...")

        # Find the golden test case to get expected answer and role
        golden = _find_golden(test_id)
        if golden:
            run_question(
                query=golden.query,
                role=golden.role,
                expected_answer=golden.expected_answer,
                test_id=test_id,
                with_judge=with_judge,
            )
        else:
            # Golden test not found — run with defaults from report
            run_question(
                query=query,
                role="admin",
                test_id=test_id,
                with_judge=with_judge,
            )


# ─────────────────────────────────────────────────────────────────────────────
# Prerequisites check
# ─────────────────────────────────────────────────────────────────────────────

def _check_prereqs(need_judge: bool) -> bool:
    import httpx
    ok = True

    try:
        r = httpx.get("http://localhost:8001/health", timeout=3)
        if r.status_code == 200:
            print("  ✓ student_records :8001")
        else:
            print(f"  ✗ student_records returned {r.status_code}")
            ok = False
    except Exception:
        print("  ✗ student_records is NOT running on :8001")
        print("    Start it:  uvicorn student_records.main:app --port 8001 --reload")
        ok = False

    if need_judge:
        try:
            r = httpx.get("http://localhost:11434", timeout=3)
            print("  ✓ Ollama :11434")
        except Exception:
            print("  ✗ Ollama is NOT running")
            print("    Start it:  ollama serve")
            ok = False

    return ok


# ─────────────────────────────────────────────────────────────────────────────
# CLI entry point
# ─────────────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="SRA single-question tester and failed-test re-runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--ask", metavar="QUERY",
        help="Run a single ad-hoc question through the agent",
    )
    group.add_argument(
        "--id", metavar="TEST_ID",
        help="Re-run a specific golden test by ID (e.g. ST-05, GQ-01, EC-03)",
    )
    group.add_argument(
        "--failed", action="store_true",
        help="Re-run all failed tests from the latest (or --report) JSON report",
    )

    parser.add_argument(
        "--role", default="admin",
        choices=["admin", "assistant", "guest"],
        help="Role to use with --ask (default: admin)",
    )
    parser.add_argument(
        "--report", metavar="PATH",
        help="Path to a specific JSON report file (default: latest in results/)",
    )
    parser.add_argument(
        "--judge", action="store_true",
        help="Also score with Ollama/mistral LLM judge (requires Ollama running)",
    )

    args = parser.parse_args()

    # ── Prerequisites ─────────────────────────────────────────────────────
    print("\n  Checking prerequisites...")
    if not _check_prereqs(need_judge=args.judge):
        sys.exit(1)

    # ── Dispatch ──────────────────────────────────────────────────────────

    if args.ask:
        run_question(
            query=args.ask,
            role=args.role,
            with_judge=args.judge,
        )

    elif args.id:
        golden = _find_golden(args.id)
        if not golden:
            print(f"\n  ✗ Test ID '{args.id}' not found in any golden test suite.")
            print("    Valid IDs: ST-01..ST-10, GQ-01..GQ-08, EC-01..EC-08")
            sys.exit(1)
        run_question(
            query=golden.query,
            role=golden.role,
            expected_answer=golden.expected_answer,
            test_id=golden.test_id,
            with_judge=args.judge,
        )

    elif args.failed:
        report_path = args.report
        if not report_path:
            report_path = _latest_report()
        if not report_path:
            print("\n  ✗ No JSON report found in evaluations/results/")
            print("    Run evaluations first:  python -m evaluations.run_eval --no-llm")
            sys.exit(1)
        run_failed(report_path=report_path, with_judge=args.judge)


if __name__ == "__main__":
    main()
