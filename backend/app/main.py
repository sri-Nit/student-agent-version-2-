from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.services.user_service import authenticate_user
from app.sra.service import ask_sra

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


@app.post("/login")
async def login(payload: dict):
    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", "")).strip()

    if not username or not password:
        raise HTTPException(
            status_code=400,
            detail="Username and password are required."
        )

    user = authenticate_user(username, password)

    if not user:
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password."
        )

    return user


@app.post("/chat")
async def chat(payload: dict):
    return ask_sra(payload)


# ─────────────────────────────────────────────────────────────────────────────
# Observability endpoints
# ─────────────────────────────────────────────────────────────────────────────

@app.get("/traces")
async def list_traces(limit: int = 20):
    """Return the most recent N traces (latest first)."""
    from observability.tracer import get_tracer
    tracer = get_tracer()
    traces = list(reversed(tracer.recent_traces[-limit:]))
    return {
        "count": len(traces),
        "traces": [
            {
                "trace_id": t.trace_id,
                "query": t.query,
                "role": t.role,
                "user_id": t.user_id,
                "total_duration_ms": t.total_duration_ms,
                "span_count": len(t.spans),
                "error": t.error,
                "final_response_preview": (t.final_response or "")[:100],
            }
            for t in traces
        ],
    }


@app.get("/traces/{trace_id}")
async def get_trace(trace_id: str):
    """Return the full trace detail for a given trace ID (prefix match)."""
    from observability.tracer import get_tracer
    tracer = get_tracer()
    trace = tracer.get_trace(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Trace '{trace_id}' not found.")
    return trace.to_dict()
