from collections import deque
from contextvars import ContextVar
from datetime import datetime, timezone
from threading import Lock
from typing import Any
from uuid import uuid4


MAX_TRACES = 300

_current_trace: ContextVar[dict[str, Any] | None] = ContextVar(
    "clinicflow_current_trace",
    default=None,
)


def get_current_trace() -> dict[str, Any] | None:
    return _current_trace.get()


def set_current_trace(trace: dict[str, Any] | None):
    return _current_trace.set(trace)


def reset_current_trace(token) -> None:
    _current_trace.reset(token)


def record_stage(
    *,
    stage: str,
    name: str,
    status: str = "ok",
    duration_ms: float = 0.0,
    input_summary: Any = None,
    output_summary: Any = None,
    metadata: dict[str, Any] | None = None,
    error: str | None = None,
    parent: str | None = None,
) -> None:
    """Append a real execution span to the active request trace, if any."""
    trace = _current_trace.get()
    if trace is None:
        return
    trace_store.add_step(
        trace,
        stage=stage,
        name=name,
        status=status,
        duration_ms=duration_ms,
        input_summary=input_summary,
        output_summary=output_summary,
        metadata=metadata,
        error=error,
        parent=parent,
    )


def record_rag_pipeline(rag_data: dict[str, Any]) -> None:
    """Attach actual RAG retrieval stage data to the active trace."""
    trace = _current_trace.get()
    if trace is None:
        return
    trace_store.set_rag_data(trace, rag_data)


def record_mcp_call(
    *,
    tool_name: str,
    arguments: dict[str, Any],
    result_summary: Any,
    duration_ms: float,
    status: str = "ok",
    error: str | None = None,
) -> None:
    trace = _current_trace.get()
    if trace is None:
        return
    trace_store.add_mcp_call(
        trace,
        tool_name=tool_name,
        arguments=arguments,
        result_summary=result_summary,
        duration_ms=duration_ms,
        status=status,
        error=error,
    )


class TraceStore:
    """
    Thread-safe, tenant-scoped in-memory trace store for AI execution observability.
    Records real runtime execution spans without requiring database schema changes.
    """

    def __init__(self, max_traces: int = MAX_TRACES) -> None:
        self._lock = Lock()
        self._traces: deque[dict[str, Any]] = deque(maxlen=max_traces)

    def start_trace(
        self,
        *,
        clinic_id: str,
        user_id: str,
        conversation_id: str,
        message: str,
        endpoint: str = "/api/v1/chat/",
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        record: dict[str, Any] = {
            "trace_id": trace_id or uuid4().hex,
            "clinic_id": str(clinic_id),
            "user_id": str(user_id),
            "conversation_id": str(conversation_id),
            "endpoint": endpoint,
            "user_message": message,
            "intent": None,
            "workflow_action": None,
            "status": "running",
            "started_at": datetime.now(timezone.utc).isoformat(),
            "ended_at": None,
            "total_duration_ms": 0.0,
            "appointment_created": False,
            "requires_confirmation": False,
            "interrupted": False,
            "response_preview": None,
            "response": None,
            "error": None,
            "steps": [],
            "rag": None,
            "mcp_calls": [],
            "executed_nodes": [],
            "extracted_entities": {},
            "context_assembly": None,
            "llm_execution": None,
        }
        with self._lock:
            self._traces.appendleft(record)
        return record

    def add_step(
        self,
        trace: dict[str, Any],
        *,
        name: str,
        stage: str = "operational",
        status: str = "ok",
        duration_ms: float = 0.0,
        input_summary: Any = None,
        output_summary: Any = None,
        metadata: dict[str, Any] | None = None,
        error: str | None = None,
        parent: str | None = None,
    ) -> None:
        step = {
            "stage": stage,
            "name": name,
            "parent": parent,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "duration_ms": round(float(duration_ms), 2),
            "input_summary": input_summary,
            "output_summary": output_summary,
            "metadata": metadata or {},
            "error": error,
        }
        with self._lock:
            trace["steps"].append(step)
            if stage == "node" and name not in trace["executed_nodes"]:
                trace["executed_nodes"].append(name)
            if stage == "intent" and isinstance(output_summary, dict):
                trace["extracted_entities"] = {
                    k: v
                    for k, v in output_summary.items()
                    if v is not None and k not in ("error",)
                }
            if stage == "context" and isinstance(output_summary, dict):
                trace["context_assembly"] = output_summary
            if stage == "llm" and isinstance(output_summary, dict):
                trace["llm_execution"] = output_summary

    def set_rag_data(self, trace: dict[str, Any], rag_data: dict[str, Any]) -> None:
        with self._lock:
            trace["rag"] = rag_data

    def add_mcp_call(
        self,
        trace: dict[str, Any],
        *,
        tool_name: str,
        arguments: dict[str, Any],
        result_summary: Any,
        duration_ms: float,
        status: str = "ok",
        error: str | None = None,
    ) -> None:
        # Redact sensitive keys defensively.
        redacted_args = {
            k: ("***" if k.lower() in ("token", "password", "secret", "authorization") else v)
            for k, v in (arguments or {}).items()
        }
        entry = {
            "tool_name": tool_name,
            "arguments": redacted_args,
            "result_summary": result_summary,
            "duration_ms": round(float(duration_ms), 2),
            "status": status,
            "error": error,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        with self._lock:
            trace["mcp_calls"].append(entry)

    def finish_trace(
        self,
        trace: dict[str, Any],
        *,
        status: str = "ok",
        total_duration_ms: float = 0.0,
        result: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> None:
        with self._lock:
            trace["status"] = status
            trace["ended_at"] = datetime.now(timezone.utc).isoformat()
            trace["total_duration_ms"] = round(float(total_duration_ms), 2)
            trace["error"] = error
            if result:
                trace["intent"] = result.get("intent")
                trace["workflow_action"] = result.get("workflow_action")
                trace["appointment_created"] = bool(result.get("appointment_created", False))
                trace["requires_confirmation"] = bool(result.get("requires_confirmation", False))
                trace["interrupted"] = bool(result.get("__interrupt__"))
                resp = result.get("response") or ""
                trace["response"] = resp
                trace["response_preview"] = resp[:240]

                tool_result = result.get("tool_result") or {}
                if (
                    trace["rag"] is None
                    and result.get("intent") == "policy_question"
                    and isinstance(tool_result, dict)
                ):
                    trace["rag"] = {
                        "original_query": trace["user_message"],
                        "sources": tool_result.get("sources", []),
                        "generation_status": tool_result.get("generation_status"),
                        "citation_validation": tool_result.get("citation_validation"),
                        "candidates": [],
                        "counts": {},
                    }

    def list_traces(
        self,
        *,
        clinic_id: str,
        user_id: str | None = None,
        conversation_id: str | None = None,
        intent: str | None = None,
        status: str | None = None,
        q: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._traces)

        filtered = []
        q_lower = q.strip().lower() if q else None
        for t in items:
            if t["clinic_id"] != str(clinic_id):
                continue
            if user_id and t["user_id"] != str(user_id):
                continue
            if conversation_id and t["conversation_id"] != str(conversation_id):
                continue
            if intent and t.get("intent") != intent:
                continue
            if status and t.get("status") != status:
                continue
            if q_lower:
                haystack = f"{t.get('user_message', '')} {t.get('response_preview', '')} {t.get('trace_id', '')}".lower()
                if q_lower not in haystack:
                    continue
            filtered.append(
                {
                    "trace_id": t["trace_id"],
                    "conversation_id": t["conversation_id"],
                    "endpoint": t["endpoint"],
                    "user_message": t["user_message"],
                    "intent": t.get("intent"),
                    "workflow_action": t.get("workflow_action"),
                    "status": t["status"],
                    "started_at": t["started_at"],
                    "total_duration_ms": t["total_duration_ms"],
                    "appointment_created": t["appointment_created"],
                    "requires_confirmation": t["requires_confirmation"],
                    "interrupted": t["interrupted"],
                    "has_rag": t["rag"] is not None,
                    "mcp_call_count": len(t["mcp_calls"]),
                    "step_count": len(t["steps"]),
                    "error": t.get("error"),
                }
            )
            if len(filtered) >= limit:
                break
        return filtered

    def get_trace(
        self,
        *,
        trace_id: str,
        clinic_id: str,
        user_id: str | None = None,
    ) -> dict[str, Any] | None:
        with self._lock:
            for t in self._traces:
                if (
                    t["trace_id"] == trace_id
                    and t["clinic_id"] == str(clinic_id)
                    and (user_id is None or t["user_id"] == str(user_id))
                ):
                    return dict(t)
        return None

    def get_analytics(self, *, clinic_id: str, user_id: str | None = None) -> dict[str, Any]:
        with self._lock:
            items = [
                t
                for t in self._traces
                if t["clinic_id"] == str(clinic_id)
                and (user_id is None or t["user_id"] == str(user_id))
            ]

        total = len(items)
        by_intent: dict[str, int] = {}
        ok_count = 0
        err_count = 0
        rag_count = 0
        booking_created_count = 0
        durations: list[float] = []
        conversations: set[str] = set()

        for t in items:
            conversations.add(t["conversation_id"])
            intent = t.get("intent") or "unknown"
            by_intent[intent] = by_intent.get(intent, 0) + 1
            if t.get("status") == "ok":
                ok_count += 1
            elif t.get("status") == "error":
                err_count += 1
            if t.get("rag") is not None:
                rag_count += 1
            if t.get("appointment_created"):
                booking_created_count += 1
            if t.get("total_duration_ms", 0) > 0:
                durations.append(float(t["total_duration_ms"]))

        avg_ms = round(sum(durations) / len(durations), 1) if durations else 0.0
        return {
            "total_requests": total,
            "total_conversations": len(conversations),
            "successful_requests": ok_count,
            "failed_requests": err_count,
            "rag_requests": rag_count,
            "bookings_completed": booking_created_count,
            "avg_response_time_ms": avg_ms,
            "requests_by_intent": by_intent,
        }


trace_store = TraceStore()
