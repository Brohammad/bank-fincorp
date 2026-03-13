from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.services.chat_service import ChatService

router = APIRouter(prefix="/audit", tags=["audit"])


def _service() -> ChatService:
    return ChatService.singleton()


@router.get("/{audit_id}")
def get_audit(audit_id: str) -> dict:
    record = _service().audit.load(audit_id)
    if record is None:
        raise HTTPException(status_code=404, detail="audit_id not found")
    return record.model_dump()
