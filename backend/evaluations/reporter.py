"""
evaluations/reporter.py
========================
Generates the JSON evaluation report and prints a console summary.

JSON report structure
---------------------
{
  "run_id":    "2026-06-25T14-30-00",
  "suite":     "SRA Evaluation",
  "summary":   { pass_rate, avg_*, task_completion_rate, ... },
  "failures":  [ { test_id, query, failures: [...] }, ... ],
  "tests": [
    {
      "test_id", "category", "query", "role", "passed",
      "scores": { ... },
      "actual_response",
      "expected_answer",
      "tool_calls": [
        { "step", "tool_name", "tool_args", "tool_output", "execution_time_ms" }
      ],
      "total_execution_time_ms",
      "failures": [ ... ]
    }
  ]
}
"""

import json
import os
from dataclasses import asdict

from evaluations.runner import EvalReport
from evaluations.models import TestResult, ToolCallTrace


# ─────────────────────────────────────────────────────────────────────────────
# Serialisation helpers
# ─────────────────────────────────────────────────────────────────────────────

def _serialise_tool_call(tc: ToolCallTrace) -> dict:
    return {
        "step": tc.step,
        "tool_name": tc.tool_name,
        "tool_args": tc.tool_args,
        "tool_output": str(tc.tool_output)[:500],   # truncate large outputs
        "execution_time_ms": tc.execution_time_ms,
    }


def _serialise_result(result: TestResult) -> dict:
    scores = result.scores
    return {
        "test_id": result.test_case.test_id,
        "category": result.test_case.category,
        "tags": result.test_case.tags,
        "query": result.test_case.query,
        "role": result.test_case.role,
        "passed": result.passed,
        "scores": {
            "answer_relevancy": scores.answer_relevancy,
            "answer_correctness": scores.answer_correctness,
            "argument_correctness": scores.argument_correctness,
            "task_completion": scores.task_completion,
            "step_efficiency": scores.step_efficiency,
            "tool_call_accuracy": scores.tool_call_accuracy,
        },
        "actual_response": result.run.response,
        "expected_answer": result.test_case.expected_answer,
        "tool_calls": [_serialise_tool_call(tc) for tc in result.run.tool_calls],
        "total_execution_time_ms": result.run.total_execution_time_ms,
        "failures": result.failures,
        "agent_error": result.run.error,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Public: save report to JSON
# ─────────────────────────────────────────────────────────────────────────────

def save_report(
    report: EvalReport,
    suite_name: str = "sra_eval",
    output_dir: str | None = None,
) -> str:
    """
    Write the evaluation report to a timestamped JSON file.

    Returns the path of the written file.
    """
    if output_dir is None:
        output_dir = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "results"
        )

    os.makedirs(output_dir, exist_ok=True)

    filename = f"{suite_name}_{report.run_timestamp}.json"
    filepath = os.path.join(output_dir, filename)

    failures_summary = [
        {
            "test_id": r.test_case.test_id,
            "query": r.test_case.query,
            "failures": r.failures,
        }
        for r in report.test_results
        if not r.passed
    ]

    # Compute overall score for JSON too
    _WEIGHTS = {
        "avg_answer_relevancy":    0.20,
        "avg_answer_correctness":  0.25,
        "avg_argument_correctness":0.20,
        "task_completion_rate":    0.15,
        "avg_step_efficiency":     0.10,
        "avg_tool_call_accuracy":  0.10,
    }
    overall_score = round(
        sum((report.aggregate.get(k) or 0) * w for k, w in _WEIGHTS.items()) * 100, 1
    )

    payload = {
        "run_id": report.run_timestamp,
        "suite": suite_name,
        "summary": {
            "total_tests": report.total_tests,
            "passed": report.passed,
            "failed": report.failed,
            "overall_score_pct": overall_score,
            **report.aggregate,
        },
        "failures": failures_summary,
        "tests": [_serialise_result(r) for r in report.test_results],
    }

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False, default=str)

    print(f"\n  Report saved → {filepath}")
    return filepath


# ─────────────────────────────────────────────────────────────────────────────
# Public: print a compact console summary
# ─────────────────────────────────────────────────────────────────────────────

def print_summary(report: EvalReport, suite_name: str = "SRA Evaluation") -> None:
    """Print a compact per-test table to stdout."""
    print(f"\n{'═'*90}")
    print(f"  {suite_name} — per-test summary")
    print(f"{'─'*90}")
    header = (
        f"  {'ID':<8} {'Cat':<14} {'Role':<10} "
        f"{'Rel':>5} {'Cor':>5} {'Arg':>5} {'Eff':>5} {'Tca':>5} {'TC':>4}  Status"
    )
    print(header)
    print(f"{'─'*90}")

    for r in report.test_results:
        s = r.scores
        status = "✓ PASS" if r.passed else "✗ FAIL"
        tc_mark = "✓" if s.task_completion else "✗"
        print(
            f"  {r.test_case.test_id:<8} "
            f"{r.test_case.category:<14} "
            f"{r.test_case.role:<10} "
            f"{(s.answer_relevancy or 0):>5.2f} "
            f"{(s.answer_correctness or 0):>5.2f} "
            f"{(s.argument_correctness or 0):>5.2f} "
            f"{(s.step_efficiency or 0):>5.2f} "
            f"{(s.tool_call_accuracy or 0):>5.2f} "
            f"{tc_mark:>4}  {status}"
        )

    print(f"{'─'*90}")
    agg = report.aggregate
    print(
        f"  {'AGGREGATE':<8} {'':<14} {'':<10} "
        f"{(agg.get('avg_answer_relevancy') or 0):>5.2f} "
        f"{(agg.get('avg_answer_correctness') or 0):>5.2f} "
        f"{(agg.get('avg_argument_correctness') or 0):>5.2f} "
        f"{(agg.get('avg_step_efficiency') or 0):>5.2f} "
        f"{(agg.get('avg_tool_call_accuracy') or 0):>5.2f} "
        f"{'':>4}  "
        f"{report.passed}/{report.total_tests} passed "
        f"({agg.get('pass_rate', 0):.1%})"
    )
    print(f"{'═'*90}")

    # ── Overall Agent Score ────────────────────────────────────────────────
    # Weighted composite across all 6 metrics:
    #   answer_relevancy    20%  — how on-topic the response is
    #   answer_correctness  25%  — factual accuracy vs golden answer
    #   argument_correctness 20% — correct tool + args selection
    #   task_completion     15%  — agent didn't crash or return garbage
    #   step_efficiency     10%  — didn't waste extra tool calls
    #   tool_call_accuracy  10%  — right tools chosen
    WEIGHTS = {
        "avg_answer_relevancy":    0.20,
        "avg_answer_correctness":  0.25,
        "avg_argument_correctness":0.20,
        "task_completion_rate":    0.15,
        "avg_step_efficiency":     0.10,
        "avg_tool_call_accuracy":  0.10,
    }

    overall = sum(
        (agg.get(key) or 0) * weight
        for key, weight in WEIGHTS.items()
    )
    overall_pct = round(overall * 100, 1)

    # Grade band
    if overall_pct >= 90:
        grade, bar_char = "A  — Excellent", "█"
    elif overall_pct >= 75:
        grade, bar_char = "B  — Good", "█"
    elif overall_pct >= 60:
        grade, bar_char = "C  — Acceptable", "▓"
    elif overall_pct >= 40:
        grade, bar_char = "D  — Needs work", "▒"
    else:
        grade, bar_char = "F  — Poor", "░"

    filled  = int(overall_pct / 5)        # 0–20 blocks
    bar     = bar_char * filled + "─" * (20 - filled)

    print()
    print(f"  {'─'*50}")
    print(f"   OVERALL AGENT SCORE")
    print(f"  {'─'*50}")
    print(f"   [{bar}]  {overall_pct:.1f} / 100")
    print(f"   Grade : {grade}")
    print()
    print(f"   Breakdown (weighted):")
    print(f"     Answer Relevancy     (20%)  →  {(agg.get('avg_answer_relevancy') or 0)*100:5.1f}")
    print(f"     Answer Correctness   (25%)  →  {(agg.get('avg_answer_correctness') or 0)*100:5.1f}")
    print(f"     Argument Correctness (20%)  →  {(agg.get('avg_argument_correctness') or 0)*100:5.1f}")
    print(f"     Task Completion      (15%)  →  {(agg.get('task_completion_rate') or 0)*100:5.1f}")
    print(f"     Step Efficiency      (10%)  →  {(agg.get('avg_step_efficiency') or 0)*100:5.1f}")
    print(f"     Tool Call Accuracy   (10%)  →  {(agg.get('avg_tool_call_accuracy') or 0)*100:5.1f}")
    print(f"  {'─'*50}")
    print(f"{'═'*90}\n")
