"""
Agent Executor
==============
Public entry-point called by service.py.

  run_agent(query, role, user_id)  →  { "response": str, "error": str|None }

Uses plain LangChain AgentExecutor — no LangGraph.
"""

from app.agent.agent import run_sra_agent

VALID_ROLES = {"admin", "assistant", "guest"}


def normalize_role(role: str) -> str:
    normalized = str(role or "guest").strip().lower()
    if normalized in {"free", "free_trial", "trial", "visitor"}:
        return "guest"
    return normalized if normalized in VALID_ROLES else "guest"


def run_agent(query: str, role: str = "guest", user_id: str = "user_1") -> dict:
    role = normalize_role(role)
    try:
        response = run_sra_agent(query, role=role, user_id=user_id)
        return {"response": response, "error": None}
    except Exception as exc:
        return {
            "response": "Sorry, something went wrong. Please try again.",
            "error": str(exc),
        }
