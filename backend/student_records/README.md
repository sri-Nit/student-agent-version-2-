# Student Records Service

A standalone FastAPI service that provides REST endpoints for querying and updating student academic records.

## Architecture

This service sits between the SRA agent and the MySQL database:

```
User → SRA Agent (port 8000) → Student Records Service (port 8001) → MySQL
```

The SRA agent's LLM tools call this service via HTTP instead of querying the database directly.

---

## Endpoints

### Students

- **GET** `/students/search?name=&branch=&year=&limit=` — search students by name
- **GET** `/students/{student_id}/profile?detail_level=` — get student profile (basic_info | summary | cgpa | full_history)
- **GET** `/students/{student_id}/marks?semester=&subject=` — get student marks
- **GET** `/students/{student_id}/gpa?semester=` — get student GPA/CGPA
- **PATCH** `/students/{student_id}` — update student record (role-gated)

### Class

- **GET** `/class/summary?query_type=&branch=&year=&semester=&subject=&top_n=` — class aggregates and top performers

### Health

- **GET** `/health` — liveness check

---

## Setup

### 1. Install dependencies

```bash
cd backend/student_records
pip install -r requirements.txt
```

### 2. Start the service

From the `backend` directory:

```bash
uvicorn student_records.main:app --port 8001 --reload
```

The service will be available at `http://localhost:8001`.

### 3. View the docs

Once running, visit:
- Swagger UI: `http://localhost:8001/docs`
- ReDoc: `http://localhost:8001/redoc`

---

## Usage from SRA Agent

The SRA agent tools in `backend/app/sra/tools/marks_service.py` are configured to call this service by default.

The service URL can be overridden with an environment variable:

```bash
export STUDENT_RECORDS_URL=http://localhost:8001
```

---

## Example Requests

### Search for a student

```bash
curl "http://localhost:8001/students/search?name=Aarush"
```

### Get student profile

```bash
curl "http://localhost:8001/students/42/profile?detail_level=summary"
```

### Get student marks

```bash
curl "http://localhost:8001/students/42/marks?semester=1"
```

### Get class summary (top CGPA)

```bash
curl "http://localhost:8001/class/summary?query_type=top_cgpa&top_n=5"
```

### Update a student record (admin only)

```bash
curl -X PATCH http://localhost:8001/students/42 \
  -H "Content-Type: application/json" \
  -d '{
    "role": "admin",
    "field": "marks",
    "value": "95",
    "semester": 1,
    "subject": "Programming in C"
  }'
```

---

## Development

The service uses the same MySQL database as the main app:
- Connection string: `mysql+pymysql://root:Srinidhi%401@localhost/internmind`
- Defined in: `student_records/database.py`

To modify the schema or add new endpoints:
1. Update `service.py` (business logic + SQL)
2. Update `schemas.py` (Pydantic models)
3. Update `router.py` (HTTP route handlers)

---

## Building an MCP Server

This FastAPI service can be wrapped as an MCP (Model Context Protocol) server in two ways:

### Option A — Auto-generate from OpenAPI (fastest)

Use `fastapi-mcp` to automatically expose all endpoints as MCP tools:

```bash
pip install fastapi-mcp
```

Mount it in `main.py`:

```python
from fastapi_mcp import MCPRouter

mcp_router = MCPRouter(app)
app.include_router(mcp_router, prefix="/mcp")
```

MCP clients can then connect to `http://localhost:8001/mcp/sse`.

### Option B — Standalone MCP server (cleaner)

Build a separate MCP server using the `mcp` Python SDK where each MCP tool makes HTTP calls to this service:

```python
from mcp.server import Server
import httpx

server = Server("student-records-mcp")

@server.tool("search_students")
async def search_students(name: str):
    resp = httpx.get("http://localhost:8001/students/search", params={"name": name})
    return resp.json()
```

This approach keeps the MCP server independently deployable.
