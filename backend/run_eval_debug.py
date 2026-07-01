"""Run eval with --no-llm and print raw failure reasons per test."""
import sys, os
sys.path.insert(0, '.')
os.environ['PYTHONIOENCODING'] = 'utf-8'

from evaluations.golden_tests.student_tests import STUDENT_TESTS
from evaluations.golden_tests.general_queries import GENERAL_QUERY_TESTS
from evaluations.golden_tests.edge_cases import EDGE_CASE_TESTS
from evaluations.agent_runner import run_instrumented_agent
from evaluations.metrics.argument_correctness import score_argument_correctness
from evaluations.metrics.execution_metrics import (
    score_task_completion, score_step_efficiency, score_tool_call_accuracy
)
from evaluations.metrics.execution_metrics import _FAILURE_PHRASES

all_tests = STUDENT_TESTS + GENERAL_QUERY_TESTS + EDGE_CASE_TESTS
passed = 0
failed = 0

for tc in all_tests:
    run = run_instrumented_agent(tc.query, role=tc.role, user_id=f"debug_{tc.test_id.lower()}")

    tc_ok, tc_reason = score_task_completion(run)
    eff, eff_r = score_step_efficiency(run.tool_calls, tc.min_expected_tool_calls)
    tca, tca_r = score_tool_call_accuracy(tc.expected_tool_calls, run.tool_calls)
    arg, arg_reasons = score_argument_correctness(tc.expected_tool_calls, run.tool_calls)

    failures = []
    if not tc_ok: failures.append(f"TC: {tc_reason}")
    if eff < 0.5: failures.append(f"EFF {eff:.2f}: {eff_r}")
    if tca < 0.8: failures.append(f"TCA {tca:.2f}: {tca_r}")
    if arg < 0.7: failures.extend(arg_reasons)

    status = "PASS" if not failures else "FAIL"
    if failures: failed += 1
    else: passed += 1

    tools_called = [t.tool_name for t in run.tool_calls]
    print(f"[{tc.test_id}] {status}  tools={tools_called}  eff={eff:.2f}  tca={tca:.2f}  arg={arg:.2f}")
    print(f"  Q: {tc.query[:70]}")
    print(f"  A: {run.response[:80]}")
    for f in failures:
        print(f"  FAIL: {f}")
    print()

print(f"TOTAL: {passed} passed / {failed} failed / {len(all_tests)} tests")
