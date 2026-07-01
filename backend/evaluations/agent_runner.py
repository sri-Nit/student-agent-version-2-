"""
evaluations/agent_runner.py
============================
Instrumented wrapper around run_sra_agent that captures:
  - tool names called
  - tool arguments
  - tool outputs
  - number of tool calls
  - execution order
  - per-tool execution time
  - total execution time

The original agent.py is NOT modified — we monkey-patch _execute_tool
before each eval run and restore it afterwards.
"""

import sys
import os
import time
from typing import Optional

# Ensure backend root is on the path so app.* imports work
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from evaluations.models import AgentRunResult, ToolCallTrace

import app.agent.agent as _agent_module


def run_instrumented_agent(
    query: str,
    role: str,
    user_id: str = "eval_user",
) -> AgentRunResult:
    """
    Run the SRA agent with full instrumentation.
    Captures every tool call (name, args, output, time) without
    modifying the original agent code.
    """
    captured_calls: list[ToolCallTrace] = []
    step_counter = [0]

    # ── Save reference to the original _execute_tool ──────────────────────
    _original_execute_tool = _agent_module._execute_tool

    def _instrumented_execute_tool(
        tool_name: str,
        tool_args: dict,
        role: str,
        tool_call_id: str,
    ):
        t_start = time.perf_counter()
        tool_msg = _original_execute_tool(tool_name, tool_args, role, tool_call_id)
        elapsed_ms = (time.perf_counter() - t_start) * 1000

        captured_calls.append(ToolCallTrace(
            step=step_counter[0],
            tool_name=tool_name,
            tool_args=tool_args,
            tool_output=tool_msg.content,
            execution_time_ms=round(elapsed_ms, 2),
        ))
        step_counter[0] += 1
        return tool_msg

    # ── Patch → run → restore ─────────────────────────────────────────────
    _agent_module._execute_tool = _instrumented_execute_tool
    total_start = time.perf_counter()
    error: Optional[str] = None
    response = ""

    try:
        response = _agent_module.run_sra_agent(query, role=role, user_id=user_id)
    except Exception as exc:
        error = str(exc)
        response = "Agent raised an exception during evaluation."
    finally:
        _agent_module._execute_tool = _original_execute_tool

    total_ms = round((time.perf_counter() - total_start) * 1000, 2)

    return AgentRunResult(
        query=query,
        role=role,
        response=response,
        tool_calls=captured_calls,
        total_execution_time_ms=total_ms,
        error=error,
    )
