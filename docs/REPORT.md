# FinCore Intelligent Banking Assistant — Prototype Report

Date: 2026-03-13

## What this repo delivers

This prototype implements the FinCore case study requirements using:

- **FastAPI backend** providing `/chat`, `/chat/stream`, `/audit/{audit_id}`, and `/kg/*` endpoints.
- **LangGraph StateGraph** coordinating a Router → specialist agent nodes → Aggregator → Formatter.
- **4 MCP-like mock tool servers** (core banking, credit, fraud, compliance), each with typed tools + unit tests.
- **Real MCP transport (FastMCP)** mounted under `/mcp/*` so tools are callable over HTTP in addition to in-process use.
- **Knowledge Graph layer** backed by Neo4j queries (Cypher files) and JSON API endpoints.
- **Auditability**: every node emits `NodeEvent` records and all tool calls are captured as `ToolCall` entries.
- **Latency reporting**: per scenario report generated under `backend/reports/latency_report.json`.
- **Checkpointing across turns**: basic conversation state persisted by `conversation_id`.

## Architecture

See `docs/diagrams/architecture.mmd`.

### Execution flow (high level)

1. A user query hits `POST /chat`.
2. The backend invokes the compiled LangGraph.
3. Router sets intents and risk flags.
4. Specialist nodes call tools via MCP-like modules (mock tool servers).
5. Aggregator synthesizes results and produces the final response.
6. Audit records are persisted (including tool calls and per-node events).

## Knowledge Graph

- Schema overview in `docs/diagrams/kg_er.mmd`.
- Cypher queries live in `backend/app/knowledge_graph/queries/*.cypher`.
- KG API endpoints are exposed under `/kg/*`.

## 8 test scenarios

We added a full end-to-end suite:

- `backend/tests/test_e2e_scenarios.py`

These tests cover all 8 scenarios listed in `chatpwc.txt` and validate tool usage and HITL signaling (Scenario 3).

## Latency

A helper script runs each scenario multiple times and writes a JSON report:

- Script: `backend/scripts/run_latency_report.py`
- Output: `backend/reports/latency_report.json`

Note: numbers produced by `TestClient` runs represent in-process timings on the current machine. For real SLA validation, run the backend via Uvicorn and measure over HTTP.

## Checkpointing

Conversation state is stored on disk by `conversation_id`:

- `data/checkpoints/<conversation_id>.json`

This allows multi-turn flows to carry over high-level context. The current implementation persists a compact, safe subset of state.

## Audit trail samples

You can generate audit samples by running the backend tests or the scenario runner; every `/chat` call produces an `audit_id` retrievable via `/audit/{audit_id}`.

Next: we can add a script to export 3 sample audits into `docs/audits/` for submission packaging.

## MCP transport (real)

This prototype includes **real MCP transport** using **FastMCP**, mounted inside the same FastAPI app (single-process demo).

### Mounted servers

The MCP servers are available under:

- `/mcp/core_banking`
- `/mcp/credit`
- `/mcp/fraud`
- `/mcp/compliance`

### Tool invocation route

FastMCP exposes tools via:

- `POST /mcp/<server>/tools/<tool>`

Examples:

```bash
curl -s http://localhost:8000/mcp/core_banking/tools/get_account_summary \
	-H 'Content-Type: application/json' \
	-d '{"customer_id":"C001"}'
```

```bash
curl -s http://localhost:8000/mcp/fraud/tools/score_transaction_risk \
	-H 'Content-Type: application/json' \
	-d '{"transaction_id":"T0001"}'
```

### Tests

Two minimal transport integration tests validate these endpoints when MCP is mounted:

- `backend/tests/test_mcp_http_transport.py`

## MCP transport (HTTP)

For rubric-aligned MCP compliance, the backend mounts FastMCP servers under:

- `/mcp/core_banking/tools/*`
- `/mcp/credit/tools/*`
- `/mcp/fraud/tools/*`
- `/mcp/compliance/tools/*`

Example tools:

- `core_banking_mcp.get_account_summary`
- `fraud_mcp.score_transaction_risk`

Transport smoke tests live in:

- `backend/tests/test_mcp_http_transport.py`
