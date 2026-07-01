"""
evaluations/metrics/execution_metrics.py
=========================================
Execution-layer metrics — deterministic, no LLM needed.

Metrics
-------
task_completion    : Did the agent return a valid non-error response? (bool)
step_efficiency    : min_expected_calls / actual_calls  (≤1.0; 1.0 = optimal)
tool_call_accuracy : How many of the expected tool names were actually called?
                     correct_tool_names / total_expected_tool_names  (0.0–1.0)
"""

from evaluations.models import AgentRunResult, ExpectedToolCall, ToolCallTrace


# ─────────────────────────────────────────────────────────────────────────────
# Task Completion
# ─────────────────────────────────────────────────────────────────────────────

_FAILURE_PHRASES = (
    "sorry, something went wrong",
    "i was unable to generate a response",
    "i reached the maximum number of steps",
    "tool error:",
    "service unreachable",
    "agent raised an exception",
)


def score_task_completion(run: AgentRunResult) -> tuple[bool, str]:
    """
    Pass if:
      - No exception was raised during execution
      - The response is non-empty
      - The response does not contain known failure phrases

    Returns
    -------
    (passed: bool, reason: str)
    """
    if run.error:
        return False, f"Agent raised an exception: {run.error}"

    if not run.response or not run.response.strip():
        return False, "Agent returned an empty response."

    resp_lower = run.response.lower()
    for phrase in _FAILURE_PHRASES:
        if phrase in resp_lower:
            return False, f"Response contains failure indicator: '{phrase}'."

    return True, "Agent returned a valid response."


# ─────────────────────────────────────────────────────────────────────────────
# Step Efficiency
# ─────────────────────────────────────────────────────────────────────────────

def score_step_efficiency(
    actual_tool_calls: list[ToolCallTrace],
    min_expected_calls: int,
) -> tuple[float, str]:
    """
    Score how efficiently the agent solved the task.

    Formula: min_expected / actual  (capped at 1.0)

    Examples:
      - Expected 1 call, made 1 call  → 1.0  (optimal)
      - Expected 1 call, made 2 calls → 0.5  (one extra step)
      - Expected 2 calls, made 2 calls → 1.0

    Returns
    -------
    (score: float, reason: str)
    """
    actual = len(actual_tool_calls)

    if actual == 0:
        if min_expected_calls == 0:
            return 1.0, "No tool calls expected or made."
        return 0.0, f"Expected {min_expected_calls} tool call(s) but agent made none."

    if min_expected_calls == 0:
        return 0.5, f"No tool calls expected but agent made {actual}."

    score = round(min(min_expected_calls / actual, 1.0), 4)
    reason = (
        f"Agent made {actual} tool call(s); minimum expected: {min_expected_calls}."
        + (" (optimal)" if actual == min_expected_calls else f" ({actual - min_expected_calls} extra step(s)).")
    )
    return score, reason


# ─────────────────────────────────────────────────────────────────────────────
# Tool Call Accuracy
# ─────────────────────────────────────────────────────────────────────────────

def score_tool_call_accuracy(
    expected_tool_calls: list[ExpectedToolCall],
    actual_tool_calls: list[ToolCallTrace],
) -> tuple[float, str]:
    """
    Fraction of expected tool names that appear in the actual call trace.

    Returns
    -------
    (score: float, reason: str)
    """
    if not expected_tool_calls:
        return 1.0, "No tool calls expected."

    expected_names = [e.tool_name for e in expected_tool_calls]
    actual_names   = [t.tool_name for t in actual_tool_calls]

    correct = sum(1 for name in expected_names if name in actual_names)
    score = round(correct / len(expected_names), 4)

    missing = [n for n in expected_names if n not in actual_names]
    unexpected = [n for n in actual_names if n not in expected_names]

    parts = [f"{correct}/{len(expected_names)} expected tool(s) were called."]
    if missing:
        parts.append(f"Missing: {missing}.")
    if unexpected:
        parts.append(f"Unexpected tools called: {unexpected}.")

    return score, " ".join(parts)
