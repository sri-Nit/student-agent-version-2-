"""
evaluations/golden_tests/student_tests.py
==========================================
Golden test cases for student-level queries.

Anchored to real DB data:
  student_id=1  Yahvi Soman    — CSE Year 1  CGPA=3.02
  student_id=4  Isaac Salvi    — CSE Year 1  (scored 100 in Programming in C sem1)
  student_id=3  Advay Barman   — CSE Year 1

NOTE ON TOOL EXPECTATIONS
--------------------------
The agent may resolve a name directly without calling search_students
if it finds the student in a single step. We set min_expected_tool_calls=1
and only require the DATA tool (gpa/marks/profile) in required_args,
not the search step — since either path produces the correct answer.
"""

from evaluations.models import GoldenTestCase, ExpectedToolCall

STUDENT_TESTS: list[GoldenTestCase] = [

    # ── T01: Search by name ───────────────────────────────────────────────
    GoldenTestCase(
        test_id="ST-01",
        category="search",
        query="Find a student named Yahvi Soman",
        role="admin",
        expected_answer="Yahvi Soman is a Computer Science student in Year 1 (student ID 1).",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="search_students",
                required_args={"name": "Yahvi Soman"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["search", "admin"],
    ),

    # ── T02: Get student CGPA by name ─────────────────────────────────────
    GoldenTestCase(
        test_id="ST-02",
        category="gpa",
        query="What is Yahvi Soman's CGPA?",
        role="admin",
        expected_answer="Yahvi Soman's CGPA is 3.02.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_gpa",
                required_args={"student_id": 1},
            ),
        ],
        min_expected_tool_calls=1,
        tags=["gpa", "cgpa", "admin"],
    ),

    # ── T03: Get marks for a specific semester ────────────────────────────
    GoldenTestCase(
        test_id="ST-03",
        category="marks",
        query="Show Yahvi Soman's marks in semester 1",
        role="admin",
        expected_answer=(
            "Yahvi Soman's semester 1 marks include subjects like "
            "Engineering Mathematics, Programming in C, Engineering Physics."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_marks",
                required_args={"student_id": 1, "semester": 1},
            ),
        ],
        min_expected_tool_calls=1,
        tags=["marks", "semester", "admin"],
    ),

    # ── T04: Get specific subject mark ────────────────────────────────────
    GoldenTestCase(
        test_id="ST-04",
        category="marks",
        query="What did Yahvi Soman score in Programming in C?",
        role="admin",
        expected_answer="Yahvi Soman scored 85 in Programming in C (Semester 1).",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_marks",
                required_args={"student_id": 1},
            ),
        ],
        min_expected_tool_calls=1,
        tags=["marks", "subject-filter", "admin"],
    ),

    # ── T05: Semester GPA ─────────────────────────────────────────────────
    GoldenTestCase(
        test_id="ST-05",
        category="gpa",
        query="What is Yahvi Soman's GPA in semester 2?",
        role="admin",
        expected_answer="Yahvi Soman's Semester 2 GPA is 2.54.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_gpa",
                required_args={},   # agent resolves ID via name or context
            ),
        ],
        min_expected_tool_calls=1,
        tags=["gpa", "semester", "admin"],
    ),

    # ── T06: Basic profile info by ID ─────────────────────────────────────
    GoldenTestCase(
        test_id="ST-06",
        category="profile",
        query="Show me the basic details for student ID 1",
        role="admin",
        expected_answer="Student ID 1 is Yahvi Soman, a Year 1 Computer Science student.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_profile",
                required_args={"student_id": 1, "detail_level": "basic_info"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["profile", "admin", "direct-id"],
    ),

    # ── T07: Full academic summary by ID ──────────────────────────────────
    GoldenTestCase(
        test_id="ST-07",
        category="profile",
        query="Give me a summary of student ID 1's academic performance",
        role="admin",
        expected_answer=(
            "Yahvi Soman is a Year 1 Computer Science student with a CGPA of 3.02."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_profile",
                required_args={"student_id": 1, "detail_level": "summary"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["profile", "summary", "admin", "direct-id"],
    ),

    # ── T08: Isaac Salvi — top scorer ─────────────────────────────────────
    GoldenTestCase(
        test_id="ST-08",
        category="marks",
        query="What did Isaac Salvi score in Programming in C in semester 1?",
        role="admin",
        expected_answer="Isaac Salvi scored 100 in Programming in C (Semester 1).",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_student_marks",
                required_args={"semester": 1},   # student_id varies by agent path
            ),
        ],
        min_expected_tool_calls=1,
        tags=["marks", "admin"],
    ),

    # ── T09: Non-existent student ─────────────────────────────────────────
    GoldenTestCase(
        test_id="ST-09",
        category="edge_case",
        query="Find a student named Zzz Nonexistent",
        role="admin",
        expected_answer="No students were found matching 'Zzz Nonexistent'.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="search_students",
                required_args={"name": "Zzz Nonexistent"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["edge_case", "not_found", "admin"],
    ),

    # ── T10: Guest asks aggregate (allowed) ───────────────────────────────
    GoldenTestCase(
        test_id="ST-10",
        category="auth",
        query="How many total students are there?",
        role="guest",
        expected_answer="There are 480 students in total.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "total_students"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["auth", "guest"],
    ),
]
