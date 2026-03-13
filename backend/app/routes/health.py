from fastapi import APIRouter
from fastapi import Request

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/health/mcp")
def mcp_health(request: Request) -> dict:
    """Report whether MCP transport is mounted.

    We mount FastMCP apps under /mcp/* when the optional dependency is
    available. This endpoint lets us demonstrate MCP transport quickly.
    """

    prefixes = ["/mcp/core_banking", "/mcp/credit", "/mcp/fraud", "/mcp/compliance"]
    mounted = []
    for p in prefixes:
        # Starlette stores mounted apps under app.router.routes.
        if any(getattr(r, "path", None) == p for r in request.app.router.routes):
            mounted.append(p)
    return {"mounted": bool(mounted), "servers": mounted}
