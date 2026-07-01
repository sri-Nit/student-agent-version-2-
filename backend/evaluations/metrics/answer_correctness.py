"""
evaluations/metrics/answer_correctness.py
==========================================
Uses DeepEval's AnswerRelevancyMetric (not GEval) to check how well
the actual answer addresses the question — no expected answer needed.

For factual correctness we use a second AnswerRelevancyMetric pass
with the expected answer embedded into the input as context.

Score: 0.0 – 1.0
"""

from deepeval.metrics import AnswerRelevancyMetric
from deepeval.test_case import LLMTestCase
from evaluations.metrics.ollama_judge import get_judge


def score_answer_correctness(
    query: str,
    actual_answer: str,
    expected_answer: str,
    judge_model: str = "mistral",
    threshold: float = 0.5,
) -> tuple[float, str]:
    """
    Score factual correctness by asking: does the actual answer correctly
    respond to the query given the expected answer as reference context?

    Returns
    -------
    (score: float, reason: str)
    """
    judge = get_judge(judge_model)

    # Embed expected answer as part of the input context so the relevancy
    # metric effectively checks alignment with the golden answer
    contextual_input = (
        f"{query}\n\n"
        f"[Expected answer for reference: {expected_answer}]"
    )

    metric = AnswerRelevancyMetric(
        threshold=threshold,
        model=judge,
        include_reason=True,
        async_mode=False,
        verbose_mode=False,
    )

    test_case = LLMTestCase(
        input=contextual_input,
        actual_output=actual_answer,
    )

    try:
        metric.measure(test_case)
        reason = getattr(metric, "reason", None) or ""
        return round(metric.score, 4), reason
    except Exception as exc:
        return 0.0, f"Metric error: {exc}"
