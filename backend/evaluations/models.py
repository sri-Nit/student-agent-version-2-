"""
evaluations/models.py
=====================
Shared dataclasses used across the entire evaluation pipeline.
All test cases, tool call records, and metric results are typed here.
"""

from dataclasses import dataclass, field
from typing import Any, Optional


# ─────────────────────────────────────────────────────────────────────────────
# Tool call trace — captured during agent execution
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ToolCallTrace:
    """Single tool invocation captured during an agent run."""
    step: int                          # Invocation order (0-based)
    tool_name: str
    tool_args: dict
    tool_output: Any
    execution_time_ms: float           # Time for this specific tool call


# ─────────────────────────────────────────────────────────────────────────────
# Agent run result — the full trace of a single query execution
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class AgentRunResult:
    """Complete result of running the agent on one query."""
    query: str
    role: str
    response: str                          # Final plain-English answer
    tool_calls: list[ToolCallTrace] = field(default_factory=list)
    total_execution_time_ms: float = 0.0
    error: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# Expected tool call — used in golden tests for argument correctness
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class ExpectedToolCall:
    """What tool + args the agent should call for a given query."""
    tool_name: str
    required_args: dict        # Args that MUST match (subset check)
    optional_args: dict = field(default_factory=dict)


# ─────────────────────────────────────────────────────────────────────────────
# Golden test case
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class GoldenTestCase:
    """A single evaluation test case with input, expected output, and tool calls."""
    test_id: str
    category: str                          # e.g. "marks", "gpa", "update", "class_summary"
    query: str
    role: str
    expected_answer: str                   # Golden reference answer
    expected_tool_calls: list[ExpectedToolCall] = field(default_factory=list)
    min_expected_tool_calls: int = 1       # For step efficiency
    tags: list[str] = field(default_factory=list)  # e.g. ["negative", "auth"]


# ─────────────────────────────────────────────────────────────────────────────
# Per-metric scores
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class MetricScores:
    answer_relevancy: Optional[float] = None       # 0.0 – 1.0  (DeepEval)
    answer_correctness: Optional[float] = None     # 0.0 – 1.0  (DeepEval)
    argument_correctness: Optional[float] = None   # 0.0 – 1.0  (deterministic)
    task_completion: Optional[bool] = None         # Pass / Fail
    step_efficiency: Optional[float] = None        # actual / expected (≤1.0 is good)
    tool_call_accuracy: Optional[float] = None     # correct tool names / total expected


# ─────────────────────────────────────────────────────────────────────────────
# Single test result
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class TestResult:
    """Evaluation result for one golden test case."""
    test_case: GoldenTestCase
    run: AgentRunResult
    scores: MetricScores
    failures: list[str] = field(default_factory=list)   # Human-readable failure reasons
    passed: bool = False
