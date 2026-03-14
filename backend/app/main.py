from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.health import router as health_router
from app.routes.chat import router as chat_router
from app.routes.audit import router as audit_router
from app.routes.stream import router as stream_router
from app.routes.kg import router as kg_router

# MCP transport is optional at runtime: in some environments the FastMCP
# dependency may not be installed. The core demo still works using in-process
# tools, so we mount MCP only when available.
try:  # pragma: no cover
    from app.mcp_transport.servers import mount_all as mount_mcp_servers
except Exception:  # noqa: BLE001  # pragma: no cover
    mount_mcp_servers = None


def create_app() -> FastAPI:
    app = FastAPI(title="FinCore Banking Assistant API")

    # Dev-friendly CORS so the Next.js UI can call the API locally (including SSE).
    # Tighten this for production deployments.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:3001",
            "http://127.0.0.1:3001",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(chat_router)
    app.include_router(stream_router)
    app.include_router(audit_router)
    app.include_router(kg_router)

    # Real MCP transport (FastMCP) mounted inside the API server.
    # This keeps the demo single-process while satisfying the MCP deliverable.
    if mount_mcp_servers is not None:
        mount_mcp_servers(app, prefix="/mcp")
    return app


app = create_app()
