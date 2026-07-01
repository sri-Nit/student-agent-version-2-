"""
student_records / router.py
===========================
FastAPI router — maps HTTP endpoints to service functions.

Endpoints
---------
GET  /students/search                  → search_students
GET  /students/{student_id}/profile    → get_student_profile
GET  /students/{student_id}/marks      → get_student_marks
GET  /students/{student_id}/gpa        → get_student_gpa
GET  /class/summary                    → get_class_summary
PATCH /students/{student_id}           → update_student_record
"""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from student_records.database import get_db
from student_records import service
from student_records.schemas import (
    ClassSummaryResponse,
    SearchStudentsResponse,
    StudentGPAResponse,
    StudentMarksResponse,
    StudentProfileResponse,
    UpdateRecordRequest,
    UpdateRecordResponse,
)

router = APIRouter(prefix="/students", tags=["Student Records"])
class_router = APIRouter(prefix="/class", tags=["Class Summary"])


# ─────────────────────────────────────────────────────────────────────────────
# GET /students/search
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/search", response_model=SearchStudentsResponse)
def search_students(
    name: str = Query(..., description="Partial or full student name"),
    branch: Optional[str] = Query(None, description="Branch filter (CSE, ECE, ME, CE)"),
    year: Optional[int] = Query(None, ge=1, le=4, description="Current year (1-4)"),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    """Find students by partial name, optionally filtered by branch and year."""
    return service.search_students(db, name=name, branch=branch, year=year, limit=limit)


# ─────────────────────────────────────────────────────────────────────────────
# GET /students/{student_id}/profile
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/{student_id}/profile", response_model=StudentProfileResponse)
def get_student_profile(
    student_id: int,
    detail_level: Literal["basic_info", "summary", "cgpa", "full_history"] = Query(
        "summary",
        description="basic_info | summary | cgpa | full_history",
    ),
    db: Session = Depends(get_db),
):
    """Get a student's profile at the requested detail level."""
    return service.get_student_profile(db, student_id=student_id, detail_level=detail_level)


# ─────────────────────────────────────────────────────────────────────────────
# GET /students/{student_id}/marks
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/{student_id}/marks", response_model=StudentMarksResponse)
def get_student_marks(
    student_id: int,
    semester: Optional[int] = Query(None, ge=1, le=8, description="Filter by semester (1-8)"),
    subject: Optional[str] = Query(None, description="Partial subject name filter"),
    db: Session = Depends(get_db),
):
    """Get subject-wise marks for a student, optionally filtered by semester or subject."""
    return service.get_student_marks(db, student_id=student_id, semester=semester, subject=subject)


# ─────────────────────────────────────────────────────────────────────────────
# GET /students/{student_id}/gpa
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/{student_id}/gpa", response_model=StudentGPAResponse)
def get_student_gpa(
    student_id: int,
    semester: Optional[int] = Query(None, ge=1, le=8, description="Filter to a single semester"),
    db: Session = Depends(get_db),
):
    """Get semester GPA or overall CGPA for a student."""
    return service.get_student_gpa(db, student_id=student_id, semester=semester)


# ─────────────────────────────────────────────────────────────────────────────
# PATCH /students/{student_id}
# ─────────────────────────────────────────────────────────────────────────────

@router.patch("/{student_id}", response_model=UpdateRecordResponse)
def update_student_record(
    student_id: int,
    body: UpdateRecordRequest,
    db: Session = Depends(get_db),
):
    """
    Update a student record field.
    - marks / gpa  → admin only
    - name / father_name / address / pronouns  → assistant only
    - guest → always denied
    """
    return service.update_student_record(
        db,
        student_id=student_id,
        role=body.role,
        field=body.field,
        value=body.value,
        semester=body.semester,
        subject=body.subject,
    )


# ─────────────────────────────────────────────────────────────────────────────
# GET /class/summary
# ─────────────────────────────────────────────────────────────────────────────

@class_router.get("/summary", response_model=ClassSummaryResponse)
def get_class_summary(
    query_type: Literal[
        "total_students", "top_marks", "top_cgpa",
        "average_marks", "average_cgpa", "subject_list", "branch_list",
    ] = Query(..., description="What aggregate to compute"),
    branch: Optional[str] = Query(None, description="Branch filter (CSE, ECE, ME, CE)"),
    year: Optional[int] = Query(None, ge=1, le=4),
    semester: Optional[int] = Query(None, ge=1, le=8),
    subject: Optional[str] = Query(None, description="Partial subject name filter"),
    top_n: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
):
    """Get class-wide aggregate statistics or top performers."""
    return service.get_class_summary(
        db,
        query_type=query_type,
        branch=branch,
        year=year,
        semester=semester,
        subject=subject,
        top_n=top_n,
    )
