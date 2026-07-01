"""
test_tools.py  —  quick smoke test for all 6 tools
Run from backend folder: python -m app.sra.tools.test_tools
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from app.sra.tools.marks_service import (
    search_students,
    get_student_profile,
    get_student_marks,
    get_student_gpa,
    get_class_summary,
    update_student_record,
    _current_role,
)

SEP = "=" * 60

def show(label, result):
    print(f"\n{SEP}\n{label}\n{'-'*60}")
    import json
    from decimal import Decimal
    def serial(o):
        if isinstance(o, Decimal): return float(o)
        raise TypeError
    print(json.dumps(result, indent=2, default=serial))
    print(SEP)

# ── Tool 1: search_students ────────────────────────────────────────────────
show("search_students — name only",
     search_students.invoke({"name": "Isaac"}))

show("search_students — name + branch filter",
     search_students.invoke({"name": "Ravi", "branch": "CSE"}))

show("search_students — not found",
     search_students.invoke({"name": "XYZNOTEXIST"}))

# ── Tool 2: get_student_profile ────────────────────────────────────────────
# Find an ID first
found = search_students.invoke({"name": "Isaac Salvi"})
if found["status"] == "OK":
    sid = found["results"][0]["student_id"]
    show(f"get_student_profile — basic_info (id={sid})",
         get_student_profile.invoke({"student_id": sid, "detail_level": "basic_info"}))
    show(f"get_student_profile — cgpa (id={sid})",
         get_student_profile.invoke({"student_id": sid, "detail_level": "cgpa"}))
    show(f"get_student_profile — summary (id={sid})",
         get_student_profile.invoke({"student_id": sid, "detail_level": "summary"}))

# ── Tool 3: get_student_marks ──────────────────────────────────────────────
if found["status"] == "OK":
    show(f"get_student_marks — sem 1 (id={sid})",
         get_student_marks.invoke({"student_id": sid, "semester": 1}))
    show(f"get_student_marks — subject filter",
         get_student_marks.invoke({"student_id": sid, "subject": "Programming"}))

# ── Tool 4: get_student_gpa ────────────────────────────────────────────────
if found["status"] == "OK":
    show(f"get_student_gpa — all semesters (id={sid})",
         get_student_gpa.invoke({"student_id": sid}))
    show(f"get_student_gpa — sem 1 only",
         get_student_gpa.invoke({"student_id": sid, "semester": 1}))

# ── Tool 5: get_class_summary ──────────────────────────────────────────────
show("get_class_summary — total_students (CSE)",
     get_class_summary.invoke({"query_type": "total_students", "branch": "CSE"}))

show("get_class_summary — top_marks sem 1 (top 1)",
     get_class_summary.invoke({"query_type": "top_marks", "semester": 1, "top_n": 1}))

show("get_class_summary — top_cgpa Mechanical yr2 top 3",
     get_class_summary.invoke({"query_type": "top_cgpa", "branch": "ME", "year": 2, "top_n": 3}))

show("get_class_summary — average_cgpa Electronics",
     get_class_summary.invoke({"query_type": "average_cgpa", "branch": "ECE"}))

show("get_class_summary — subject_list sem 3 CSE",
     get_class_summary.invoke({"query_type": "subject_list", "branch": "CSE", "semester": 3}))

show("get_class_summary — branch_list",
     get_class_summary.invoke({"query_type": "branch_list"}))

# ── Tool 6: update_student_record — WRITES ARE COMMENTED OUT ──────────────
# Uncomment to test writes:

# token = _current_role.set("admin")
# show("update_student_record — admin updates marks",
#      update_student_record.invoke({
#          "student_id": sid, "field": "marks", "value": "95",
#          "semester": 1, "subject": "Programming in C"
#      }))
# _current_role.reset(token)

# token = _current_role.set("guest")
# show("update_student_record — guest rejected",
#      update_student_record.invoke({
#          "student_id": sid, "field": "address", "value": "Test"
#      }))
# _current_role.reset(token)

print("\nAll tests complete.")
