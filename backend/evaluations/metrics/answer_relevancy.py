"""
evaluations/metrics/answer_relevancy.py
=========================================
Measures how relevant the agent's actual response is to the user's query.
Uses DeepEval's AnswerRelevancyMetric with a local Ollama judge.

Compatible with DeepEval 4.x (async_mode=False for sync execution).

Score: 0.0 – 1.0
"""

from deepeval.metrics import AnswerRelevancyMetric
from deepeval.test_case import LLMTestCase

from evaluations.metrics.ollama_judge import get_judge


def score_answer_relevancy(
    query: str,
    actual_answer: str,
    judge_model: str = "mistral",
    threshold: float = 0.5,
) -> tuple[float, str]:
    """
    Score how relevant `actual_answer` is to `query`.

    Returns
    -------
    (score: float, reason: str)
    """
    judge = get_judge(judge_model)

    metric = AnswerRelevancyMetric(
        threshold=threshold,
        model=judge,
        include_reason=True,
        async_mode=False,   # run synchronously
        verbose_mode=False,
    )

    test_case = LLMTestCase(
        input=query,
        actual_output=actual_answer,
    )

    try:
        metric.measure(test_case)
        reason = getattr(metric, "reason", None) or ""
        return round(metric.score, 4), reason
    except Exception as exc:
        return 0.0, f"Metric error: {exc}"
