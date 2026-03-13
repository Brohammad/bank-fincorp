from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config import settings
from app.models.schemas import AuditRecord, ChatRequest, ChatResponse, Intent, NodeEvent
from app.services.mcp_client import McpClient
from app.utils.audit_store import AuditStore
from app.utils.checkpoint_store import CheckpointStore

from app.graph.orchestrator import build_orchestrator

from app.mcp_servers.core_banking import server as core_banking
from app.mcp_servers.credit import server as credit
from app.mcp_servers.fraud import server as fraud
from app.mcp_servers.compliance import server as compliance


def _simple_intents(text: str) -> list[Intent]:
    t = text.lower()
    intents: list[Intent] = []
    if any(k in t for k in ["balance", "account", "statement", "transactions"]):
        intents.append(Intent.ACCOUNT)
    if any(k in t for k in ["loan", "emi", "interest", "eligib", "mortgage"]):
        intents.append(Intent.LOAN)
    if any(k in t for k in ["fraud", "scam", "suspicious", "chargeback"]):
        intents.append(Intent.FRAUD)
    if any(k in t for k in ["kyc", "rbi", "compliance", "aml", "pep", "sanction"]):
        intents.append(Intent.COMPLIANCE)
    return intents or [Intent.ACCOUNT]


@dataclass
class ChatService:
    audit: AuditStore
    mcp: McpClient
    checkpoints: CheckpointStore
    _graph: Any | None = None

    _instance: "ChatService | None" = None

    @classmethod
    def singleton(cls) -> "ChatService":
        if cls._instance is None:
            cls._instance = cls(
                audit=AuditStore(settings.DATA_DIR),
                mcp=McpClient(base_url=settings.MCP_BASE_URL),
                checkpoints=CheckpointStore(settings.DATA_DIR),
            )
        return cls._instance

    def _compiled_graph(self) -> Any:
        if self._graph is None:
            self._graph = build_orchestrator(self.mcp)
        return self._graph

    def run(self, req: ChatRequest) -> ChatResponse:
        audit_id = self.audit.new_id()
        record = AuditRecord(
            audit_id=audit_id,
            conversation_id=req.conversation_id,
            customer_id=req.customer_id,
            message=req.message,
        )

        prior = self.checkpoints.load(req.conversation_id) or {}
        # Rehydrate persisted intent strings back into Intent enums.
        if isinstance(prior.get("intents"), list):
            prior["intents"] = _simple_intents(" ".join([str(x) for x in prior.get("intents", [])]))
        # Only carry forward safe, non-sensitive state. Avoid storing full tool outputs forever.
        state_in = {
            **{k: v for k, v in prior.items() if k in {"parsed", "intents", "risk_level", "requires_human"}},
            "conversation_id": req.conversation_id,
            "customer_id": req.customer_id,
            "message": req.message,
        }
        state_out = self._compiled_graph().invoke(state_in)

        # Save checkpoint for next turn. Keep it compact + safe.
        checkpoint = {
            "parsed": state_out.get("parsed"),
            "intents": [i.value for i in state_out.get("intents", [])],
            "risk_level": state_out.get("risk_level"),
            "requires_human": state_out.get("requires_human"),
            "latency": state_out.get("latency"),
        }
        self.checkpoints.save(req.conversation_id, checkpoint)

        record.intents = state_out.get("intents", [])
        record.risk_level = state_out.get("risk_level")
        record.requires_human = state_out.get("requires_human")
        record.events.extend(state_out.get("events", []))
        record.tool_calls.extend(state_out.get("tool_calls", []))

        # KG auditability
        record.kg_queries_log = state_out.get("kg_queries_log", [])  # type: ignore[attr-defined]
        record.kg_results = state_out.get("kg_results", {})  # type: ignore[attr-defined]

        # Persist latency into the audit trail (if present) in a stable way.
        latency = state_out.get("latency")
        if isinstance(latency, dict):
            record.events.append(NodeEvent(node="latency", status="finished", payload={"latency": latency}))

        response = state_out.get("response") or ""

        record.final_response = response
        self.audit.save(record)

        return ChatResponse(
            conversation_id=req.conversation_id,
            response=response,
            intents=record.intents,
            risk_level=record.risk_level,
            requires_human=record.requires_human,
            audit_id=audit_id,
        )
