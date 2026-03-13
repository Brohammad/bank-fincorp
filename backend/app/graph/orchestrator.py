from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Any, Dict, List, Literal, Optional, TypedDict, cast

from langgraph.channels import LastValue

from langgraph.graph import StateGraph

from app.knowledge_graph.neo4j_client import Neo4jClient

from app.config import settings
from app.models.schemas import Intent, NodeEvent, ToolCall
from app.services.chains import normalize_intents, safe_json_dumps
from app.services.mcp_client import McpClient
from app.utils.latency import LatencyTracker

from app.mcp_servers.compliance import server as compliance
from app.mcp_servers.core_banking import server as core_banking
from app.mcp_servers.credit import server as credit
from app.mcp_servers.fraud import server as fraud


class GraphState(TypedDict, total=False):
    # These identity fields shouldn't be merged from multiple parallel nodes.
    # Using LastValue prevents InvalidUpdateError when multiple branches emit
    # the same value in a single step.
    conversation_id: Annotated[str, _merge_last]
    customer_id: Annotated[Optional[str], _merge_last]
    message: Annotated[str, _merge_last]

    parsed: Annotated[Dict[str, Any], _merge_last]
    intents: Annotated[List[Intent], _merge_last]

    # Auditability: these are appended/merged across parallel nodes.
    tool_calls: Annotated[List[ToolCall], _merge_tool_calls]
    tool_results: Annotated[Dict[str, Any], _merge_dict]
    kg_queries_log: Annotated[List[str], _merge_str_list]

    # Results from KG traversals (kept separate from MCP tool results).
    kg_results: Annotated[Dict[str, Any], _merge_dict]

    # Risk + HITL
    risk_level: Annotated[str, _merge_last]  # low | medium | high
    requires_human: Annotated[bool, _merge_bool_or]

    response: str
    events: Annotated[List[NodeEvent], _merge_events]

    # Latency measurement (filled by LatencyTracker snapshot)
    latency: Annotated[Dict[str, Any], _merge_last]


def _merge_events(a: List[NodeEvent] | None, b: List[NodeEvent] | None) -> List[NodeEvent]:
    """Reducer for concurrent event-list writes: concatenate."""

    return (a or []) + (b or [])


def _merge_tool_calls(a: List[ToolCall] | None, b: List[ToolCall] | None) -> List[ToolCall]:
    """Reducer for concurrent tool-call writes: concatenate."""

    return (a or []) + (b or [])


def _merge_str_list(a: List[str] | None, b: List[str] | None) -> List[str]:
    return (a or []) + (b or [])


def _merge_dict(a: Dict[str, Any] | None, b: Dict[str, Any] | None) -> Dict[str, Any]:
    out: Dict[str, Any] = dict(a or {})
    out.update(b or {})
    return out


def _merge_bool_or(a: bool | None, b: bool | None) -> bool:
    return bool(a) or bool(b)


def _merge_last(a: Any, b: Any) -> Any:
    """Reducer for concurrent writes: keep the last value."""

    return b


@dataclass
class Orchestrator:
    """LangGraph orchestration for the banking assistant.

    Contract:
    - Input: message + ids
    - Output: response + tool_calls + node events
    - No direct persistence (ChatService handles AuditStore)
    """

    mcp: McpClient

    def _latency(self, state: GraphState) -> LatencyTracker:
        tracker = state.get("_latency_tracker")  # type: ignore[assignment]
        if tracker is None:
            tracker = LatencyTracker()
            state["_latency_tracker"] = tracker  # type: ignore[typeddict-unknown-key]
        return tracker

    def _node_start(self, state: GraphState, node: str) -> None:
        self._latency(state).start_node(node)
        self._event(state, node, "started")

    def _node_finish(self, state: GraphState, node: str, payload: dict[str, Any] | None = None) -> None:
        tracker = self._latency(state)
        tracker.finish_node(node)
        state["latency"] = tracker.snapshot()
        self._event(state, node, "finished", payload)

    def _event(
        self,
        state: GraphState,
        node: str,
        status: Literal["started", "finished", "error"],
        payload: dict[str, Any] | None = None,
    ) -> None:
        state.setdefault("events", []).append(NodeEvent(node=node, status=status, payload=payload or {}))

    def _call_tool(
        self,
        state: GraphState,
        tool_name: str,
        fn: Any,
        **kwargs: Any,
    ) -> None:
        """Call a tool function and record call + output for audit."""

        # If MCP HTTP mode is enabled, prefer calling via the mounted FastMCP
        # servers. We still keep the in-process fallback for stability.
        if settings.MCP_MODE.lower() == "http":
            # tool_name convention in this repo: "domain.tool" (e.g. "credit.get_credit_score")
            # FastMCP server mount: /mcp/<server>/tools/<tool>
            try:
                server, tool = tool_name.split(".", 1)
            except ValueError:
                server, tool = "core_banking", tool_name

            tc = self.mcp.call_http(server=server, tool=tool, payload=kwargs)
            state.setdefault("tool_calls", []).append(tc)
            if tc.error:
                state.setdefault("tool_results", {})[tool_name] = {"ok": False, "error": tc.error}
            else:
                state.setdefault("tool_results", {})[tool_name] = {"ok": True, "output": tc.output}
            return

        call = ToolCall(tool=tool_name, input=kwargs)
        state.setdefault("tool_calls", []).append(call)
        try:
            out = fn(**kwargs)
            call.output = out
            state.setdefault("tool_results", {})[tool_name] = {"ok": True, "output": out}
        except Exception as e:  # don't fail the whole graph on tool issues
            call.error = str(e)
            state.setdefault("tool_results", {})[tool_name] = {"ok": False, "error": str(e)}

    def account_tools(self, state: GraphState) -> GraphState:
        if Intent.ACCOUNT not in state.get("intents", []):
            return state
        self._node_start(state, "account_tools")
        customer_id = state.get("customer_id") or "C001"
        self._call_tool(
            state,
            "core_banking.get_account_summary",
            core_banking.get_account_summary,
            customer_id=customer_id,
        )
        self._node_finish(state, "account_tools")
        return state

    def credit_tools(self, state: GraphState) -> GraphState:
        if Intent.LOAN not in state.get("intents", []):
            return state
        self._node_start(state, "credit_tools")
        customer_id = state.get("customer_id") or "C001"
        self._call_tool(state, "credit.get_credit_score", credit.get_credit_score, customer_id=customer_id)
        self._call_tool(
            state,
            "credit.check_loan_eligibility",
            credit.check_loan_eligibility,
            customer_id=customer_id,
            amount=100000,
            loan_type="PERSONAL",
        )
        self._node_finish(state, "credit_tools")
        return state

    def fraud_tools(self, state: GraphState) -> GraphState:
        if Intent.FRAUD not in state.get("intents", []):
            return state
        self._node_start(state, "fraud_tools")
        customer_id = state.get("customer_id") or "C001"
        self._call_tool(state, "fraud.get_fraud_alerts", fraud.get_fraud_alerts, customer_id=customer_id)

        # HITL escalation for high-risk fraud.
        if state.get("risk_level") == "high":
            state["requires_human"] = True
        self._node_finish(state, "fraud_tools", {"requires_human": state.get("requires_human")})
        return state

    def compliance_tools(self, state: GraphState) -> GraphState:
        if Intent.COMPLIANCE not in state.get("intents", []):
            return state
        self._node_start(state, "compliance_tools")
        customer_id = state.get("customer_id") or "C001"
        self._call_tool(state, "compliance.get_kyc_status", compliance.get_kyc_status, customer_id=customer_id)
        self._node_finish(state, "compliance_tools")
        return state

    def kg_reasoning(self, state: GraphState) -> GraphState:
        """Explicit KG traversal(s) for multi-hop reasoning.

        Contract:
        - Only runs safe, read-only traversals.
        - Logs every traversal into kg_queries_log for auditability.
        - Stores outputs under state['kg_results'][<name>].

        Note: If Neo4j isn't configured/running, this node degrades gracefully
        (records an error payload but doesn't fail the whole graph).
        """

        self._node_start(state, "kg_reasoning")

        intents = state.get("intents", [])
        customer_id = state.get("customer_id") or "C001"
        msg = str(state.get("message", ""))
        out: Dict[str, Any] = {}

        # Scenario-aligned traversals. Keep queries small and bounded.
        try:
            if Intent.ACCOUNT in intents:
                # Accounts + last activity date (supports inactivity scenario).
                name = "customer_accounts"
                params = {"customer_id": customer_id}
                self._kg_log(state, name, params)
                q = """
                MATCH (c:Customer {id: $customer_id})-[:HAS_ACCOUNT]->(a:Account)
                RETURN a.id AS account_id, a.type AS type, a.status AS status, a.last_txn_date AS last_txn_date
                ORDER BY a.last_txn_date DESC
                LIMIT 20
                """
                out[name] = {"ok": True, "rows": self._kg_run(q, **params)}

            if Intent.LOAN in intents:
                # Existing loans for DTI / eligibility context.
                name = "customer_loans"
                params = {"customer_id": customer_id}
                self._kg_log(state, name, params)
                q = """
                MATCH (c:Customer {id: $customer_id})-[:HAS_LOAN]->(l:Loan)
                RETURN l.id AS loan_id, l.type AS type, l.emi AS emi, l.outstanding AS outstanding, l.status AS status
                ORDER BY l.status ASC
                LIMIT 20
                """
                out[name] = {"ok": True, "rows": self._kg_run(q, **params)}

            if Intent.COMPLIANCE in intents:
                # Regulations linked to loan products.
                name = "product_regulations"
                params = {"query": msg[:200]}
                self._kg_log(state, name, params)
                q = """
                MATCH (p:Product)-[:GOVERNED_BY]->(r:RegulationRule)
                RETURN p.name AS product, r.source AS source, r.id AS rule_id, r.description AS description
                LIMIT 25
                """
                out[name] = {"ok": True, "rows": self._kg_run(q)}

            if Intent.FRAUD in intents:
                # Fraud network: linked customers via shared payee/device/etc.
                name = "fraud_network"
                params = {"customer_id": customer_id}
                self._kg_log(state, name, params)
                q = """
                MATCH (c:Customer {id: $customer_id})-[l:LINKED_TO]->(other:Customer)
                RETURN other.id AS other_customer_id, l.reason AS reason
                LIMIT 25
                """
                out[name] = {"ok": True, "rows": self._kg_run(q, **params)}

        except Exception as e:
            # Degrade gracefully: keep tests and API stable even without Neo4j.
            out.setdefault("_error", {"ok": False, "error": str(e)})

        if out:
            state.setdefault("kg_results", {}).update(out)

        self._node_finish(state, "kg_reasoning", {"queries": len(state.get("kg_queries_log", []))})
        return state

    def aggregate(self, state: GraphState) -> GraphState:
        self._node_start(state, "aggregator")
        state["response"] = "\n".join(_snippet_from_tool_results(state))
        self._node_finish(state, "aggregator")
        return state

    def format_response(self, state: GraphState) -> GraphState:
        # Placeholder node for Gemini formatter chain.
        self._node_start(state, "response_formatter")
        self._node_finish(state, "response_formatter", _format_response_payload(state))
        return state

    def parse_query(self, state: GraphState) -> GraphState:
        self._node_start(state, "query_parser")

        # MVP: keep deterministic parsing until Gemini is wired in at runtime.
        # If you want live Gemini parsing, we can swap this node to use build_chains().
        msg = str(state.get("message", "")).lower()
        intents: list[str] = []
        if any(
            k in msg
            for k in [
                "balance",
                "account",
                "statement",
                "transactions",
                "transfer",
                "upi",
                "debit",
                "credit",
                "emi",
                "upgrade",
                "premium",
            ]
        ):
            intents.append("account")
        if any(k in msg for k in ["loan", "emi", "interest", "eligib", "mortgage", "home loan", "personal loan", "msme"]):
            intents.append("loan")
        if any(k in msg for k in ["fraud", "scam", "suspicious", "chargeback", "unauthorized", "didn't make", "didnt make", "unknown transaction"]):
            intents.append("fraud")
        if any(k in msg for k in ["kyc", "rbi", "compliance", "aml", "pep", "sanction", "document", "documents", "upgrade", "premium"]):
            intents.append("compliance")
        if not intents:
            intents = ["account"]

        parsed = {
            "intents": intents,
            "customer_id": state.get("customer_id"),
            "entities": {"account_id": None, "loan_type": None, "amount": None, "payee_id": None},
            "notes": "heuristic parser (swap to Gemini JSON parser chain)",
        }
        state["parsed"] = parsed
        state["intents"] = normalize_intents(intents)

        self._node_finish(state, "query_parser", {"intents": intents})
        return state

    def route(self, state: GraphState) -> str:
        self._event(state, "router", "started")
        intents = state.get("intents", [])
        selected = [i.value for i in intents]
        self._event(state, "router", "finished", {"selected": selected})
        # Next node name isn't used for fan-out; we always run the same tool nodes.
        return "tools"

    def router_node(self, state: GraphState) -> GraphState:
        """Router node that also sets basic risk flags.

        This keeps the rest of the graph purely functional: later nodes can
        make conditional decisions based on `intents`, `risk_level`, etc.
        """

        self._node_start(state, "router")

        intents = state.get("intents", [])
        msg = str(state.get("message", "")).lower()

        # Basic risk heuristic: high value dispute keywords.
        risk_level = "low"
        if Intent.FRAUD in intents:
            risk_level = "medium"
            if any(k in msg for k in ["didn't make", "i didnt", "unknown", "unauthorized", "scam"]):
                risk_level = "high"

        state["risk_level"] = risk_level
        state.setdefault("requires_human", False)

        self._node_finish(state, "router", {"intents": [i.value for i in intents], "risk_level": risk_level})
        return state

    def _kg_run(self, query: str, **params: Any) -> List[Dict[str, Any]]:
        client = Neo4jClient.from_settings()
        driver = client.driver()
        try:
            with driver.session(**client.session_kwargs()) as session:
                # Pylance can be overly strict with neo4j's LiteralString types.
                # Runtime accepts dynamic query strings.
                rows = [r.data() for r in session.run(cast(Any, query), **params)]
            return rows
        finally:
            driver.close()

    def _kg_log(self, state: GraphState, name: str, params: Dict[str, Any]) -> None:
        # Keep it human-readable and stable in audits.
        state.setdefault("kg_queries_log", []).append(f"{name} {safe_json_dumps(params)}")


class HumanInterrupt(Exception):
    """Used to signal a human-in-the-loop escalation."""

    def __init__(self, message: str, payload: Dict[str, Any] | None = None):
        super().__init__(message)
        self.payload = payload or {}


def _snippet_from_tool_results(state: GraphState) -> list[str]:
    intents = [i.value for i in state.get("intents", [])]
    snippets: list[str] = [f"Detected intents: {', '.join(intents)}."]

    tb = state.get("tool_results", {}).get("core_banking.get_account_summary", {}).get("output", {}) or {}
    if tb:
        snippets.append(f"Total balance across accounts: {tb.get('total_balance')}")

    elig = state.get("tool_results", {}).get("credit.check_loan_eligibility", {}).get("output", {}) or {}
    if elig:
        snippets.append(
            f"Loan eligibility for 100000 PERSONAL: {'approved' if elig.get('approved') else 'not approved'} (score {elig.get('credit_score')})"
        )

    fa = state.get("tool_results", {}).get("fraud.get_fraud_alerts", {}).get("output", {}) or {}
    if fa:
        snippets.append(f"Fraud alerts found: {len(fa.get('alerts', []))}")

    kyc = state.get("tool_results", {}).get("compliance.get_kyc_status", {}).get("output", {}) or {}
    if kyc:
        snippets.append(f"KYC status: {kyc.get('kyc_status')}")

    # Minimal KG grounding snippet.
    kg = state.get("kg_results", {}) or {}
    if kg:
        ok_queries = [k for k, v in kg.items() if isinstance(v, dict) and v.get("ok")]
        if ok_queries:
            snippets.append(f"KG traversals executed: {', '.join(ok_queries)}")

    return snippets


def _format_response_payload(state: GraphState) -> dict[str, Any]:
    return {
        "parsed": state.get("parsed"),
        "tool_results": safe_json_dumps(state.get("tool_results", {})),
        "kg_queries_log": state.get("kg_queries_log", []),
        "risk_level": state.get("risk_level"),
        "requires_human": state.get("requires_human"),
    }


def build_orchestrator(mcp: McpClient) -> Any:
    orch = Orchestrator(mcp=mcp)

    g = StateGraph(GraphState)
    g.add_node("query_parser", orch.parse_query)
    g.add_node("router", orch.router_node)
    g.add_node("account_tools", orch.account_tools)
    g.add_node("credit_tools", orch.credit_tools)
    g.add_node("fraud_tools", orch.fraud_tools)
    g.add_node("compliance_tools", orch.compliance_tools)
    g.add_node("kg_reasoning", orch.kg_reasoning)
    g.add_node("aggregator", orch.aggregate)
    g.add_node("response_formatter", orch.format_response)

    g.set_entry_point("query_parser")
    # Route: for now always run tool nodes; each node self-gates by intent.
    g.add_edge("query_parser", "router")
    g.add_edge("router", "account_tools")
    g.add_edge("router", "credit_tools")
    g.add_edge("router", "fraud_tools")
    g.add_edge("router", "compliance_tools")
    # KG reasoning: run once after tool fan-out completes.
    g.add_edge("account_tools", "kg_reasoning")
    g.add_edge("credit_tools", "kg_reasoning")
    g.add_edge("fraud_tools", "kg_reasoning")
    g.add_edge("compliance_tools", "kg_reasoning")
    g.add_edge("kg_reasoning", "aggregator")
    g.add_edge("aggregator", "response_formatter")
    g.set_finish_point("response_formatter")

    return g.compile()
