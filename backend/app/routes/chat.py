from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.models.schemas import ChatRequest, ChatResponse
from app.services.chat_service import ChatService

router = APIRouter(prefix="/chat", tags=["chat"])


def _service() -> ChatService:
    return ChatService.singleton()


@router.post("", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    if req.stream:
        raise HTTPException(status_code=400, detail="Use /chat/stream for streaming")
    return _service().run(req)
