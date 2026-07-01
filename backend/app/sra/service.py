"""
SRA Service
===========
FastAPI entry-point for /chat. Validates the payload, rejects raw SQL
injection attempts, then hands off to the LangGraph agent.
"""

import re
from fastapi import HTTPException

from app.agent.agent_executor import normalize_role, run_agent


# ─────────────────────────────────────────────────────────────────────────────
# SQL injection guard — reject users who type raw SQL instead of a question
# ─────────────────────────────────────────────────────────────────────────────

_RAW_SQL_START = re.compile(
    r"^\s*(with|drop|alter|create|truncate)\b",
    re.IGNORECASE,
)

_SQL_SELECT_FRAGMENT = re.compile(
    r"\bselect\b[\s\S]*\bfrom\s+(\(|students\b|student_marks\b|student_gpa\b"
    r"|subjects\b|semesters\b|branches\b|users\b|academic_years\b)"
    r"|\bselect\b[\s\S]*\b(group\s+by|order\s+by|limit|where)\b"
    r"|\bselect\b[\s\S]*[,;()*]",
    re.IGNORECASE,
)

_SQL_MUTATION = re.compile(
    r"\b(update)\b[\s\S]*\bset\b"
    r"|\b(insert\s+into|delete\s+from|drop\s+table|alter\s+table"
    r"|create\s+table)\b",
    re.IGNORECASE,
)

_SQL_COMMAND = re.compile(
    r"^\s*(show\s+(tables|databases|columns|create|indexes)"
    r"|describe\s+\w+|desc\s+\w+|explain\s+select"
    r"|insert\s+into|delete\s+from|update\s+\w+\s+set)\b",
    re.IGNORECASE,
)

_NATURAL_RANDOM = re.compile(
    r"\b(select|pick|choose|get)\b\s+(?:a\s+)?random\s+students?\s+from\s+"
    r"(?:current\s+)?[1-4]\s*(?:st|nd|rd|th)?\s*[- ]?\s*year\b",
    re.IGNORECASE,
)


def _looks_like_raw_sql(query: str) -> bool:
    normalized = re.sub(r"['\"`]+", " ", query or "")
    normalized = re.sub(r"\s+", " ", normalized).strip()

    if _NATURAL_RANDOM.search(normalized):
        return False

    return bool(
        _RAW_SQL_START.search(normalized)
        or _SQL_COMMAND.search(normalized)
        or _SQL_SELECT_FRAGMENT.search(normalized)
        or _SQL_MUTATION.search(normalized)
    )


# ─────────────────────────────────────────────────────────────────────────────
# Public entry-point
# ─────────────────────────────────────────────────────────────────────────────

def ask_sra(payload: dict) -> dict:
    """Validate the /chat payload and invoke the SRA LangGraph agent."""

    query = payload.get("query")

    if not query or not str(query).strip():
        raise HTTPException(status_code=400, detail="Query is required.")

    query = str(query).strip()

    if _looks_like_raw_sql(query):
        return {
            "response": (
                "Please ask your question in natural language. "
                "Raw SQL is not accepted."
            ),
            "error": "Raw SQL input rejected.",
        }

    role = normalize_role(payload.get("role", "guest"))
    user_id = str(payload.get("username", role)).strip() or role

    return run_agent(query, role=role, user_id=user_id)
