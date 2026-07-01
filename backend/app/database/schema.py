from sqlalchemy import Column, Integer, String, ForeignKey, Float, Text
from .connection import Base


class Student(Base):
    __tablename__ = "students"

    student_id = Column(Integer, primary_key=True)

    name = Column(String(100))

    father_name = Column(String(100))

    address = Column(Text)

    branch_id = Column(Integer)

    current_year = Column(Integer)


class Semester(Base):
    __tablename__ = "semesters"

    semester_id = Column(Integer, primary_key=True)

    semester_no = Column(Integer)


class Subject(Base):
    __tablename__ = "subjects"

    subject_id = Column(Integer, primary_key=True)

    subject_name = Column(String(100))

    branch_id = Column(Integer)

    semester_id = Column(Integer)


class Mark(Base):
    __tablename__ = "student_marks"

    mark_id = Column(Integer, primary_key=True)

    student_id = Column(Integer, ForeignKey("students.student_id"))

    subject_id = Column(Integer, ForeignKey("subjects.subject_id"))

    marks = Column(Integer)


class StudentGPA(Base):
    __tablename__ = "student_gpa"

    gpa_id = Column(Integer, primary_key=True)

    student_id = Column(Integer, ForeignKey("students.student_id"))

    semester_id = Column(Integer, ForeignKey("semesters.semester_id"))

    gpa = Column(Float)