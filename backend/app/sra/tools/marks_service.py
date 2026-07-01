"""
SRA Tool Definitions  (v2 — HTTP client)
========================================
The LLM picks a tool and passes BUSINESS ARGUMENTS only.
Each tool makes an HTTP call to the student_records FastAPI service
(default: http://localhost:8001).  No SQL here.

Tools
-----
search_students        → GET  /students/search
get_student_profile    → GET  /students/{id}/profile
get_student_marks      → GET  /students/{id}/marks
get_student_gpa        → GET  /students/{id}/gpa
get_class_summary      → GET  /class/summary
update_student_record  → PATCH /students/{id}

Authorization
-------------
Role is injected from the authenticated session via _current_role ContextVar.
The LLM never sees or passes the role.
"""

import os
from contextvars import ContextVar
from typing import Literal, Optional

import httpx
from langchain_core.tools import tool

# ─────────────────────────────────────────────────────────────────────────────
# Base URL for the student_records service
# ─────────────────────────────────────────────────────────────────────────────

_SR_BASE = os.getenv("STUDENT_RECORDS_URL", "http://localhost:8001")

# ─────────────────────────────────────────────────────────────────────────────
# Authenticated role ContextVar — set by the agent executor, never by LLM
# ─────────────────────────────────────────────────────────────────────────────

_current_role: ContextVar[str] = ContextVar("_current_role", default="guest")

# ─────────────────────────────────────────────────────────────────────────────
# Internal HTTP helpers
# ─────────────────────────────────────────────────────────────────────────────

def _get(path: str, params: dict | None = None) -> dict:
    """Send a GET request to the student_records service."""
    url = f"{_SR_BASE}{path}"
    try:
        resp = httpx.get(url, params=params or {}, timeout=10.0)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as exc:
        return {"status": "ERROR", "message": f"HTTP {exc.response.status_code}: {exc.response.text}"}
    except httpx.RequestError as exc:
        return {"status": "ERROR", "message": f"student_records service unreachable: {exc}"}


def _patch(path: str, body: dict) -> dict:
    """Send a PATCH request to the student_records service."""
    url = f"{_SR_BASE}{path}"
    try:
        resp = httpx.patch(url, json=body, timeout=10.0)
        resp.raise_for_status()
        return resp.json()
    except httpx.HTTPStatusError as exc:
        return {"status": "ERROR", "message": f"HTTP {exc.response.status_code}: {exc.response.text}"}
    except httpx.RequestError as exc:
        return {"status": "ERROR", "message": f"student_records service unreachable: {exc}"}


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 1 — search_students
# ─────────────────────────────────────────────────────────────────────────────

@tool("search_students")
def search_students(
    name: str,
    branch: Optional[str] = None,
    year: Optional[int] = None,
    limit: int = 10,
) -> dict:
    """Find students by partial name match.

    WHEN TO USE
    -----------
    Call this IMMEDIATELY when the user mentions a student name and you need
    to identify who they mean. Do NOT ask for clarification first — search
    and return the matches, then ask if there are multiple results.

    PARAMETERS
    ----------
    name   : Partial or full student name (required).
    branch : Optional branch filter. Convert user input using these aliases:
             CSE / CS / Computer Science / Comp Sci → "Computer Science"
             ECE / EC / EEE / Electronics / Electrical → "Electronics"
             ME / Mech / Mechanical → "Mechanical"
             CE / Civil → "Civil"
    year   : Optional current year filter (1, 2, 3, or 4).
    limit  : Max results to return (default 10).

    RETURNS
    -------
    {
      "status": "OK" | "NOT_FOUND",
      "count": <int>,
      "results": [
        {"student_id": int, "name": str, "branch": str, "year": int}, ...
      ]
    }

    EXAMPLES
    --------
    "find Priya in CSE"         → search_students(name="Priya", branch="CSE")
    "search for Rahul 2nd year" → search_students(name="Rahul", year=2)
    "who is Bhavana Pandey?"    → search_students(name="Bhavana Pandey")
    """
    params: dict = {"name": name, "limit": limit}
    if branch:
        params["branch"] = branch
    if year is not None:
        params["year"] = year

    return _get("/students/search", params)


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 2 — get_student_profile
# ─────────────────────────────────────────────────────────────────────────────

@tool("get_student_profile")
def get_student_profile(
    student_id: int,
    detail_level: Literal["basic_info", "summary", "cgpa", "full_history"],
) -> dict:
    """Get a student's profile and academic overview by student ID.

    WHEN TO USE
    -----------
    Call IMMEDIATELY when a numeric student ID is given. If only a name is
    given, call search_students first to resolve the ID.

    PARAMETERS
    ----------
    student_id   : Numeric student ID (required).
    detail_level : What to return — choose ONE:
      "basic_info"   → name, father_name, address, pronouns, branch, year.
                       USE FOR: address, where does he live, father name,
                                who is student X, basic details.
      "summary"      → name, branch, year, CGPA, all semester GPAs.
                       USE FOR: summarize, overall performance.
      "cgpa"         → name, CGPA only.
                       USE FOR: what is his CGPA, CGPA of student N.
      "full_history" → name, branch, year, CGPA, all subjects + marks
                       across every semester.
                       USE FOR: full academic history, all marks and GPA.

    NOT STORED (say unavailable, do not call tools): email, phone, DOB.

    EXAMPLES
    --------
    "show details for student 5"    → get_student_profile(5, "summary")
    "what is student 10's CGPA?"    → get_student_profile(10, "cgpa")
    "full academic history of ID 3" → get_student_profile(3, "full_history")
    "where does student 12 live?"   → get_student_profile(12, "basic_info")
    """
    return _get(f"/students/{student_id}/profile", {"detail_level": detail_level})


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 3 — get_student_marks
# ─────────────────────────────────────────────────────────────────────────────

@tool("get_student_marks")
def get_student_marks(
    student_id: int,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
) -> dict:
    """Get subject-wise marks for a student.

    WHEN TO USE
    -----------
    Use when the question is about marks or scores for a specific student.
    Resolve the student name to an ID with search_students first if needed.

    PARAMETERS
    ----------
    student_id : Numeric student ID (required).
    semester   : Optional — filter by semester number (1–8).
                 Year mapping: Year1=Sem1-2, Year2=Sem3-4, Year3=Sem5-6, Year4=Sem7-8.
    subject    : Optional — partial subject name to filter results.

    RETURNS
    -------
    {
      "status": "OK" | "NOT_FOUND",
      "student_name": str,
      "marks": [
        {"semester": int, "subject": str, "marks": int}, ...
      ]
    }

    EXAMPLES
    --------
    "What are Isaac's marks in sem 1?"
        → get_student_marks(student_id=42, semester=1)
    "Show all marks for student 7"
        → get_student_marks(student_id=7)
    "What did she score in Data Structures?"
        → get_student_marks(student_id=<resolved_id>, subject="Data Structures")
    """
    params: dict = {}
    if semester is not None:
        params["semester"] = semester
    if subject:
        params["subject"] = subject

    return _get(f"/students/{student_id}/marks", params)


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 4 — get_student_gpa
# ─────────────────────────────────────────────────────────────────────────────

@tool("get_student_gpa")
def get_student_gpa(
    student_id: int,
    semester: Optional[int] = None,
) -> dict:
    """Get semester GPA or overall CGPA for a specific student.

    WHEN TO USE
    -----------
    Use when the question is about GPA or CGPA for a specific student.
    Resolve the name to an ID with search_students first if needed.

    PARAMETERS
    ----------
    student_id : Numeric student ID (required).
    semester   : Optional — return GPA for this semester only (1–8).
                 Omit to return all semester GPAs + overall CGPA.

    RETURNS
    -------
    Without semester filter:
    {
      "status": "OK",
      "student_name": str,
      "cgpa": float,
      "semester_gpas": [{"semester": int, "gpa": float}, ...]
    }

    With semester filter:
    {
      "status": "OK",
      "student_name": str,
      "semester": int,
      "gpa": float
    }

    EXAMPLES
    --------
    "What is student 7's CGPA?"     → get_student_gpa(student_id=7)
    "Her sem 3 GPA"                 → get_student_gpa(student_id=<id>, semester=3)
    "All semester GPAs for Arjun"   → get_student_gpa(student_id=<id>)
    """
    params: dict = {}
    if semester is not None:
        params["semester"] = semester

    return _get(f"/students/{student_id}/gpa", params)


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 5 — get_class_summary
# ─────────────────────────────────────────────────────────────────────────────

@tool("get_class_summary")
def get_class_summary(
    query_type: Literal[
        "total_students",
        "top_marks",
        "top_cgpa",
        "average_marks",
        "average_cgpa",
        "subject_list",
        "branch_list",
    ],
    branch: Optional[str] = None,
    year: Optional[int] = None,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
    top_n: int = 5,
) -> dict:
    """Get aggregate statistics or top-performers across the whole class.

    WHEN TO USE
    -----------
    Use for class-wide questions — not about one specific named student.
    Also use for "who got highest" questions (returns name + value).

    PARAMETERS
    ----------
    query_type : What to compute — choose ONE:
      "total_students" → count of students, optionally filtered by branch/year.
      "top_marks"      → top_n students by highest marks, filtered by semester.
      "top_cgpa"       → top_n students by CGPA, filtered by branch/year.
      "average_marks"  → average marks, filtered by branch/year/semester.
      "average_cgpa"   → average CGPA, filtered by branch/year.
      "subject_list"   → all subjects for a branch/semester.
      "branch_list"    → all branch names.

    branch   : Optional — filter by branch (use aliases: CSE, ECE, ME, CE).
    year     : Optional — filter by current_year (1–4).
    semester : Optional — filter by semester number (1–8).
    subject  : Optional — partial subject name filter (for top_marks).
    top_n    : Number of top results (default 5, max 20).

    EXAMPLES
    --------
    "How many students are in CSE?"
        → get_class_summary(query_type="total_students", branch="CSE")
    "Who got the highest marks in sem 1?"
        → get_class_summary(query_type="top_marks", semester=1, top_n=1)
    "Top 5 students by CGPA in Mechanical 2nd year"
        → get_class_summary(query_type="top_cgpa", branch="ME", year=2, top_n=5)
    "Average CGPA in Electronics?"
        → get_class_summary(query_type="average_cgpa", branch="ECE")
    "List all subjects in semester 3"
        → get_class_summary(query_type="subject_list", semester=3)
    """
    params: dict = {"query_type": query_type, "top_n": top_n}
    if branch:
        params["branch"] = branch
    if year is not None:
        params["year"] = year
    if semester is not None:
        params["semester"] = semester
    if subject:
        params["subject"] = subject

    return _get("/class/summary", params)


# ─────────────────────────────────────────────────────────────────────────────
# TOOL 6 — update_student_record
# ─────────────────────────────────────────────────────────────────────────────

@tool("update_student_record")
def update_student_record(
    student_id: int,
    field: Literal["marks", "gpa", "name", "father_name", "address", "pronouns"],
    value: str,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
) -> dict:
    """Update a student record. Role is enforced by the backend session.

    WHEN TO USE
    -----------
    Use ONLY when the user explicitly asks to update, change, correct, or set
    a value. Never use for reads.

    PARAMETERS
    ----------
    student_id : Numeric student ID (required). Resolve name → ID with
                 search_students first.
    field      : What to update — choose ONE:
      "marks"       → Update subject marks (admin only).
                      Requires: subject (partial name), semester.
      "gpa"         → Update semester GPA (admin only).
                      Requires: semester.
      "name"        → Update student's name (assistant only).
      "father_name" → Update father's name (assistant only).
      "address"     → Update home address (assistant only).
      "pronouns"    → Update pronouns (assistant only).
    value      : The new value as a string. For marks/gpa use numeric string.
    semester   : Required for field="marks" or field="gpa".
    subject    : Required for field="marks". Partial subject name.

    RETURNS
    -------
    { "status": "OK" | "ERROR", "rows_affected": int }

    EXAMPLES
    --------
    "Update Isaac's Programming in C marks to 95 in sem 1"
        → update_student_record(42, "marks", "95", semester=1, subject="Programming in C")
    "Set student 7's sem 3 GPA to 3.8"
        → update_student_record(7, "gpa", "3.8", semester=3)
    "Change student 12's address to '99 Main St, Mumbai'"
        → update_student_record(12, "address", "99 Main St, Mumbai")
    """
    role = _current_role.get()

    body: dict = {"role": role, "field": field, "value": value}
    if semester is not None:
        body["semester"] = semester
    if subject:
        body["subject"] = subject

    return _patch(f"/students/{student_id}", body)


# ─────────────────────────────────────────────────────────────────────────────
# Toolkit export
# ─────────────────────────────────────────────────────────────────────────────

SRA_TOOLS = [
    search_students,
    get_student_profile,
    get_student_marks,
    get_student_gpa,
    get_class_summary,
    update_student_record,
]
