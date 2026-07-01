"""
student_records / service.py
============================
All database logic for the student_records FastAPI service.
Receives a SQLAlchemy Session from the router (via FastAPI dependency injection)
and returns plain dicts — no HTTP concerns here.
"""

from typing import Literal, Optional

from sqlalchemy.orm import Session
from sqlalchemy import text


# ─────────────────────────────────────────────────────────────────────────────
# Branch alias normalizer
# ─────────────────────────────────────────────────────────────────────────────

_BRANCH_MAP = {
    "cse": "Computer Science", "cs": "Computer Science",
    "computer science": "Computer Science", "comp sci": "Computer Science",
    "computer science engineering": "Computer Science",
    "ece": "Electronics", "ec": "Electronics", "eee": "Electronics",
    "electronics": "Electronics", "electrical": "Electronics",
    "electronics engineering": "Electronics",
    "me": "Mechanical", "mech": "Mechanical", "mechanical": "Mechanical",
    "mechanical engineering": "Mechanical", "mech eng": "Mechanical",
    "ce": "Civil", "civil": "Civil", "civil engineering": "Civil",
    "civil eng": "Civil",
}


def _normalize_branch(branch: str) -> str:
    return _BRANCH_MAP.get(branch.strip().lower(), branch.strip())


# ─────────────────────────────────────────────────────────────────────────────
# DB helpers
# ─────────────────────────────────────────────────────────────────────────────

def _select(db: Session, sql: str, params: dict | None = None) -> list[dict]:
    rows = db.execute(text(sql), params or {}).mappings().all()
    return [dict(r) for r in rows]


def _update(db: Session, sql: str, params: dict | None = None) -> dict:
    result = db.execute(text(sql), params or {})
    db.commit()
    return {"rows_affected": result.rowcount}


# ─────────────────────────────────────────────────────────────────────────────
# 1. search_students
# ─────────────────────────────────────────────────────────────────────────────

def search_students(
    db: Session,
    name: str,
    branch: Optional[str] = None,
    year: Optional[int] = None,
    limit: int = 10,
) -> dict:
    sql = """
        SELECT s.student_id, s.name, b.branch_name AS branch, s.current_year AS year
        FROM students s
        JOIN branches b ON b.branch_id = s.branch_id
        WHERE s.name LIKE :name
    """
    params: dict = {"name": f"%{name.strip()}%"}

    if branch:
        params["branch"] = _normalize_branch(branch)
        sql += " AND b.branch_name = :branch"

    if year is not None:
        sql += " AND s.current_year = :year"
        params["year"] = year

    sql += " ORDER BY s.name LIMIT :limit"
    params["limit"] = limit

    rows = _select(db, sql, params)

    if not rows:
        return {"status": "NOT_FOUND", "message": f"No students found matching '{name}'."}

    return {"status": "OK", "count": len(rows), "results": rows}


# ─────────────────────────────────────────────────────────────────────────────
# 2. get_student_profile
# ─────────────────────────────────────────────────────────────────────────────

def get_student_profile(
    db: Session,
    student_id: int,
    detail_level: Literal["basic_info", "summary", "cgpa", "full_history"],
) -> dict:
    base = _select(db, """
        SELECT s.student_id, s.name, s.father_name, s.address,
               s.pronouns, b.branch_name AS branch, s.current_year AS year
        FROM students s
        JOIN branches b ON b.branch_id = s.branch_id
        WHERE s.student_id = :sid
        LIMIT 1
    """, {"sid": student_id})

    if not base:
        return {"status": "NOT_FOUND", "message": f"No student with ID {student_id}."}

    student = base[0]

    if detail_level == "basic_info":
        return {"status": "OK", "student": dict(student)}

    # CGPA
    cgpa_rows = _select(db, """
        SELECT ROUND(AVG(sg.gpa), 2) AS cgpa
        FROM student_gpa sg
        WHERE sg.student_id = :sid
    """, {"sid": student_id})
    cgpa = cgpa_rows[0]["cgpa"] if cgpa_rows else None

    if detail_level == "cgpa":
        return {"status": "OK", "student_id": student_id, "name": student["name"], "cgpa": cgpa}

    # Semester GPAs
    gpa_rows = _select(db, """
        SELECT sem.semester_no AS semester, sg.gpa AS sgpa
        FROM student_gpa sg
        JOIN semesters sem ON sem.semester_id = sg.semester_id
        WHERE sg.student_id = :sid
        ORDER BY sem.semester_no
    """, {"sid": student_id})

    if detail_level == "summary":
        return {
            "status": "OK",
            "student": {**student, "cgpa": cgpa, "semester_gpas": gpa_rows},
        }

    # full_history: every subject + marks per semester
    marks_rows = _select(db, """
        SELECT sem.semester_no AS semester, sub.subject_name AS subject, sm.marks
        FROM student_marks sm
        JOIN subjects sub ON sub.subject_id = sm.subject_id
        JOIN semesters sem ON sem.semester_id = sub.semester_id
        WHERE sm.student_id = :sid
        ORDER BY sem.semester_no, sub.subject_name
    """, {"sid": student_id})

    return {
        "status": "OK",
        "student": {
            **student,
            "cgpa": cgpa,
            "semester_gpas": gpa_rows,
            "marks": marks_rows,
        },
    }


# ─────────────────────────────────────────────────────────────────────────────
# 3. get_student_marks
# ─────────────────────────────────────────────────────────────────────────────

def get_student_marks(
    db: Session,
    student_id: int,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
) -> dict:
    sql = """
        SELECT s.name AS student_name, sem.semester_no AS semester,
               sub.subject_name AS subject, sm.marks
        FROM student_marks sm
        JOIN students s   ON s.student_id   = sm.student_id
        JOIN subjects sub ON sub.subject_id  = sm.subject_id
        JOIN semesters sem ON sem.semester_id = sub.semester_id
        WHERE sm.student_id = :sid
    """
    params: dict = {"sid": student_id}

    if semester is not None:
        sql += " AND sem.semester_no = :semester"
        params["semester"] = semester

    if subject:
        sql += " AND sub.subject_name LIKE :subject"
        params["subject"] = f"%{subject.strip()}%"

    sql += " ORDER BY sem.semester_no, sub.subject_name LIMIT 60"

    rows = _select(db, sql, params)

    if not rows:
        return {"status": "NOT_FOUND", "message": f"No marks found for student ID {student_id}."}

    return {
        "status": "OK",
        "student_name": rows[0]["student_name"],
        "marks": [
            {"semester": r["semester"], "subject": r["subject"], "marks": r["marks"]}
            for r in rows
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
# 4. get_student_gpa
# ─────────────────────────────────────────────────────────────────────────────

def get_student_gpa(
    db: Session,
    student_id: int,
    semester: Optional[int] = None,
) -> dict:
    name_rows = _select(
        db,
        "SELECT name FROM students WHERE student_id = :sid LIMIT 1",
        {"sid": student_id},
    )
    if not name_rows:
        return {"status": "NOT_FOUND", "message": f"No student with ID {student_id}."}

    student_name = name_rows[0]["name"]

    if semester is not None:
        rows = _select(db, """
            SELECT sem.semester_no AS semester, sg.gpa
            FROM student_gpa sg
            JOIN semesters sem ON sem.semester_id = sg.semester_id
            WHERE sg.student_id = :sid AND sem.semester_no = :sem
            LIMIT 1
        """, {"sid": student_id, "sem": semester})

        if not rows:
            return {
                "status": "NOT_FOUND",
                "message": f"No GPA record for student {student_id} in semester {semester}.",
            }
        return {
            "status": "OK",
            "student_name": student_name,
            "semester": rows[0]["semester"],
            "gpa": rows[0]["gpa"],
        }

    gpa_rows = _select(db, """
        SELECT sem.semester_no AS semester, sg.gpa
        FROM student_gpa sg
        JOIN semesters sem ON sem.semester_id = sg.semester_id
        WHERE sg.student_id = :sid
        ORDER BY sem.semester_no
    """, {"sid": student_id})

    # Compute CGPA from already-fetched rows — avoids a second round-trip
    cgpa = (
        round(sum(r["gpa"] for r in gpa_rows) / len(gpa_rows), 2)
        if gpa_rows else None
    )

    return {
        "status": "OK",
        "student_name": student_name,
        "cgpa": cgpa,
        "semester_gpas": [{"semester": r["semester"], "gpa": r["gpa"]} for r in gpa_rows],
    }


# ─────────────────────────────────────────────────────────────────────────────
# 5. get_class_summary
# ─────────────────────────────────────────────────────────────────────────────

def get_class_summary(
    db: Session,
    query_type: Literal[
        "total_students", "top_marks", "top_cgpa",
        "average_marks", "average_cgpa", "subject_list", "branch_list",
    ],
    branch: Optional[str] = None,
    year: Optional[int] = None,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
    top_n: int = 5,
) -> dict:
    top_n = min(int(top_n), 20)
    branch_canonical = _normalize_branch(branch) if branch else None

    if query_type == "total_students":
        sql = """
            SELECT b.branch_name AS branch, COUNT(s.student_id) AS total
            FROM students s JOIN branches b ON b.branch_id = s.branch_id
            WHERE 1=1
        """
        params: dict = {}
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if year:
            sql += " AND s.current_year = :year"; params["year"] = year
        sql += " GROUP BY b.branch_name ORDER BY b.branch_name"
        rows = _select(db, sql, params)
        return {"status": "OK", "query_type": query_type,
                "total": sum(r["total"] for r in rows), "breakdown": rows}

    if query_type == "top_marks":
        sql = """
            SELECT s.name AS student_name, b.branch_name AS branch,
                   s.current_year AS year, sem.semester_no AS semester,
                   sub.subject_name AS subject, sm.marks
            FROM student_marks sm
            JOIN students  s   ON s.student_id   = sm.student_id
            JOIN branches  b   ON b.branch_id    = s.branch_id
            JOIN subjects  sub ON sub.subject_id  = sm.subject_id
            JOIN semesters sem ON sem.semester_id = sub.semester_id
            WHERE 1=1
        """
        params = {}
        if semester:
            sql += " AND sem.semester_no = :semester"; params["semester"] = semester
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if year:
            sql += " AND s.current_year = :year"; params["year"] = year
        if subject:
            sql += " AND sub.subject_name LIKE :subject"; params["subject"] = f"%{subject}%"
        sql += " ORDER BY sm.marks DESC LIMIT :n"; params["n"] = top_n
        rows = _select(db, sql, params)
        if not rows:
            return {"status": "NOT_FOUND", "message": "No matching marks records found."}
        return {"status": "OK", "query_type": query_type, "results": rows}

    if query_type == "top_cgpa":
        sql = """
            SELECT s.name AS student_name, b.branch_name AS branch,
                   s.current_year AS year, ROUND(AVG(sg.gpa), 2) AS cgpa
            FROM student_gpa sg
            JOIN students s ON s.student_id = sg.student_id
            JOIN branches b ON b.branch_id  = s.branch_id
            WHERE 1=1
        """
        params = {}
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if year:
            sql += " AND s.current_year = :year"; params["year"] = year
        sql += " GROUP BY s.student_id, s.name, b.branch_name, s.current_year"
        sql += " ORDER BY cgpa DESC LIMIT :n"; params["n"] = top_n
        rows = _select(db, sql, params)
        if not rows:
            return {"status": "NOT_FOUND", "message": "No GPA records found."}
        return {"status": "OK", "query_type": query_type, "results": rows}

    if query_type == "average_marks":
        sql = """
            SELECT ROUND(AVG(sm.marks), 2) AS average_marks
            FROM student_marks sm
            JOIN students  s   ON s.student_id   = sm.student_id
            JOIN branches  b   ON b.branch_id    = s.branch_id
            JOIN subjects  sub ON sub.subject_id  = sm.subject_id
            JOIN semesters sem ON sem.semester_id = sub.semester_id
            WHERE 1=1
        """
        params = {}
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if year:
            sql += " AND s.current_year = :year"; params["year"] = year
        if semester:
            sql += " AND sem.semester_no = :semester"; params["semester"] = semester
        rows = _select(db, sql, params)
        return {"status": "OK", "query_type": query_type,
                "average_marks": rows[0]["average_marks"] if rows else None}

    if query_type == "average_cgpa":
        sql = """
            SELECT ROUND(AVG(sg.gpa), 2) AS average_cgpa
            FROM student_gpa sg
            JOIN students s ON s.student_id = sg.student_id
            JOIN branches b ON b.branch_id  = s.branch_id
            WHERE 1=1
        """
        params = {}
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if year:
            sql += " AND s.current_year = :year"; params["year"] = year
        rows = _select(db, sql, params)
        return {"status": "OK", "query_type": query_type,
                "average_cgpa": rows[0]["average_cgpa"] if rows else None}

    if query_type == "subject_list":
        sql = """
            SELECT b.branch_name AS branch, sem.semester_no AS semester,
                   sub.subject_name AS subject
            FROM subjects sub
            JOIN branches  b   ON b.branch_id    = sub.branch_id
            JOIN semesters sem ON sem.semester_id = sub.semester_id
            WHERE 1=1
        """
        params = {}
        if branch_canonical:
            sql += " AND b.branch_name = :branch"; params["branch"] = branch_canonical
        if semester:
            sql += " AND sem.semester_no = :semester"; params["semester"] = semester
        sql += " ORDER BY b.branch_name, sem.semester_no, sub.subject_name LIMIT 80"
        rows = _select(db, sql, params)
        if not rows:
            return {"status": "NOT_FOUND", "message": "No subjects found."}
        return {"status": "OK", "query_type": query_type, "subjects": rows}

    if query_type == "branch_list":
        rows = _select(db, "SELECT branch_name FROM branches ORDER BY branch_name")
        return {"status": "OK", "query_type": query_type,
                "branches": [r["branch_name"] for r in rows]}

    return {"status": "ERROR", "message": f"Unknown query_type: {query_type}"}


# ─────────────────────────────────────────────────────────────────────────────
# 6. update_student_record
# ─────────────────────────────────────────────────────────────────────────────

def update_student_record(
    db: Session,
    student_id: int,
    role: str,
    field: Literal["marks", "gpa", "name", "father_name", "address", "pronouns"],
    value: str,
    semester: Optional[int] = None,
    subject: Optional[str] = None,
) -> dict:
    if role == "guest":
        return {"status": "ERROR", "message": "Guest users cannot update records. Please log in."}

    if field == "marks":
        if role != "admin":
            return {"status": "ERROR", "message": "Only admin can update marks."}
        if subject is None or semester is None:
            return {"status": "ERROR", "message": "subject and semester are required to update marks."}
        try:
            marks_val = int(value)
            if not (0 <= marks_val <= 100):
                return {"status": "ERROR", "message": "Marks must be between 0 and 100."}
        except ValueError:
            return {"status": "ERROR", "message": f"Invalid marks value: {value!r}"}

        result = _update(db, """
            UPDATE student_marks sm
            JOIN subjects sub ON sub.subject_id = sm.subject_id
            JOIN semesters sem ON sem.semester_id = sub.semester_id
            SET sm.marks = :marks
            WHERE sm.student_id = :sid
              AND sub.subject_name LIKE :subject
              AND sem.semester_no = :semester
        """, {
            "marks": marks_val, "sid": student_id,
            "subject": f"%{subject.strip()}%", "semester": semester,
        })
        return {"status": "OK", **result}

    if field == "gpa":
        if role != "admin":
            return {"status": "ERROR", "message": "Only admin can update GPA."}
        if semester is None:
            return {"status": "ERROR", "message": "semester is required to update GPA."}
        try:
            gpa_val = round(float(value), 2)
            if not (0.0 <= gpa_val <= 4.0):
                return {"status": "ERROR", "message": "GPA must be between 0.0 and 4.0."}
        except ValueError:
            return {"status": "ERROR", "message": f"Invalid GPA value: {value!r}"}

        result = _update(db, """
            UPDATE student_gpa sg
            JOIN semesters sem ON sem.semester_id = sg.semester_id
            SET sg.gpa = :gpa
            WHERE sg.student_id = :sid AND sem.semester_no = :semester
        """, {"gpa": gpa_val, "sid": student_id, "semester": semester})
        return {"status": "OK", **result}

    allowed_personal = {"name", "father_name", "address", "pronouns"}
    if field in allowed_personal:
        if role != "assistant":
            return {"status": "ERROR", "message": "Only assistant can update personal details."}
        result = _update(
            db,
            f"UPDATE students SET {field} = :val WHERE student_id = :sid",
            {"val": value.strip(), "sid": student_id},
        )
        return {"status": "OK", **result}

    return {"status": "ERROR", "message": f"Unknown field: {field!r}"}
