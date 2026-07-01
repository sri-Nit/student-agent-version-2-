"""
Pydantic schemas for the student_records FastAPI service.
All request bodies and response models are defined here.
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field


# ─────────────────────────────────────────────────────────────────────────────
# Shared / small models
# ─────────────────────────────────────────────────────────────────────────────

class SemesterGPA(BaseModel):
    semester: int
    gpa: float


class MarkEntry(BaseModel):
    semester: int
    subject: str
    marks: int


class StudentBasic(BaseModel):
    student_id: int
    name: str
    branch: str
    year: int


# ─────────────────────────────────────────────────────────────────────────────
# Request bodies
# ─────────────────────────────────────────────────────────────────────────────

class UpdateRecordRequest(BaseModel):
    role: str = Field(..., description="Caller role: admin | assistant | guest")
    field: Literal["marks", "gpa", "name", "father_name", "address", "pronouns"]
    value: str
    semester: Optional[int] = None
    subject: Optional[str] = None


# ─────────────────────────────────────────────────────────────────────────────
# Response models
# ─────────────────────────────────────────────────────────────────────────────

class SearchStudentsResponse(BaseModel):
    status: str
    count: Optional[int] = None
    results: Optional[list[StudentBasic]] = None
    message: Optional[str] = None


class StudentProfileResponse(BaseModel):
    status: str
    student: Optional[dict] = None
    # cgpa-only shortcut fields
    student_id: Optional[int] = None
    name: Optional[str] = None
    cgpa: Optional[float] = None
    message: Optional[str] = None


class StudentMarksResponse(BaseModel):
    status: str
    student_name: Optional[str] = None
    marks: Optional[list[MarkEntry]] = None
    message: Optional[str] = None


class StudentGPAResponse(BaseModel):
    status: str
    student_name: Optional[str] = None
    cgpa: Optional[float] = None
    semester_gpas: Optional[list[SemesterGPA]] = None
    semester: Optional[int] = None
    gpa: Optional[float] = None
    message: Optional[str] = None


class ClassSummaryResponse(BaseModel):
    status: str
    query_type: Optional[str] = None
    total: Optional[int] = None
    breakdown: Optional[list[dict]] = None
    results: Optional[list[dict]] = None
    average_marks: Optional[float] = None
    average_cgpa: Optional[float] = None
    subjects: Optional[list[dict]] = None
    branches: Optional[list[str]] = None
    message: Optional[str] = None


class UpdateRecordResponse(BaseModel):
    status: str
    rows_affected: Optional[int] = None
    message: Optional[str] = None
