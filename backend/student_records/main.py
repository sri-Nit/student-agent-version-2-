"""
student_records / main.py
=========================
Standalone FastAPI application for the Student Records service.
Runs independently on port 8001 (the main SRA agent runs on 8000).

Start with:
    uvicorn student_records.main:app --port 8001 --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from student_records.router import router, class_router

app = FastAPI(
    title="Student Records Service",
    description=(
        "REST API for querying and updating student academic records. "
        "Consumed by the SRA agent tools via HTTP."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(class_router)


@app.get("/health", tags=["Health"])
def health():
    """Simple liveness check."""
    return {"status": "ok", "service": "student_records"}
