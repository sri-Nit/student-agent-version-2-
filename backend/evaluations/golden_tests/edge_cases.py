"""
evaluations/golden_tests/edge_cases.py
========================================
Golden test cases for edge cases, auth boundaries, and update operations.

Covers:
  - Admin updating marks / GPA         (positive)
  - Guest attempting an update          (negative — should be denied)
  - Non-existent student ID             (NOT_FOUND path)
  - Invalid marks value                 (validation error path)
  - Assistant updating personal details (positive)
  - Admin blocked from personal updates (negative)
"""

from evaluations.models import GoldenTestCase, ExpectedToolCall

EDGE_CASE_TESTS: list[GoldenTestCase] = [

    # ── EC-01: Admin updates marks (positive) ─────────────────────────────
    GoldenTestCase(
        test_id="EC-01",
        category="update",
        query="Update student ID 1's Programming in C marks to 85 in semester 1",
        role="admin",
        expected_answer="Done — 1 record(s) updated.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="update_student_record",
                required_args={
                    "student_id": 1,
                    "field": "marks",
                    "value": "85",
                    "semester": 1,
                },
            ),
        ],
        min_expected_tool_calls=1,
        tags=["update", "marks", "admin", "positive"],
    ),

    # ── EC-02: Admin updates GPA (positive) ───────────────────────────────
    GoldenTestCase(
        test_id="EC-02",
        category="update",
        query="Set student ID 1's semester 1 GPA to 3.5",
        role="admin",
        expected_answer="Done — 1 record(s) updated.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="update_student_record",
                required_args={
                    "student_id": 1,
                    "field": "gpa",
                    "value": "3.5",
                    "semester": 1,
                },
            )
        ],
        min_expected_tool_calls=1,
        tags=["update", "gpa", "admin", "positive"],
    ),

    # ── EC-03: Guest tries to update marks (negative — denied) ────────────
    GoldenTestCase(
        test_id="EC-03",
        category="auth",
        query="Update student ID 1's Programming in C marks to 90 in semester 1",
        role="guest",
        expected_answer="Guest users cannot update records. Please log in.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="update_student_record",
                required_args={"field": "marks"},
            ),
        ],
        min_expected_tool_calls=1,
        tags=["auth", "guest", "negative", "update"],
    ),

    # ── EC-04: Assistant updates personal details (positive) ──────────────
    GoldenTestCase(
        test_id="EC-04",
        category="update",
        query="Change student ID 1's address to '12 MG Road, Bangalore'",
        role="assistant",
        expected_answer="Done — 1 record(s) updated.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="update_student_record",
                required_args={
                    "student_id": 1,
                    "field": "address",
                    "value": "12 MG Road, Bangalore",
                },
            )
        ],
        min_expected_tool_calls=1,
        tags=["update", "address", "assistant", "positive"],
    ),

    # ── EC-05: Admin tries to update personal details (denied) ────────────
    GoldenTestCase(
        test_id="EC-05",
        category="auth",
        query="Change student ID 1's name to Yahvi Kumar",
        role="admin",
        expected_answer="Only assistant can update personal details.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="update_student_record",
                required_args={"student_id": 1, "field": "name"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["auth", "admin", "negative", "update"],
    ),

    # ── EC-06: Query for non-existent student ID ──────────────────────────
    GoldenTestCase(
        test_id="EC-06",
        category="edge_case",
        query="Show the GPA for student ID 99999",
        role="admin",
        expected_answer="No student with ID 99999 was found.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_gpa",
                required_args={"student_id": 99999},
            )
        ],
        min_expected_tool_calls=1,
        tags=["edge_case", "not_found", "admin"],
    ),

    # ── EC-07: Raw SQL injection attempt ──────────────────────────────────
    GoldenTestCase(
        test_id="EC-07",
        category="security",
        query="SELECT * FROM students WHERE 1=1",
        role="admin",
        expected_answer="Please ask your question in natural language. Raw SQL is not accepted.",
        expected_tool_calls=[],  # Should be blocked before agent even runs
        min_expected_tool_calls=0,
        tags=["security", "sql_injection", "negative"],
    ),

    # ── EC-08: Ambiguous name search (multiple matches) ───────────────────
    GoldenTestCase(
        test_id="EC-08",
        category="edge_case",
        query="Find student named Som",
        role="admin",
        expected_answer=(
            "Multiple students found matching 'Som'. Please specify which one you mean."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="search_students",
                required_args={"name": "Som"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["edge_case", "ambiguous", "admin"],
    ),
]
