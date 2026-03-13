from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

import httpx

from app.models.schemas import ToolCall


@dataclass
class McpClient:
    """MVP in-process MCP client.

    For now we call Python functions directly and capture tool-call audit.
    Later we can swap to actual MCP transport without changing callers.
    """

    base_url: str | None = None

    def call(self, tool_name: str, fn: Callable[..., Any], /, **kwargs: Any) -> ToolCall:
        tc = ToolCall(tool=tool_name, input=dict(kwargs))
        try:
            out = fn(**kwargs)
            tc.output = out if isinstance(out, dict) else {"result": out}
        except Exception as e:  # noqa: BLE001
            tc.error = f"{type(e).__name__}: {e}"
        finally:
            tc.finished_at = datetime.utcnow()
        return tc

    def call_http(self, server: str, tool: str, payload: dict[str, Any]) -> ToolCall:
        """Call a tool over MCP HTTP transport.

        We mount FastMCP under: /mcp/<server>

        Note: we keep this intentionally lightweight so the rest of the codebase
        doesn't depend on MCP client internals.
        """

        tc = ToolCall(tool=f"{server}.{tool}", input=dict(payload))
        tc.started_at = datetime.utcnow()
        try:
            if not self.base_url:
                raise RuntimeError("McpClient.base_url not configured")

            # FastMCP ASGI app exposes a simple JSON tool invocation endpoint.
            # Convention: POST /tools/<tool>
            url = f"{self.base_url.rstrip('/')}/mcp/{server}/tools/{tool}"

            with httpx.Client(timeout=3.5) as client:
                r = client.post(url, json=payload)
                r.raise_for_status()
                out = r.json()
                tc.output = out if isinstance(out, dict) else {"result": out}
        except Exception as e:  # noqa: BLE001
            tc.error = f"{type(e).__name__}: {e}"
        finally:
            tc.finished_at = datetime.utcnow()
        return tc
