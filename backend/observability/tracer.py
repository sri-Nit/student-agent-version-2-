"""
observability/tracer.py
========================
Central tracer — ships every request to Langfuse cloud AND prints
a clean box to the console.

Langfuse trace structure
─────────────────────────
TRACE  sra_query
  ├── SPAN        intent_detection
  ├── SPAN        prompt_creation
  ├── GENERATION  llm_call_1          ← LLM invocation (model, tokens, latency)
  │     └── SPAN  tool_selection      ← what tool + args LLM chose
  ├── SPAN        tool_execution      ← HTTP call to student_records
  │     └── SPAN  srs_service_call
  │           └── SPAN  database_result
  └── SPAN        final_response
"""

import os
import time
import uuid
import logging
import datetime
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Optional

log = logging.getLogger("sra.observability")

# ─────────────────────────────────────────────────────────────────────────────
# Load .env if present
# ─────────────────────────────────────────────────────────────────────────────
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# ─────────────────────────────────────────────────────────────────────────────
# In-memory span / trace dataclasses
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class Span:
    name: str
    trace_id: str
    span_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])
    parent_id: Optional[str] = None
    start_time: float = field(default_factory=time.perf_counter)
    end_time: Optional[float] = None
    metadata: dict = field(default_factory=dict)
    status: str = "ok"
    error_msg: Optional[str] = None

    @property
    def duration_ms(self) -> float:
        if self.end_time is None:
            return 0.0
        return round((self.end_time - self.start_time) * 1000, 2)

    def set(self, key: str, value: Any) -> None:
        self.metadata[key] = value

    def end(self, status: str = "ok", error: Optional[str] = None) -> None:
        self.end_time = time.perf_counter()
        self.status = status
        if error:
            self.error_msg = error

    def to_dict(self) -> dict:
        return {
            "span_id": self.span_id,
            "parent_id": self.parent_id,
            "name": self.name,
            "duration_ms": self.duration_ms,
            "status": self.status,
            "error": self.error_msg,
            "metadata": self.metadata,
        }


@dataclass
class Trace:
    trace_id: str
    name: str
    user_id: str
    query: str
    role: str
    session_id: str = ""
    start_time: float = field(default_factory=time.perf_counter)
    start_wall: datetime.datetime = field(
        default_factory=lambda: datetime.datetime.utcnow()
    )
    end_time: Optional[float] = None
    spans: list[Span] = field(default_factory=list)
    root_metadata: dict = field(default_factory=dict)
    final_response: Optional[str] = None
    error: Optional[str] = None

    @property
    def total_duration_ms(self) -> float:
        if self.end_time is None:
            return 0.0
        return round((self.end_time - self.start_time) * 1000, 2)

    def wall_time(self, perf: Optional[float]) -> Optional[datetime.datetime]:
        """Convert a perf_counter value to a wall-clock datetime."""
        if perf is None:
            return None
        offset = perf - self.start_time
        return self.start_wall + datetime.timedelta(seconds=offset)

    @contextmanager
    def span(self, name: str, parent: Optional[Span] = None, **meta):
        s = Span(
            name=name,
            trace_id=self.trace_id,
            parent_id=parent.span_id if parent else None,
        )
        for k, v in meta.items():
            s.set(k, v)
        self.spans.append(s)
        try:
            yield s
            s.end("ok")
        except Exception as exc:
            s.end("error", str(exc))
            raise

    def set(self, key: str, value: Any) -> None:
        self.root_metadata[key] = value

    def end(self, response: Optional[str] = None, error: Optional[str] = None) -> None:
        self.end_time = time.perf_counter()
        self.final_response = response
        self.error = error

    def to_dict(self) -> dict:
        return {
            "trace_id": self.trace_id,
            "name": self.name,
            "user_id": self.user_id,
            "query": self.query,
            "role": self.role,
            "total_duration_ms": self.total_duration_ms,
            "final_response": self.final_response,
            "error": self.error,
            "metadata": self.root_metadata,
            "spans": [s.to_dict() for s in self.spans],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Langfuse client factory
# ─────────────────────────────────────────────────────────────────────────────

def _build_langfuse():
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    host       = os.getenv("LANGFUSE_HOST", "https://cloud.langfuse.com")

    if not public_key or not secret_key:
        log.info("Langfuse keys not set — console-only tracing")
        return None

    try:
        from langfuse import Langfuse
        lf = Langfuse(public_key=public_key, secret_key=secret_key, host=host)
        log.info("Langfuse enabled → %s", host)
        return lf
    except Exception as exc:
        log.warning("Langfuse init failed: %s", exc)
        return None


# ─────────────────────────────────────────────────────────────────────────────
# SRATracer
# ─────────────────────────────────────────────────────────────────────────────

class SRATracer:

    def __init__(self, max_recent: int = 100):
        self._lf = _build_langfuse()
        self._recent: list[Trace] = []
        self._max_recent = max_recent

    # ── session helpers ───────────────────────────────────────────────────

    def make_session_id(self, user_id: str) -> str:
        """Create a per-user session ID (resets each server restart)."""
        if not hasattr(self, "_sessions"):
            self._sessions: dict[str, str] = {}
        if user_id not in self._sessions:
            self._sessions[user_id] = f"session-{user_id}-{uuid.uuid4().hex[:8]}"
        return self._sessions[user_id]

    # ── main context manager ──────────────────────────────────────────────

    @contextmanager
    def trace(self, name: str, user_id: str, query: str, role: str, **meta):
        session_id = self.make_session_id(user_id)
        t = Trace(
            trace_id=uuid.uuid4().hex,
            name=name,
            user_id=user_id,
            query=query,
            role=role,
            session_id=session_id,
        )
        for k, v in meta.items():
            t.set(k, v)
        try:
            yield t
            t.end()
        except Exception as exc:
            t.end(error=str(exc))
            raise
        finally:
            self._finish(t)

    # ── finish ────────────────────────────────────────────────────────────

    def _finish(self, trace: Trace) -> None:
        self._recent.append(trace)
        if len(self._recent) > self._max_recent:
            self._recent.pop(0)
        self._print_trace(trace)
        if self._lf:
            self._ship(trace)

    # ── Langfuse shipping ─────────────────────────────────────────────────

    def _ship(self, trace: Trace) -> None:
        """Ship trace to Langfuse using the v2 SDK API (trace/span/generation)."""
        try:
            # Create the root trace
            lf_trace = self._lf.trace(
                id=trace.trace_id,
                name=trace.name,
                user_id=trace.user_id,
                session_id=trace.session_id,
                input={"query": trace.query, "role": trace.role},
                output={"response": trace.final_response},
                metadata={
                    "role": trace.role,
                    "total_duration_ms": trace.total_duration_ms,
                    **trace.root_metadata,
                },
                tags=[trace.role, "sra"],
            )

            # Walk spans and build hierarchy using parent_observation_id
            # Track the observation ID of the current llm_call and tool_execution
            # so children can reference them as parents.
            spans = trace.spans
            i = 0
            current_llm_obs_id = None
            current_tool_obs_id = None

            while i < len(spans):
                span = spans[i]

                # ── Flat top-level spans ──────────────────────────────────
                if span.name in ("intent_detection", "prompt_creation", "final_response"):
                    lf_trace.span(
                        name=span.name,
                        start_time=trace.wall_time(span.start_time),
                        end_time=trace.wall_time(span.end_time),
                        input=span.metadata,
                        output={"duration_ms": span.duration_ms},
                        metadata=span.metadata,
                        level="ERROR" if span.status == "error" else "DEFAULT",
                    )
                    i += 1

                # ── LLM call → generation ─────────────────────────────────
                elif span.name.startswith("llm_call_"):
                    gen = lf_trace.generation(
                        name=span.name,
                        start_time=trace.wall_time(span.start_time),
                        end_time=trace.wall_time(span.end_time),
                        model="qwen2.5:7b",
                        model_parameters={"temperature": 0},
                        input={"message_count": span.metadata.get("message_count", 0)},
                        output=span.metadata.get("response_preview", ""),
                        usage={
                            "input":  span.metadata.get("estimated_input_tokens", 0),
                            "output": span.metadata.get("estimated_output_tokens", 0),
                            "unit":   "TOKENS",
                        },
                        metadata=span.metadata,
                        level="ERROR" if span.status == "error" else "DEFAULT",
                    )
                    current_llm_obs_id = gen.id
                    i += 1

                    # tool_selection spans are children of this llm_call
                    while i < len(spans) and spans[i].name == "tool_selection":
                        sel = spans[i]
                        lf_trace.span(
                            name=f"tool_selection: {sel.metadata.get('tool_name', '?')}",
                            parent_observation_id=current_llm_obs_id,
                            start_time=trace.wall_time(sel.start_time),
                            end_time=trace.wall_time(sel.end_time),
                            input=sel.metadata.get("tool_args", {}),
                            output={"tool_name": sel.metadata.get("tool_name")},
                            metadata=sel.metadata,
                        )
                        i += 1

                # ── Tool execution → span with children ───────────────────
                elif span.name == "tool_execution":
                    tool_name = span.metadata.get("tool_name", "unknown")
                    tool_span = lf_trace.span(
                        name=f"tool: {tool_name}",
                        start_time=trace.wall_time(span.start_time),
                        end_time=trace.wall_time(span.end_time),
                        input=span.metadata.get("tool_args", {}),
                        output=span.metadata.get("result_preview", ""),
                        metadata=span.metadata,
                        level="ERROR" if span.metadata.get("is_error") else "DEFAULT",
                    )
                    current_tool_obs_id = tool_span.id
                    i += 1

                    # srs_service_call → child of tool_execution
                    if i < len(spans) and spans[i].name == "srs_service_call":
                        srs = spans[i]
                        srs_span = lf_trace.span(
                            name="srs_service_call",
                            parent_observation_id=current_tool_obs_id,
                            start_time=trace.wall_time(srs.start_time),
                            end_time=trace.wall_time(srs.end_time),
                            input={"tool_name": srs.metadata.get("tool_name")},
                            output={"success": srs.metadata.get("success")},
                            metadata=srs.metadata,
                        )
                        i += 1

                        # database_result → child of srs_service_call
                        if i < len(spans) and spans[i].name == "database_result":
                            db = spans[i]
                            lf_trace.span(
                                name="database_result",
                                parent_observation_id=srs_span.id,
                                start_time=trace.wall_time(db.start_time),
                                end_time=trace.wall_time(db.end_time),
                                input={},
                                output={
                                    "rows_returned": db.metadata.get("rows_returned"),
                                    "status": db.metadata.get("result_status"),
                                },
                                metadata=db.metadata,
                            )
                            i += 1

                    # database_result directly under tool_execution (no srs wrapper)
                    elif i < len(spans) and spans[i].name == "database_result":
                        db = spans[i]
                        lf_trace.span(
                            name="database_result",
                            parent_observation_id=current_tool_obs_id,
                            start_time=trace.wall_time(db.start_time),
                            end_time=trace.wall_time(db.end_time),
                            input={},
                            output={
                                "rows_returned": db.metadata.get("rows_returned"),
                                "status": db.metadata.get("result_status"),
                            },
                            metadata=db.metadata,
                        )
                        i += 1

                else:
                    # Unknown span — ship flat
                    lf_trace.span(
                        name=span.name,
                        start_time=trace.wall_time(span.start_time),
                        end_time=trace.wall_time(span.end_time),
                        input=span.metadata,
                        output={"duration_ms": span.duration_ms},
                        metadata=span.metadata,
                    )
                    i += 1

            self._lf.flush()

        except Exception as exc:
            log.warning("Langfuse ship failed: %s", exc)

    def score_trace(self, trace_id: str, name: str, value: float, comment: str = "") -> None:
        """Send an eval score to an existing Langfuse trace."""
        if not self._lf:
            return
        try:
            self._lf.score(
                trace_id=trace_id,
                name=name,
                value=value,
                comment=comment or None,
            )
            self._lf.flush()
        except Exception as exc:
            log.warning("Langfuse score failed: %s", exc)

    # ── console printer ───────────────────────────────────────────────────

    def _print_trace(self, trace: Trace) -> None:
        W = 62
        status    = "✓" if not trace.error else "✗"
        role_badge = f"[{trace.role.upper()}]"
        tid_short  = trace.trace_id[:8]

        print()
        print(f"  ╔{'═' * W}╗")
        print(f"  ║  {status} TRACE  {tid_short:<8}  {role_badge:<12} {trace.user_id:<18}  ║")
        print(f"  ║  Query  : {trace.query[:W - 10]:<{W - 10}}  ║")
        print(f"  ║  Total  : {trace.total_duration_ms:>7.0f} ms{'':<{W - 20}}  ║")
        if self._lf:
            print(f"  ║  Langfuse → cloud.langfuse.com{'':<{W - 31}}  ║")
        if trace.error:
            print(f"  ║  ERROR  : {trace.error[:W - 10]:<{W - 10}}  ║")
        print(f"  ╠{'═' * W}╣")

        LABELS = {
            "intent_detection": "Intent Detection",
            "prompt_creation":  "Prompt Creation",
            "final_response":   "Final Response",
        }

        stages: list[dict] = []
        spans  = trace.spans
        i = 0
        while i < len(spans):
            s = spans[i]
            if s.name in LABELS:
                stages.append({"type": "misc", "span": s})
                i += 1
            elif s.name.startswith("llm_call_"):
                block: dict = {"type": "llm", "span": s, "tool_selections": []}
                j = i + 1
                while j < len(spans) and spans[j].name == "tool_selection":
                    block["tool_selections"].append(spans[j]); j += 1
                stages.append(block); i = j
            elif s.name == "tool_execution":
                block = {"type": "tool", "span": s, "db": None}
                j = i + 1
                if j < len(spans) and spans[j].name == "srs_service_call": j += 1
                if j < len(spans) and spans[j].name == "database_result":
                    block["db"] = spans[j]; j += 1
                stages.append(block); i = j
            else:
                i += 1

        for stage in stages:
            if stage["type"] == "misc":
                s    = stage["span"]
                lbl  = LABELS.get(s.name, s.name.replace("_", " ").title())
                note = ""
                if s.name == "intent_detection":
                    note = "fast-path" if s.metadata.get("fast_path") else f"role={s.metadata.get('role','')}"
                elif s.name == "prompt_creation":
                    note = f"~{s.metadata.get('estimated_prompt_tokens', 0)} tokens"
                elif s.name == "final_response":
                    note = f"{s.metadata.get('total_tool_calls',0)} calls · {s.metadata.get('total_iterations',0)} iter"
                    if s.metadata.get("hit_max_iterations"):
                        note += " ⚠ MAX"
                print(f"  ║  {lbl:<28}  {s.duration_ms:>7.1f} ms   {note:<24}  ║")

            elif stage["type"] == "llm":
                s   = stage["span"]
                itr = s.metadata.get("iteration", "?")
                tc  = s.metadata.get("tool_call_count", 0)
                note = f"msgs={s.metadata.get('message_count','?')}  ~{s.metadata.get('estimated_output_tokens','?')}tok"
                if tc: note += f"  →{tc} call(s)"
                print(f"  ║  {'LLM Call ' + str(itr):<28}  {s.duration_ms:>7.1f} ms   {note:<24}  ║")
                for ts in stage["tool_selections"]:
                    tn  = ts.metadata.get("tool_name", "?")
                    args = ts.metadata.get("tool_args", {})
                    astr = "  ".join(f"{k}={v!r}" for k, v in (args.items() if isinstance(args, dict) else []))[:36]
                    print(f"  ║    {'└─ chose: ' + tn:<26}           {astr:<24}  ║")

            elif stage["type"] == "tool":
                s    = stage["span"]
                db_s = stage["db"]
                tn   = s.metadata.get("tool_name", "?")
                rows = db_s.metadata.get("rows_returned", "?") if db_s else "?"
                note = "ERROR" if s.metadata.get("is_error") else f"{rows} row(s)"
                print(f"  ║  {'↳ ' + tn:<28}  {s.duration_ms:>7.1f} ms   {note:<24}  ║")
                if db_s:
                    print(f"  ║    {'└─ DB query':<26}  {db_s.duration_ms:>7.1f} ms   {'':24}  ║")

        print(f"  ╠{'═' * W}╣")
        resp   = (trace.final_response or "").replace("\n", " ")
        line_w = W - 4
        words, lines, cur = resp.split(), [], ""
        for w in words:
            if len(cur) + len(w) + 1 <= line_w:
                cur = (cur + " " + w).strip()
            else:
                lines.append(cur); cur = w
        if cur: lines.append(cur)
        for line in lines[:4]:
            print(f"  ║  {line:<{W - 2}}  ║")
        if len(lines) > 4:
            print(f"  ║  {'... (truncated)':<{W - 2}}  ║")
        print(f"  ╚{'═' * W}╝")
        print()

    # ── accessors ─────────────────────────────────────────────────────────

    @property
    def recent_traces(self) -> list[Trace]:
        return list(self._recent)

    def get_trace(self, trace_id: str) -> Optional[Trace]:
        for t in self._recent:
            if t.trace_id == trace_id or t.trace_id.startswith(trace_id):
                return t
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Singleton
# ─────────────────────────────────────────────────────────────────────────────

_tracer: Optional[SRATracer] = None


def get_tracer() -> SRATracer:
    global _tracer
    if _tracer is None:
        _tracer = SRATracer()
    return _tracer
