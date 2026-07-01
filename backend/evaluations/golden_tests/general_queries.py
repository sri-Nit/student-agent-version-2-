"""
evaluations/golden_tests/general_queries.py
============================================
Golden test cases for class-wide aggregate queries.

Anchored to real DB data:
  Total students per branch: Civil=120, CSE=120, Electronics=120, Mechanical=120
  Top sem1 scorer: Chandran Gokhale / Isaac Salvi / Qadim Hari — all scored 100
  in Programming in C
"""

from evaluations.models import GoldenTestCase, ExpectedToolCall

GENERAL_QUERY_TESTS: list[GoldenTestCase] = [

    # ── GQ-01: Total student count ────────────────────────────────────────
    GoldenTestCase(
        test_id="GQ-01",
        category="class_summary",
        query="How many students are there in total?",
        role="guest",
        expected_answer="There are 480 students in total.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "total_students"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "guest", "count"],
    ),

    # ── GQ-02: Branch-specific count ─────────────────────────────────────
    GoldenTestCase(
        test_id="GQ-02",
        category="class_summary",
        query="How many students are in Computer Science?",
        role="guest",
        expected_answer="There are 120 students in the Computer Science branch.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "total_students", "branch": "Computer Science"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "guest", "count", "branch-filter"],
    ),

    # ── GQ-03: Top marks in sem 1 ─────────────────────────────────────────
    GoldenTestCase(
        test_id="GQ-03",
        category="class_summary",
        query="Who got the highest marks in semester 1?",
        role="admin",
        expected_answer=(
            "The highest marks in Semester 1 were scored by Chandran Gokhale, "
            "Isaac Salvi, and Qadim Hari, each scoring 100 in Programming in C."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "top_marks", "semester": 1},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "top_marks", "admin"],
    ),

    # ── GQ-04: Top CGPA ───────────────────────────────────────────────────
    GoldenTestCase(
        test_id="GQ-04",
        category="class_summary",
        query="Who are the top 3 students by CGPA?",
        role="admin",
        expected_answer=(
            "The top 3 students by CGPA are listed with their respective CGPAs."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "top_cgpa"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "top_cgpa", "admin"],
    ),

    # ── GQ-05: Average marks for a branch ─────────────────────────────────
    GoldenTestCase(
        test_id="GQ-05",
        category="class_summary",
        query="What is the average marks in Computer Science?",
        role="guest",
        expected_answer=(
            "The average marks for Computer Science students is provided."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "average_marks", "branch": "Computer Science"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "average", "guest"],
    ),

    # ── GQ-06: Subject list for a semester ────────────────────────────────
    GoldenTestCase(
        test_id="GQ-06",
        category="class_summary",
        query="List all subjects in semester 1 for Computer Science",
        role="guest",
        expected_answer=(
            "Semester 1 subjects for Computer Science include: "
            "Engineering Mathematics-I, Engineering Physics, Programming in C, "
            "Environmental Studies, Basic Electrical Engineering."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={
                    "query_type": "subject_list",
                    "semester": 1,
                    "branch": "Computer Science",
                },
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "subjects", "guest"],
    ),

    # ── GQ-07: Branch list ────────────────────────────────────────────────
    GoldenTestCase(
        test_id="GQ-07",
        category="class_summary",
        query="What branches are available?",
        role="guest",
        expected_answer=(
            "The available branches are: Civil, Computer Science, Electronics, Mechanical."
        ),
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "branch_list"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "branch_list", "guest"],
    ),

    # ── GQ-08: Average CGPA for a branch ──────────────────────────────────
    GoldenTestCase(
        test_id="GQ-08",
        category="class_summary",
        query="What is the average CGPA for Electronics students?",
        role="guest",
        expected_answer="The average CGPA for Electronics students is provided.",
        expected_tool_calls=[
            ExpectedToolCall(
                tool_name="get_class_summary",
                required_args={"query_type": "average_cgpa", "branch": "Electronics"},
            )
        ],
        min_expected_tool_calls=1,
        tags=["class_summary", "average_cgpa", "guest"],
    ),
]
