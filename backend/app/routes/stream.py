from __future__ import annotations

import json
from typing import Iterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.models.schemas import ChatRequest
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


def _service() -> ChatService:
    return ChatService.singleton()


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


@router.post("/stream")
def chat_stream(req: ChatRequest) -> StreamingResponse:
    def gen() -> Iterator[str]:
        # MVP streaming: emit meta, then replay audit events and tool calls.
        # NOTE: since ChatService.run() is synchronous today, the events are
        # emitted after the run completes. When we switch to LangGraph streaming,
        # this generator can become truly incremental.
        yield _sse("meta", {"conversation_id": req.conversation_id, "customer_id": req.customer_id})

        resp = _service().run(req)

        if resp.audit_id:
            yield _sse("audit", {"audit_id": resp.audit_id})

            record = _service().audit.load(resp.audit_id)
            for ev in record.events:
                yield _sse(
                    "node",
                    {
                        "node": ev.node,
                        "status": ev.status,
                        "ts": ev.ts.isoformat(),
                        "payload": ev.payload,
                    },
                )

            for tc in record.tool_calls:
                yield _sse(
                    "tool",
                    {
                        "tool": tc.tool,
                        "input": tc.input,
                        "output": tc.output,
                        "error": tc.error,
                        "started_at": tc.started_at.isoformat(),
                        "finished_at": tc.finished_at.isoformat() if tc.finished_at else None,
                    },
                )

        yield _sse("final", resp.model_dump())

    return StreamingResponse(gen(), media_type="text/event-stream")
