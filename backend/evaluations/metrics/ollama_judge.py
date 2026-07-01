"""
evaluations/metrics/ollama_judge.py
=====================================
DeepEval custom LLM wrapper for DeepEval 4.x that routes judge calls
to a local Ollama model (default: mistral).

DeepEval 4.x interface:
  - generate(prompt)              → str
  - a_generate(prompt)            → str  (async)
  - generate_with_schema(prompt, schema)  → schema instance
  - get_model_name()              → str
"""

from deepeval.models.base_model import DeepEvalBaseLLM


class OllamaJudge(DeepEvalBaseLLM):
    """
    Adapter so DeepEval uses a locally running Ollama model
    as its LLM judge instead of OpenAI.
    """

    def __init__(self, model: str = "mistral"):
        self.model_name = model
        try:
            from langchain_ollama import ChatOllama as _ChatOllama
        except ImportError:
            from langchain_community.chat_models import ChatOllama as _ChatOllama
        self._llm = _ChatOllama(model=model, temperature=0)

    # ── Required DeepEval 4.x interface ───────────────────────────────────

    def load_model(self):
        return self._llm

    def generate(self, prompt: str, *args, **kwargs) -> str:
        """Synchronous generation — returns plain string."""
        response = self._llm.invoke(prompt)
        return response.content if hasattr(response, "content") else str(response)

    async def a_generate(self, prompt: str, *args, **kwargs) -> str:
        """Async generation."""
        response = await self._llm.ainvoke(prompt)
        return response.content if hasattr(response, "content") else str(response)

    def generate_with_schema(self, prompt: str, schema, *args, **kwargs):
        """
        Structured output — DeepEval GEval calls this for JSON parsing.
        We use the LLM's with_structured_output if available,
        otherwise fall back to plain generate + manual parse.
        """
        try:
            structured_llm = self._llm.with_structured_output(schema)
            return structured_llm.invoke(prompt)
        except Exception:
            # Fallback: generate text and let DeepEval parse it
            text = self.generate(prompt)
            # Try to construct the schema from the raw text
            try:
                return schema.model_validate_json(text)
            except Exception:
                return schema()

    def get_model_name(self) -> str:
        return f"ollama/{self.model_name}"


# ── Singleton ─────────────────────────────────────────────────────────────────
_default_judge: OllamaJudge | None = None


def get_judge(model: str = "mistral") -> OllamaJudge:
    """Return a cached OllamaJudge instance."""
    global _default_judge
    if _default_judge is None or _default_judge.model_name != model:
        _default_judge = OllamaJudge(model=model)
    return _default_judge
