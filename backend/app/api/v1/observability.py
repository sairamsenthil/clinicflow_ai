import urllib.request
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.dependencies import get_current_user, get_db
from app.core.config import settings
from app.models.users.user import User
from app.services.observability.trace_store import trace_store

router = APIRouter(
    prefix="/observability",
    tags=["Observability"],
)


@router.get("/traces", status_code=status.HTTP_200_OK)
def list_execution_traces(
    conversation_id: str | None = Query(default=None),
    intent: str | None = Query(default=None),
    trace_status: str | None = Query(default=None, alias="status"),
    q: str | None = Query(default=None, max_length=200),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
):
    user_filter = None if current_user.role == "admin" else str(current_user.id)
    return {
        "traces": trace_store.list_traces(
            clinic_id=str(current_user.clinic_id),
            user_id=user_filter,
            conversation_id=conversation_id,
            intent=intent,
            status=trace_status,
            q=q,
            limit=limit,
        )
    }


@router.get("/traces/{trace_id}", status_code=status.HTTP_200_OK)
def get_execution_trace(
    trace_id: str,
    current_user: User = Depends(get_current_user),
):
    user_filter = None if current_user.role == "admin" else str(current_user.id)
    trace = trace_store.get_trace(
        trace_id=trace_id,
        clinic_id=str(current_user.clinic_id),
        user_id=user_filter,
    )
    if trace is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Execution trace not found.",
        )
    return trace


@router.get("/analytics", status_code=status.HTTP_200_OK)
def get_ai_analytics(
    current_user: User = Depends(get_current_user),
):
    user_filter = None if current_user.role == "admin" else str(current_user.id)
    return trace_store.get_analytics(
        clinic_id=str(current_user.clinic_id),
        user_id=user_filter,
    )


@router.get("/graph", status_code=status.HTTP_200_OK)
def get_graph_topology(
    request: Request,
    current_user: User = Depends(get_current_user),
):
    graph = getattr(request.app.state, "receptionist_graph", None)
    if graph is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Receptionist graph is unavailable.",
        )
    drawable = graph.get_graph()
    nodes = [
        {"id": node_id, "label": node_id.replace("_", " ").title()}
        for node_id in drawable.nodes.keys()
    ]
    edges = [
        {
            "source": edge.source,
            "target": edge.target,
            "conditional": bool(edge.conditional),
        }
        for edge in drawable.edges
    ]
    return {"nodes": nodes, "edges": edges}


@router.get("/health", status_code=status.HTTP_200_OK)
def get_system_health(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    components: list[dict] = []

    # 1. FastAPI
    components.append({
        "name": "FastAPI Backend",
        "status": "healthy",
        "detail": f"v{settings.APP_VERSION} ({settings.ENVIRONMENT})",
    })

    # 2. PostgreSQL
    try:
        db.execute(text("SELECT 1"))
        components.append({
            "name": "PostgreSQL Database",
            "status": "healthy",
            "detail": "Connected",
        })
    except Exception:
        components.append({
            "name": "PostgreSQL Database",
            "status": "unhealthy",
            "detail": "Database query failed",
        })

    # 3. Ollama LLM
    try:
        with urllib.request.urlopen(
            f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=2
        ) as resp:
            ok = resp.status == 200
        components.append({
            "name": "Ollama Server",
            "status": "healthy" if ok else "degraded",
            "detail": f"Model: {settings.OLLAMA_CHAT_MODEL}",
        })
    except Exception:
        components.append({
            "name": "Ollama Server",
            "status": "unhealthy",
            "detail": f"Unreachable at {settings.OLLAMA_BASE_URL}",
        })

    # 4. MCP Server
    mcp_tools = getattr(request.app.state, "mcp_tools", None)
    mcp_client = getattr(request.app.state, "mcp_client", None)
    components.append({
        "name": "MCP Server",
        "status": "healthy" if mcp_client is not None else "unhealthy",
        "detail": (
            f"{len(mcp_tools)} tools registered"
            if mcp_tools is not None
            else "Not connected"
        ),
    })

    # 5. LangGraph Checkpointer
    checkpointer = getattr(request.app.state, "checkpointer", None)
    components.append({
        "name": "LangGraph Checkpointer",
        "status": "healthy" if checkpointer is not None else "unhealthy",
        "detail": type(checkpointer).__name__ if checkpointer else "Not configured",
    })

    # 6. ChromaDB storage path
    from pathlib import Path
    chroma_path = Path(settings.CHROMA_PERSIST_DIRECTORY)
    components.append({
        "name": "ChromaDB Vector Store",
        "status": "healthy" if chroma_path.exists() else "degraded",
        "detail": "Storage directory present" if chroma_path.exists() else "Directory not initialized",
    })

    overall = (
        "healthy"
        if all(c["status"] == "healthy" for c in components)
        else "degraded"
    )
    return {"status": overall, "components": components}
