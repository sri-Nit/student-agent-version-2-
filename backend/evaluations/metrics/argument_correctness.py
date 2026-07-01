"""
evaluations/metrics/argument_correctness.py
=============================================
Deterministic metric — no LLM judge needed.

Checks whether the agent called the correct tool(s) with the correct
arguments by comparing expected tool calls against the captured trace.

Score: 0.0 – 1.0
  Computed as: matched_required_args / total_required_args across all
  expected tool calls.

Also returns a list of failure reasons explaining any mismatches.
"""

from evaluations.models import ExpectedToolCall, ToolCallTrace


def score_argument_correctness(
    expected_tool_calls: list[ExpectedToolCall],
    actual_tool_calls: list[ToolCallTrace],
) -> tuple[float, list[str]]:
    """
    Compare expected tool calls against actual captured tool calls.

    Strategy
    --------
    For each expected tool call (in order):
      1. Find the first actual call with a matching tool_name.
      2. Check that every key in `required_args` is present in actual args
         and the value matches (case-insensitive for strings).
      3. Score = matched_args / total_required_args.

    Returns
    -------
    (score: float, reasons: list[str])
      score   — 0.0 to 1.0
      reasons — list of human-readable failure descriptions
    """
    if not expected_tool_calls:
        # No tool calls expected — fast path (e.g. greeting)
        if not actual_tool_calls:
            return 1.0, []
        return 0.5, ["No tool calls were expected but agent called tools."]

    reasons: list[str] = []
    total_required = 0
    matched = 0

    # Build a lookup: tool_name → list of actual calls with that name
    actual_by_name: dict[str, list[ToolCallTrace]] = {}
    for tc in actual_tool_calls:
        actual_by_name.setdefault(tc.tool_name, []).append(tc)

    for i, expected in enumerate(expected_tool_calls):
        candidates = actual_by_name.get(expected.tool_name, [])

        if not candidates:
            reasons.append(
                f"Step {i+1}: Expected tool '{expected.tool_name}' was never called. "
                f"Actual tools called: {[t.tool_name for t in actual_tool_calls] or 'none'}."
            )
            total_required += len(expected.required_args) or 1
            continue

        # Pick the best matching candidate (most required args matched)
        best_match_score = -1
        best_reasons: list[str] = []

        for candidate in candidates:
            local_matched = 0
            local_reasons: list[str] = []

            for arg_key, expected_val in expected.required_args.items():
                actual_val = candidate.tool_args.get(arg_key)
                total_required += 1

                if actual_val is None:
                    local_reasons.append(
                        f"Step {i+1} '{expected.tool_name}': "
                        f"required arg '{arg_key}' was missing from actual call."
                    )
                elif _values_match(actual_val, expected_val):
                    local_matched += 1
                else:
                    local_reasons.append(
                        f"Step {i+1} '{expected.tool_name}': "
                        f"arg '{arg_key}' expected {expected_val!r} "
                        f"but got {actual_val!r}."
                    )

            if local_matched > best_match_score:
                best_match_score = local_matched
                best_reasons = local_reasons

        matched += max(best_match_score, 0)
        reasons.extend(best_reasons)

    # Avoid division by zero for tools with no required args
    if total_required == 0:
        score = 1.0 if not reasons else 0.5
    else:
        score = round(matched / total_required, 4)

    return score, reasons


def _values_match(actual, expected) -> bool:
    """Flexible equality — handles string case, int/float coercion."""
    if isinstance(expected, str) and isinstance(actual, str):
        return expected.strip().lower() == actual.strip().lower()
    if isinstance(expected, (int, float)) and isinstance(actual, (int, float)):
        return actual == expected
    # Try coercing to the expected type
    try:
        return type(expected)(actual) == expected
    except (ValueError, TypeError):
        return str(actual).strip().lower() == str(expected).strip().lower()
