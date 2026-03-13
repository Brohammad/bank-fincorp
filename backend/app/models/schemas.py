from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class Intent(str, Enum):
    ACCOUNT = "account"
    LOAN = "loan"
    FRAUD = "fraud"
    COMPLIANCE = "compliance"


class ChatRequest(BaseModel):
    conversation_id: str = Field(..., description="Stable id for checkpointing")
    customer_id: Optional[str] = None
    message: str
    stream: bool = False


class ToolCall(BaseModel):
    tool: str
    input: dict[str, Any]
    output: dict[str, Any] | None = None
    error: str | None = None
    started_at: datetime = Field(default_factory=datetime.utcnow)
    finished_at: datetime | None = None


class NodeEvent(BaseModel):
    node: str
    status: Literal["started", "finished", "error"]
    ts: datetime = Field(default_factory=datetime.utcnow)
    payload: dict[str, Any] = Field(default_factory=dict)


class ChatResponse(BaseModel):
    conversation_id: str
    response: str
    intents: list[Intent] = Field(default_factory=list)
    risk_level: str | None = None
    requires_human: bool | None = None
    audit_id: str | None = None


class AuditRecord(BaseModel):
    audit_id: str
    conversation_id: str
    customer_id: str | None = None
    message: str
    intents: list[Intent] = Field(default_factory=list)
    risk_level: str | None = None
    requires_human: bool | None = None
    events: list[NodeEvent] = Field(default_factory=list)
    tool_calls: list[ToolCall] = Field(default_factory=list)
    kg_queries_log: list[str] = Field(default_factory=list)
    kg_results: dict[str, Any] = Field(default_factory=dict)
    final_response: str | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
