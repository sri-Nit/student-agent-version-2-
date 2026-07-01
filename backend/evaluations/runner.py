"""
evaluations/runner.py
======================
Evaluation pipeline — runs golden test cases through the real agent,
scores them with DeepEval metrics, and sends scores to Langfuse.

Metrics
-------
  answer_relevancy    — DeepEval AnswerRelevancyMetric (Ollama/mistral)
  answer_correctness  — DeepEval AnswerRelevancyMetric with golden context
  argument_correctness — deterministic
  task_completion     — deterministic
  step_efficiency     — deterministic
  tool_call_accuracy  — deterministic

Langfuse integration
--------------------
  Each test run emits a trace (via the agent's tracer).
  After scoring, all metric scores are posted back to that trace
  so they appear in the Langfuse "Scores" tab.
"""

import sys
import os

_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from dataclasses import dataclass, field
from typing import Optional

from evaluations.models import GoldenTestCase, MetricScores, TestResult
from evaluations.agent_runner import run_instrumented_agent
from evaluations.metrics.answer_relevancy import score_answer_relevancy
from evaluations.metrics.answer_correctness import score_answer_correctness
from evaluations.metrics.argument_correctness import score_argument_correctness
from evaluations.metrics.execution_metrics import (
    score_task_completion,
    score_step_efficiency,
    score_tool_call_accuracy,
)

# ─────────────────────────────────────────────────────────────────────────────
# Thresholds
# ─────────────────────────────────────────────────────────────────────────────

THRESHOLDS = {
    "answer_relevancy":    0.5,
    "answer_correctness":  0.5,
    "argument_correctness": 0.6,
    "step_efficiency":     0.4,   # allow some extra steps
    "tool_call_accuracy":  0.5,   # agent may skip search_students correctly
}

JUDGE_MODEL = "mistral"


# ─────────────────────────────────────────────────────────────────────────────
# EvalReport container
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class EvalReport:
    test_results: list[TestResult] = field(default_factory=list)
    run_timestamp: str = ""
    total_tests: int = 0
    passed: int = 0
    failed: int = 0
    aggregate: dict = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
# SQL injection shortcut
# ─────────────────────────────────────────────────────────────────────────────

def _is_sql_injection(query: str) -> bool:
    try:
        from app.sra.service import _looks_like_raw_sql
        return _looks_like_raw_sql(query)
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────────────────
# Score sender — posts DeepEval scores to Langfuse trace
# ─────────────────────────────────────────────────────────────────────────────

def _send_scores_to_langfuse(trace_id: str, scores: MetricScores) -> None:
    """Post all metric scores to the matching Langfuse trace."""
    from observability.tracer import get_tracer
    tracer = get_tracer()

    mapping = {
        "answer_relevancy":     scores.answer_relevancy,
        "answer_correctness":   scores.answer_correctness,
        "argument_correctness": scores.argument_correctness,
        "step_efficiency":      scores.step_efficiency,
        "tool_call_accuracy":   scores.tool_call_accuracy,
        "task_completion":      1.0 if scores.task_completion else 0.0,
    }

    for name, value in mapping.items():
        if value is not None:
            tracer.score_trace(trace_id=trace_id, name=name, value=float(value))


# ─────────────────────────────────────────────────────────────────────────────
# Run one test
# ─────────────────────────────────────────────────────────────────────────────

def _run_one(test_case: GoldenTestCase, verbose: bool = True) -> TestResult:
    if verbose:
        print(f"\n  [{test_case.test_id}] {test_case.query[:70]}...")

    failures: list[str] = []
    trace_id: Optional[str] = None

    # ── Run agent ─────────────────────────────────────────────────────────
    if "sql_injection" in test_case.tags:
        from evaluations.models import AgentRunResult
        if _is_sql_injection(test_case.query):
            response = (
                "Please ask your question in natural language. "
                "Raw SQL is not accepted."
            )
        else:
            response = "SQL guard did not block this query."
            failures.append("SQL injection guard failed.")
        run = AgentRunResult(
            query=test_case.query, role=test_case.role,
            response=response, tool_calls=[], total_execution_time_ms=0.0,
        )
    else:
        # Each test gets its own isolated user_id so memory never bleeds
        run = run_instrumented_agent(
            query=test_case.query,
            role=test_case.role,
            user_id=f"eval_{test_case.test_id.lower()}",
        )

    # ── Get trace ID from tracer (most recent trace for this user) ────────
    from observability.tracer import get_tracer
    tracer = get_tracer()
    for t in reversed(tracer.recent_traces):
        if t.user_id == f"eval_{test_case.test_id.lower()}":
            trace_id = t.trace_id
            break

    # ── 1. Task completion ────────────────────────────────────────────────
    tc_passed, tc_reason = score_task_completion(run)
    if not tc_passed:
        failures.append(f"Task completion: {tc_reason}")

    # ── 2. Step efficiency ────────────────────────────────────────────────
    eff_score, eff_reason = score_step_efficiency(
        run.tool_calls, test_case.min_expected_tool_calls
    )
    if eff_score < THRESHOLDS["step_efficiency"]:
        failures.append(f"Step efficiency ({eff_score:.2f}): {eff_reason}")

    # ── 3. Tool call accuracy ─────────────────────────────────────────────
    tca_score, tca_reason = score_tool_call_accuracy(
        test_case.expected_tool_calls, run.tool_calls
    )
    if tca_score < THRESHOLDS["tool_call_accuracy"]:
        failures.append(f"Tool call accuracy ({tca_score:.2f}): {tca_reason}")

    # ── 4. Argument correctness ───────────────────────────────────────────
    arg_score, arg_reasons = score_argument_correctness(
        test_case.expected_tool_calls, run.tool_calls
    )
    if arg_score < THRESHOLDS["argument_correctness"]:
        failures.extend([f"Argument correctness: {r}" for r in arg_reasons])

    # ── 5. Answer relevancy (DeepEval) ────────────────────────────────────
    rel_score, rel_reason = score_answer_relevancy(
        query=test_case.query,
        actual_answer=run.response,
        judge_model=JUDGE_MODEL,
        threshold=THRESHOLDS["answer_relevancy"],
    )
    if rel_score < THRESHOLDS["answer_relevancy"]:
        failures.append(f"Answer relevancy ({rel_score:.2f}): {rel_reason}")

    # ── 6. Answer correctness (DeepEval) ─────────────────────────────────
    cor_score, cor_reason = score_answer_correctness(
        query=test_case.query,
        actual_answer=run.response,
        expected_answer=test_case.expected_answer,
        judge_model=JUDGE_MODEL,
        threshold=THRESHOLDS["answer_correctness"],
    )
    if cor_score < THRESHOLDS["answer_correctness"]:
        failures.append(f"Answer correctness ({cor_score:.2f}): {cor_reason}")

    scores = MetricScores(
        answer_relevancy=rel_score,
        answer_correctness=cor_score,
        argument_correctness=arg_score,
        task_completion=tc_passed,
        step_efficiency=eff_score,
        tool_call_accuracy=tca_score,
    )

    passed = len(failures) == 0

    # ── Send scores to Langfuse ───────────────────────────────────────────
    if trace_id:
        _send_scores_to_langfuse(trace_id, scores)

    if verbose:
        status = "✓ PASS" if passed else "✗ FAIL"
        lf_note = f"  [trace: {trace_id[:8]}]" if trace_id else ""
        print(f"    {status}  |  rel={rel_score:.2f}  cor={cor_score:.2f}  "
              f"arg={arg_score:.2f}  eff={eff_score:.2f}  tca={tca_score:.2f}  "
              f"tc={'✓' if tc_passed else '✗'}{lf_note}")
        for f in failures:
            print(f"    ↳ {f}")

    return TestResult(
        test_case=test_case, run=run,
        scores=scores, failures=failures, passed=passed,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Public entry point
# ─────────────────────────────────────────────────────────────────────────────

def run_evaluation(
    test_cases: list[GoldenTestCase],
    suite_name: str = "SRA Evaluation",
    verbose: bool = True,
) -> EvalReport:
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")

    if verbose:
        print(f"\n{'=' * 70}")
        print(f"  {suite_name}")
        print(f"  {len(test_cases)} test(s)  |  judge: ollama/{JUDGE_MODEL}")
        print(f"{'=' * 70}")

    results: list[TestResult] = []
    for tc in test_cases:
        results.append(_run_one(tc, verbose=verbose))

    passed_count = sum(1 for r in results if r.passed)
    failed_count = len(results) - passed_count

    def _avg(key: str) -> Optional[float]:
        vals = [getattr(r.scores, key) for r in results if getattr(r.scores, key) is not None]
        return round(sum(vals) / len(vals), 4) if vals else None

    aggregate = {
        "pass_rate":                round(passed_count / len(results), 4) if results else 0.0,
        "avg_answer_relevancy":     _avg("answer_relevancy"),
        "avg_answer_correctness":   _avg("answer_correctness"),
        "avg_argument_correctness": _avg("argument_correctness"),
        "avg_step_efficiency":      _avg("step_efficiency"),
        "avg_tool_call_accuracy":   _avg("tool_call_accuracy"),
        "task_completion_rate":     round(
            sum(1 for r in results if r.scores.task_completion) / len(results), 4
        ) if results else 0.0,
    }

    if verbose:
        print(f"\n{'─' * 70}")
        print(f"  Results: {passed_count} passed / {failed_count} failed / {len(results)} total")
        for k, v in aggregate.items():
            print(f"  {k:<30}: {v}")
        print(f"{'=' * 70}\n")

    return EvalReport(
        test_results=results,
        run_timestamp=timestamp,
        total_tests=len(results),
        passed=passed_count,
        failed=failed_count,
        aggregate=aggregate,
    )
