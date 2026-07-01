"""
SRA Agent  —  plain LangChain tool-calling loop with full observability
=======================================================================
Compatible with langchain-core >= 0.3  (tested on 1.4.8).

Trace spans emitted per request
---------------------------------
  intent_detection    — fast-path check, role, user context
  prompt_creation     — system prompt assembly, context snapshot
  llm_call_N          — each LLM invocation (model, tokens, latency)
    tool_selection_N  — tool name + args chosen by the LLM
  tool_execution      — HTTP call to student_records service
  final_response      — assembled answer + total steps
"""

import ast
import re
import time
from typing import Optional

from langchain_core.messages import (
    AIMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)

try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

from app.memory.student_context import (
    describe_context,
    save_context,
    save_recent_students,
)
from app.sra.tools.marks_service import SRA_TOOLS, _current_role
from observability.tracer import get_tracer

# ─────────────────────────────────────────────────────────────────────────────
# LLM with tools bound
# ─────────────────────────────────────────────────────────────────────────────

_llm = ChatOllama(model="qwen2.5:7b", temperature=0)
_llm_with_tools = _llm.bind_tools(SRA_TOOLS)
_tool_map = {t.name: t for t in SRA_TOOLS}

# ─────────────────────────────────────────────────────────────────────────────
# Regex fast-path helpers
# ─────────────────────────────────────────────────────────────────────────────

_GREETING = re.compile(
    r"^\s*(hi|hello|hey|howdy|good\s+(morning|afternoon|evening)|what'?s?\s+up)\b",
    re.IGNORECASE,
)
_HELP_Q = re.compile(
    r"^\s*(help|what\s+can\s+you\s+do|what\s+do\s+you\s+know|how\s+do\s+(i\s+)?use)",
    re.IGNORECASE,
)
_MEMORY_Q = re.compile(
    r"\b("
    r"(who|sho)\s+(are|r)\s+we\s+(talking|taking|speaking)\s+about"
    r"|(who|sho)\s+am\s+i\s+(talking|taking|speaking)\s+about"
    r"|current\s+student|last\s+student"
    r")\b",
    re.IGNORECASE,
)
_SEMESTER_RE = re.compile(
    r"\b(?:([1-8])\s*(?:st|nd|rd|th)?\s*(?:sem|semester))"
    r"|(?:(?:sem|semester)\s*([1-8]))\b",
    re.IGNORECASE,
)
_YEAR_RE = re.compile(
    r"\b(?:([1-4])\s*(?:st|nd|rd|th)?\s*year|year\s*([1-4]))\b",
    re.IGNORECASE,
)


def _sem(text: str) -> Optional[int]:
    m = _SEMESTER_RE.search(text or "")
    return int(m.group(1) or m.group(2)) if m else None


def _year_num(text: str) -> Optional[int]:
    m = _YEAR_RE.search(text or "")
    return int(m.group(1) or m.group(2)) if m else None


# ─────────────────────────────────────────────────────────────────────────────
# Fast-path (no LLM needed)
# ─────────────────────────────────────────────────────────────────────────────

def _fast_path(query: str, user_id: str) -> Optional[str]:
    if _GREETING.match(query):
        return (
            "Hello! I'm the Student Records Agent. "
            "Ask me about student marks, GPA, profiles, or class summaries."
        )
    if _HELP_Q.match(query):
        return (
            "I can help you with:\n"
            "• Finding students by name or branch\n"
            "• Student profiles (name, branch, year, address)\n"
            "• Subject-wise marks for a student\n"
            "• Semester GPA or overall CGPA\n"
            "• Class summaries (counts, averages, top performers)\n"
            "• Updating marks or GPA (admin) / personal details (assistant)\n\n"
            "Just ask in plain English!"
        )
    if _MEMORY_Q.search(query):
        return describe_context(user_id)
    return None


# ─────────────────────────────────────────────────────────────────────────────
# System prompt
# ─────────────────────────────────────────────────────────────────────────────

_SYSTEM_TEMPLATE = """\
You are the Student Records Agent (SRA).
Answer questions about students, marks, GPA, and class summaries by calling tools.
You do NOT write SQL. The tools handle all database queries.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
MANDATORY RULE — READ THIS FIRST
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
NEVER call get_student_profile, get_student_marks, get_student_gpa,
or update_student_record with student_id=None or student_id=0.

If the user gives a NAME (not a numeric ID):
  STEP 1 → call search_students(name="...") to get the student_id
  STEP 2 → use that student_id in the next tool call

If the user gives a numeric ID directly → skip search_students, use the ID.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
TOOL GUIDE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
search_students(name, branch=None, year=None)
  → Use when: user mentions a student name and you do NOT have a numeric ID yet.
  → Returns: list of matches with student_id, name, branch, year.

get_student_profile(student_id, detail_level)
  → Use when: you already have a numeric student_id.
  → detail_level: "basic_info" | "summary" | "cgpa" | "full_history"
  → NEVER call without a real integer student_id.

get_student_marks(student_id, semester=None, subject=None)
  → Use when: question is about marks/scores for a specific student.
  → NEVER call without a real integer student_id.

get_student_gpa(student_id, semester=None)
  → Use when: question is about GPA or CGPA for a specific student.
  → NEVER call without a real integer student_id.

get_class_summary(query_type, branch=None, year=None, semester=None, top_n=5)
  → Use when: class-wide question (counts, averages, top performers, subject lists).
  → query_type: "total_students"|"top_marks"|"top_cgpa"|"average_marks"|
                "average_cgpa"|"subject_list"|"branch_list"

update_student_record(student_id, field, value, semester=None, subject=None)
  → Use when: user explicitly asks to update/change/set a value.
  → NEVER call without a real integer student_id.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
EXAMPLES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"What is Yahvi Soman's CGPA?"
  → search_students(name="Yahvi Soman")          [gets student_id=1]
  → get_student_gpa(student_id=1)                [gets CGPA]

"What is student 5's CGPA?"
  → get_student_gpa(student_id=5)                [ID given directly, no search needed]

"Show marks for Rahul in sem 2"
  → search_students(name="Rahul")                [gets student_id]
  → get_student_marks(student_id=X, semester=2)  [gets marks]

"How many students in CSE?"
  → get_class_summary(query_type="total_students", branch="Computer Science")

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
BRANCH ALIASES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CSE / CS → "Computer Science"
ECE / EEE / Electronics → "Electronics"
ME / Mech → "Mechanical"
CE / Civil → "Civil"

YEAR ↔ SEMESTER: Year1=Sem1-2, Year2=Sem3-4, Year3=Sem5-6, Year4=Sem7-8

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
AUTHORIZATION (current user role: {role})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
admin     → read all + update marks/GPA
assistant → read all + update personal details (name, address, pronouns)
guest     → class-wide aggregates only (no individual student data)

Do NOT pass a role argument to any tool. The backend enforces it automatically.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CONVERSATION CONTEXT
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
{context}
Use this to resolve pronouns (her/his/they) and references like
"same student", "last semester" without asking the user again.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
RESPONSE RULES
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
1. Plain English only — no SQL, no JSON, no column names.
2. Marks  → "[Name] scored [X] in [Subject] (Semester [N])."
3. GPA    → "[Name]'s CGPA is [X]." or "Semester [N] GPA: [X]."
4. Lists  → name + value, one per line.
5. Empty  → say no records found, suggest a different filter.
6. Update → "Done — [N] record(s) updated."
7. Keep answers concise and focused.
"""


# ─────────────────────────────────────────────────────────────────────────────
# Tool executor with role injection + timing
# ─────────────────────────────────────────────────────────────────────────────

def _execute_tool(tool_name: str, tool_args: dict, role: str, tool_call_id: str) -> ToolMessage:
    """Run one tool call, injecting the authenticated role via ContextVar."""
    tool = _tool_map.get(tool_name)
    if not tool:
        return ToolMessage(
            content=f"Unknown tool: {tool_name!r}",
            tool_call_id=tool_call_id,
            name=tool_name,
        )

    token = _current_role.set(role)
    try:
        result = tool.invoke(tool_args)
        content = str(result)
    except Exception as exc:
        content = f"Tool error: {exc}"
    finally:
        _current_role.reset(token)

    return ToolMessage(content=content, tool_call_id=tool_call_id, name=tool_name)


# ─────────────────────────────────────────────────────────────────────────────
# Memory updater
# ─────────────────────────────────────────────────────────────────────────────

def _update_memory(user_id: str, tool_result: str, query: str) -> None:
    try:
        data = ast.literal_eval(tool_result)
    except Exception:
        return

    rows: list[dict] = []
    if isinstance(data, dict):
        for key in ("results", "marks", "semester_gpas"):
            val = data.get(key)
            if isinstance(val, list):
                rows = val
                break
        if not rows:
            student_dict = data.get("student")
            if isinstance(student_dict, dict):
                rows = [student_dict]
        if not rows and "student_name" in data:
            rows = [data]
    elif isinstance(data, list):
        rows = data

    if not rows:
        return

    seen: dict = {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        sid = row.get("student_id")
        name = row.get("student_name") or row.get("name") or row.get("student")
        if sid or name:
            seen[sid or str(name).lower()] = {"student_id": sid, "student": name}

    distinct = list(seen.values())
    if distinct:
        save_recent_students(user_id, distinct)

    first = rows[0] if rows else {}
    single = len(distinct) == 1
    metric = None
    for k in first:
        kl = str(k).lower()
        if "marks" in kl:
            metric = "marks"
            break
        if "cgpa" in kl or kl in {"gpa", "cgp", "sgpa"}:
            metric = "cgpa"
            break

    save_context(
        user_id,
        student_id=first.get("student_id") if single else None,
        student=(first.get("student_name") or first.get("name") or first.get("student")) if single else None,
        subject=first.get("subject_name") or first.get("subject"),
        semester=first.get("semester_no") or first.get("semester") or _sem(query),
        year=first.get("current_year") or first.get("year") or _year_num(query),
        metric=metric,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Token estimation helper (Ollama doesn't return usage — we estimate)
# ─────────────────────────────────────────────────────────────────────────────

def _est_tokens(text: str) -> int:
    """Rough estimate: ~4 chars per token."""
    return max(1, len(text) // 4)


# ─────────────────────────────────────────────────────────────────────────────
# Main agent loop with full observability
# ─────────────────────────────────────────────────────────────────────────────

MAX_ITERATIONS = 6


def run_sra_agent(query: str, role: str, user_id: str) -> str:
    """
    Run the agent for one user turn. Returns a plain-English answer.
    Emits a full observability trace for every request.
    """
    tracer = get_tracer()

    with tracer.trace("sra_query", user_id=user_id, query=query, role=role) as trace:

        # ── SPAN 1: Intent Detection ──────────────────────────────────────
        fast_response: Optional[str] = None
        with trace.span("intent_detection") as s_intent:
            context_snapshot = describe_context(user_id)
            fast_response = _fast_path(query, user_id)

            s_intent.set("fast_path", fast_response is not None)
            s_intent.set("role", role)
            s_intent.set("user_id", user_id)
            s_intent.set("context_snapshot", context_snapshot[:120])
            if fast_response:
                s_intent.set("fast_path_type",
                    "greeting" if _GREETING.match(query)
                    else "help" if _HELP_Q.match(query)
                    else "memory_query"
                )

        if fast_response:
            trace.set("fast_path", True)
            trace.end(response=fast_response)
            return fast_response

        # ── SPAN 2: Prompt Creation ───────────────────────────────────────
        with trace.span("prompt_creation") as s_prompt:
            system_content = _SYSTEM_TEMPLATE.format(
                role=role,
                context=context_snapshot,
            )
            s_prompt.set("model", "qwen2.5:7b")
            s_prompt.set("context_length_chars", len(system_content))
            s_prompt.set("context_snapshot", context_snapshot[:120])
            s_prompt.set("estimated_prompt_tokens", _est_tokens(system_content + query))

        system_msg = SystemMessage(content=system_content)
        messages = [system_msg, HumanMessage(content=query)]

        total_tool_calls = 0
        final_answer = ""

        # ── Tool-calling loop ─────────────────────────────────────────────
        for iteration in range(MAX_ITERATIONS):

            # ── SPAN 3: LLM Call ─────────────────────────────────────────
            with trace.span(f"llm_call_{iteration + 1}") as s_llm:
                s_llm.set("model", "qwen2.5:7b")
                s_llm.set("iteration", iteration + 1)
                s_llm.set("message_count", len(messages))

                llm_start = time.perf_counter()
                ai_msg: AIMessage = _llm_with_tools.invoke(messages)
                llm_ms = round((time.perf_counter() - llm_start) * 1000, 2)

                response_text = ai_msg.content or ""
                tool_calls = getattr(ai_msg, "tool_calls", None) or []

                s_llm.set("latency_ms", llm_ms)
                s_llm.set("has_tool_calls", bool(tool_calls))
                s_llm.set("tool_call_count", len(tool_calls))
                s_llm.set("estimated_input_tokens", _est_tokens(
                    " ".join(str(m.content) for m in messages)
                ))
                s_llm.set("estimated_output_tokens", _est_tokens(
                    response_text + str(tool_calls)
                ))
                if response_text:
                    s_llm.set("response_preview", response_text[:120])

            messages.append(ai_msg)

            # ── No tool calls → final answer ──────────────────────────────
            if not tool_calls:
                final_answer = response_text or "I was unable to generate a response."

                with trace.span("final_response") as s_final:
                    s_final.set("total_tool_calls", total_tool_calls)
                    s_final.set("total_iterations", iteration + 1)
                    s_final.set("response_length", len(final_answer))
                    s_final.set("response_preview", final_answer[:120])

                trace.end(response=final_answer)
                return final_answer

            # ── Execute each tool the LLM requested ──────────────────────
            for tc in tool_calls:
                tool_name = tc["name"]
                tool_args = tc["args"]
                total_tool_calls += 1

                # ── SPAN: Tool Selection (child of llm_call) ──────────────
                with trace.span("tool_selection", parent=s_llm) as s_sel:
                    s_sel.set("tool_name", tool_name)
                    s_sel.set("tool_args", tool_args)
                    s_sel.set("iteration", iteration + 1)
                    s_sel.set("call_index", total_tool_calls)

                # ── SPAN: Tool Execution ──────────────────────────────────
                with trace.span(f"tool_execution") as s_exec:
                    s_exec.set("tool_name", tool_name)
                    s_exec.set("tool_args", tool_args)

                    tool_start = time.perf_counter()
                    tool_msg = _execute_tool(
                        tool_name=tool_name,
                        tool_args=tool_args,
                        role=role,
                        tool_call_id=tc["id"],
                    )
                    tool_ms = round((time.perf_counter() - tool_start) * 1000, 2)

                    result_str = tool_msg.content
                    is_error   = result_str.startswith("Tool error:")

                    s_exec.set("latency_ms", tool_ms)
                    s_exec.set("result_preview", result_str[:150])
                    s_exec.set("is_error", is_error)

                    # ── SPAN: SRS Service Call ────────────────────────────
                    with trace.span("srs_service_call", parent=s_exec) as s_srs:
                        s_srs.set("tool_name", tool_name)
                        s_srs.set("latency_ms", tool_ms)
                        s_srs.set("success", not is_error)

                        # ── SPAN: Database Result ─────────────────────────
                        with trace.span("database_result", parent=s_srs) as s_db:
                            # Parse result to count rows returned
                            rows_count = 0
                            try:
                                parsed = ast.literal_eval(result_str)
                                if isinstance(parsed, dict):
                                    for key in ("results", "marks", "semester_gpas",
                                                "subjects", "branches", "breakdown"):
                                        val = parsed.get(key)
                                        if isinstance(val, list):
                                            rows_count = len(val)
                                            break
                                    if rows_count == 0:
                                        rows_count = 1 if parsed.get("status") == "OK" else 0
                            except Exception:
                                pass

                            s_db.set("rows_returned", rows_count)
                            s_db.set("result_status",
                                "error" if is_error else
                                (ast.literal_eval(result_str).get("status", "OK")
                                 if not is_error else "error")
                            )

                    if is_error:
                        s_exec.end("error", result_str)

                messages.append(tool_msg)
                _update_memory(user_id, result_str, query)

        # ── Hit max iterations ────────────────────────────────────────────
        final_answer = "I reached the maximum number of steps. Please rephrase your question."

        with trace.span("final_response") as s_final:
            s_final.set("total_tool_calls", total_tool_calls)
            s_final.set("hit_max_iterations", True)
            s_final.set("response_preview", final_answer)

        trace.end(response=final_answer)
        return final_answer
