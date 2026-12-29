
from contextlib import asynccontextmanager, AsyncExitStack
import sys
from pathlib import Path
from fastmcp.client.transports import StdioTransport
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from fastmcp import Client

from app.core.config import settings
from app.agent.graph import build_receptionist_graph
from app.api.v1.auth import router as auth_router
from app.api.v1.appointments import router as appointments_router
from app.api.v1.doctors import router as doctors_router
from app.api.v1.observability import router as observability_router
from app.api.v1.chat import router as chat_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    database_url = settings.DATABASE_URL.replace(
        "postgresql+psycopg://",
        "postgresql://",
        1,
    )

    pool = AsyncConnectionPool(
        conninfo=database_url,
        min_size=1,
        max_size=10,
        kwargs={"autocommit": True},
        open=False,
    )

    async with AsyncExitStack() as exit_stack:
        try:
            # Start asynchronous PostgreSQL connection pool.
            await pool.open(wait=True)

            # Initialize persistent asynchronous LangGraph checkpointing.
            checkpointer = AsyncPostgresSaver(pool)
            await checkpointer.setup()

            app.state.receptionist_graph = build_receptionist_graph(
                checkpointer=checkpointer
            )
            app.state.checkpointer = checkpointer

            # Start MCP server as a managed subprocess.
            backend_dir = Path(__file__).resolve().parents[1]

            mcp_transport = StdioTransport(
                command=sys.executable,
                args=["-m", "app.mcp_server.server"],
                cwd=str(backend_dir),
            )

            mcp_client = await exit_stack.enter_async_context(
                Client(mcp_transport)
            )

            # Discover registered MCP tools.
            mcp_tools = await mcp_client.list_tools()

            app.state.mcp_client = mcp_client
            app.state.mcp_tools = mcp_tools

            print(
                f"MCP connected. Discovered {len(mcp_tools)} tools."
            )

            yield

        finally:
            await pool.close()



app = FastAPI(
    title=settings.APP_NAME,
    description="AI-powered dental clinic receptionist and appointment management system",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://192.168.1.6:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(
    auth_router,
    prefix="/api/v1",
)

app.include_router(
    appointments_router,
    prefix="/api/v1",
)

app.include_router(
    doctors_router,
    prefix="/api/v1",
)

app.include_router(
    observability_router,
    prefix="/api/v1",
)

app.include_router(chat_router, prefix="/api/v1")



@app.get("/")
async def root():
    return {
        "application": settings.APP_NAME,
        "status": "running",
        "version": settings.APP_VERSION,
    }


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "clinicflow-backend",
        "environment": settings.ENVIRONMENT,
    }
