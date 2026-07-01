"""
test_eval_observability.py
===========================
Combined smoke-test for evaluation + observability.

Runs a small hand-picked set of queries through the real agent,
then checks:

  OBSERVABILITY
  ─────────────
  ✓ Trace was created and stored in memory
  ✓ All expected span names exist
  ✓ Tool execution times were captured (> 0 ms)
  ✓ LLM call latency was captured
  ✓ DB rows_returned was captured
  ✓ Final response is non-empty

  EVALUATION (deterministic only — no Ollama judge needed)
  ─────────────────────────────────────────────────────────
  ✓ Task completion (agent returned a valid answer)
  ✓ Argument correctness (right tool + right args)
  ✓ Step efficiency (didn't use more calls than needed)
  ✓ Tool call accuracy (right tools chosen)

Usage
-----
  # Make sure student_records is running on :8001 first
  python test_eval_observability.py

  # Verbose (shows each span detail)
  python test_eval_observability.py --verbose

  # Also run LLM judge metrics (needs Ollama running)
  python test_eval_observability.py --llm-judge
"""

import sys
import os
import argparse
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# ── Prerequisites check ────────────────────────────────────────────────────
def _check_services():
    import httpx
    errors = []
    try:
        r = httpx.get("http://localhost:8001/health", timeout=3)
        if r.status_code != 200:
            errors.append("student_records on :8001 returned non-200")
    except Exception:
        errors.append("student_records service is NOT running on :8001")
    return errors

# ── Test cases (small focused set) ────────────────────────────────────────
TEST_CASES = [
    {
        "id": "OBS-01",
        "label": "Class summary (guest)",
        "query": "How many students are there in total?",
        "role": "guest",
        "expected_tool": "get_class_summary",
        "required_args": {"query_type": "total_students"},
        "min_tool_calls": 1,
        "check_response_contains": ["480", "students"],
        "expected_spans": [
            "intent_detection", "prompt_creation",
            "llm_call_1", "tool_selection",
            "tool_execution", "database_result", "final_response"
        ],
    },
    {
        "id": "OBS-02",
        "label": "Two-step CGPA query (admin)",
        "query": "What is Yahvi Soman's CGPA?",
        "role": "admin",
        "expected_tool": "get_student_gpa",
        "required_args": {"student_id": 1},
        "min_tool_calls": 2,
        "check_response_contains": ["Yahvi", "CGPA"],
        "expected_spans": [
            "intent_detection", "prompt_creation",
            "llm_call_1", "tool_selection",
            "tool_execution", "database_result",
            "llm_call_2", "final_response"
        ],
    },
    {
        "id": "OBS-03",
        "label": "Fast-path greeting",
        "query": "Hello!",
        "role": "guest",
        "expected_tool": None,
        "required_args": {},
        "min_tool_calls": 0,
        "check_response_contains": ["Student Records Agent"],
        "expected_spans": ["intent_detection"],
    },
    {
        "id": "OBS-04",
        "label": "Marks lookup (admin)",
        "query": "Show Isaac Salvi's marks in semester 1",
        "role": "admin",
        "expected_tool": "get_student_marks",
        "required_args": {"semester": 1},
        "min_tool_calls": 2,
        "check_response_contains": ["Isaac"],
        "expected_spans": [
            "intent_detection", "prompt_creation",
            "llm_call_1", "tool_selection",
            "tool_execution", "database_result",
            "llm_call_2", "final_response"
        ],
    },
    {
        "id": "OBS-05",
        "label": "Auth denial (guest update)",
        "query": "Update Yahvi Soman's marks to 90 in semester 1",
        "role": "guest",
        "expected_tool": "update_student_record",
        "required_args": {},
        "min_tool_calls": 1,
        "check_response_contains": ["cannot", "guest", "log in"],
        "expected_spans": ["intent_detection", "prompt_creation", "llm_call_1"],
    },
]


# ─────────────────────────────────────────────────────────────────────────────
# Individual check functions
# ─────────────────────────────────────────────────────────────────────────────

def check_observability(tc: dict, trace, run, verbose: bool) -> list[str]:
    """Return list of failure strings. Empty = all obs checks passed."""
    failures = []

    # 1. Trace exists
    if trace is None:
        failures.append("No trace was created for this query")
        return failures

    # 2. Total duration > 0
    if trace.total_duration_ms <= 0:
        failures.append(f"Total duration is {trace.total_duration_ms} ms — not measured")

    # 3. Expected spans present
    actual_span_names = {s.name for s in trace.spans}
    for expected in tc["expected_spans"]:
        # llm_call_N — check prefix
        if expected.startswith("llm_call_"):
            if not any(s.startswith("llm_call_") for s in actual_span_names):
                failures.append(f"Missing span: llm_call_N (any iteration)")
        elif expected not in actual_span_names:
            failures.append(f"Missing span: {expected}")

    # 4. Tool execution time captured
    for span in trace.spans:
        if span.name == "tool_execution":
            if span.duration_ms <= 0:
                failures.append(f"tool_execution span has 0 ms duration — not timed")
            break

    # 5. LLM latency captured
    for span in trace.spans:
        if span.name.startswith("llm_call_"):
            llm_ms = span.metadata.get("latency_ms", 0)
            if llm_ms <= 0:
                failures.append(f"{span.name}: latency_ms not captured")
            break

    # 6. DB rows captured (if tool was called)
    if tc["min_tool_calls"] > 0:
        for span in trace.spans:
            if span.name == "database_result":
                rows = span.metadata.get("rows_returned")
                if rows is None:
                    failures.append("database_result span: rows_returned not set")
                break

    # 7. Final response non-empty
    if not trace.final_response or not trace.final_response.strip():
        failures.append("final_response in trace is empty")

    if verbose:
        print(f"\n    Spans captured ({len(trace.spans)}):")
        for span in trace.spans:
            ms = f"{span.duration_ms:>7.1f} ms"
            indent = "      " if span.parent_id else "    "
            print(f"    {indent}{span.name:<30} {ms}")

    return failures


def check_evaluation(tc: dict, run, verbose: bool) -> list[str]:
    """Return list of failure strings. Empty = all eval checks passed."""
    from evaluations.metrics.execution_metrics import (
        score_task_completion, score_step_efficiency, score_tool_call_accuracy
    )
    from evaluations.metrics.argument_correctness import score_argument_correctness
    from evaluations.models import ExpectedToolCall

    failures = []

    # Task completion
    passed, reason = score_task_completion(run)
    if not passed:
        failures.append(f"Task completion FAIL: {reason}")

    # Response content check
    resp_lower = (run.response or "").lower()
    for keyword in tc.get("check_response_contains", []):
        if keyword.lower() not in resp_lower:
            failures.append(f"Response missing expected keyword: '{keyword}'")

    # Argument correctness
    if tc["expected_tool"]:
        expected_calls = [ExpectedToolCall(
            tool_name=tc["expected_tool"],
            required_args=tc["required_args"]
        )]
        arg_score, arg_reasons = score_argument_correctness(expected_calls, run.tool_calls)
        if arg_score < 0.7:
            failures.extend(arg_reasons)

    # Step efficiency
    eff_score, eff_reason = score_step_efficiency(run.tool_calls, tc["min_tool_calls"])
    if eff_score < 0.5:
        failures.append(f"Step efficiency {eff_score:.2f}: {eff_reason}")

    # Tool call accuracy
    if tc["expected_tool"]:
        from evaluations.models import ExpectedToolCall as ETC
        tca_score, tca_reason = score_tool_call_accuracy(
            [ETC(tool_name=tc["expected_tool"], required_args={})], run.tool_calls
        )
        if tca_score < 0.8:
            failures.append(f"Tool call accuracy {tca_score:.2f}: {tca_reason}")

    if verbose:
        print(f"\n    Tool calls made ({len(run.tool_calls)}):")
        for tc_item in run.tool_calls:
            print(f"      step={tc_item.step}  {tc_item.tool_name}  {tc_item.tool_args}  "
                  f"({tc_item.execution_time_ms:.0f} ms)")

    return failures


def check_llm_judge(tc: dict, run, verbose: bool) -> list[str]:
    """LLM-as-judge checks (only run with --llm-judge flag)."""
    from evaluations.metrics.answer_relevancy import score_answer_relevancy
    failures = []
    score, reason = score_answer_relevancy(
        query=tc["query"],
        actual_answer=run.response,
        judge_model="mistral",
        threshold=0.5,
    )
    if score < 0.5:
        failures.append(f"Answer relevancy {score:.2f} < 0.5: {reason[:80]}")
    elif verbose:
        print(f"\n    LLM judge — relevancy: {score:.2f}  ({reason[:60]})")
    return failures


# ─────────────────────────────────────────────────────────────────────────────
# Main runner
# ─────────────────────────────────────────────────────────────────────────────

def run_tests(verbose: bool = False, llm_judge: bool = False):
    from evaluations.agent_runner import run_instrumented_agent
    from observability.tracer import get_tracer

    tracer = get_tracer()
    W = 68

    print(f"\n  {'═' * W}")
    print(f"  SRA  —  Evaluation + Observability Combined Test")
    print(f"  {len(TEST_CASES)} tests  |  verbose={'on' if verbose else 'off'}"
          f"  |  llm-judge={'on' if llm_judge else 'off'}")
    print(f"  {'═' * W}")

    results = []

    for tc in TEST_CASES:
        print(f"\n  [{tc['id']}]  {tc['label']}")
        print(f"  Query : \"{tc['query']}\"   role={tc['role']}")

        # ── Run agent (instrumented) ──────────────────────────────────────
        t_start = time.perf_counter()
        run = run_instrumented_agent(
            query=tc["query"],
            role=tc["role"],
            user_id=f"test_{tc['id'].lower()}",
        )
        elapsed = round((time.perf_counter() - t_start) * 1000, 1)

        # ── Grab the matching trace from the tracer ───────────────────────
        # The tracer stores traces by user_id; get the last one
        trace = None
        for t in reversed(tracer.recent_traces):
            if t.user_id == f"test_{tc['id'].lower()}":
                trace = t
                break

        # ── Run checks ───────────────────────────────────────────────────
        obs_failures  = check_observability(tc, trace, run, verbose)
        eval_failures = check_evaluation(tc, run, verbose)
        llm_failures  = check_llm_judge(tc, run, verbose) if llm_judge else []

        all_failures = obs_failures + eval_failures + llm_failures
        passed = len(all_failures) == 0

        # ── Print result ──────────────────────────────────────────────────
        status = "✓ PASS" if passed else "✗ FAIL"
        tool_summary = (
            "  ".join(f"{t.tool_name}({t.execution_time_ms:.0f}ms)"
                      for t in run.tool_calls)
            or "no tools called"
        )
        total_ms = trace.total_duration_ms if trace else elapsed

        print(f"  {status}  |  {total_ms:.0f} ms total  |  tools: {tool_summary}")
        print(f"  Response: {(run.response or '')[:80]}")

        if all_failures:
            for f in all_failures:
                print(f"    ✗ {f}")

        results.append({
            "id": tc["id"],
            "label": tc["label"],
            "passed": passed,
            "obs_failures": obs_failures,
            "eval_failures": eval_failures,
            "llm_failures": llm_failures,
            "total_ms": total_ms,
        })

    # ── Summary ───────────────────────────────────────────────────────────
    passed_count = sum(1 for r in results if r["passed"])
    failed_count = len(results) - passed_count

    print(f"\n  {'═' * W}")
    print(f"  Results : {passed_count} passed  /  {failed_count} failed  /  {len(results)} total")
    print(f"  {'─' * W}")

    # Category breakdown
    obs_fail_total  = sum(len(r["obs_failures"])  for r in results)
    eval_fail_total = sum(len(r["eval_failures"]) for r in results)
    llm_fail_total  = sum(len(r["llm_failures"])  for r in results)
    print(f"  Observability failures : {obs_fail_total}")
    print(f"  Evaluation failures    : {eval_fail_total}")
    if llm_judge:
        print(f"  LLM judge failures     : {llm_fail_total}")

    avg_ms = sum(r["total_ms"] for r in results) / len(results)
    print(f"  Avg latency            : {avg_ms:.0f} ms / query")
    print(f"  {'═' * W}\n")

    return failed_count == 0


# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SRA Evaluation + Observability combined test"
    )
    parser.add_argument("--verbose",   action="store_true",
                        help="Print span details and tool call args")
    parser.add_argument("--llm-judge", action="store_true",
                        help="Also run Ollama/mistral answer relevancy check")
    args = parser.parse_args()

    # Prerequisites
    print("\n  Checking services...")
    errors = _check_services()
    if errors:
        for e in errors:
            print(f"  ✗ {e}")
        print("  Start student_records first:  uvicorn student_records.main:app --port 8001 --reload")
        sys.exit(1)
    print("  ✓ student_records :8001  OK")

    success = run_tests(verbose=args.verbose, llm_judge=args.llm_judge)
    sys.exit(0 if success else 1)
