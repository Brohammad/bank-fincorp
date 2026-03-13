import pytest
from fastapi.testclient import TestClient

from app.main import create_app


def _mcp_mounted(client: TestClient) -> bool:
    r = client.get("/health/mcp")
    if r.status_code != 200:
        return False
    j = r.json()
    return bool(j.get("mounted"))


def test_mcp_http_core_banking_account_summary():
    app = create_app()
    client = TestClient(app)

    if not _mcp_mounted(client):
        pytest.skip("MCP transport not mounted (FastMCP not available in this environment)")

    # FastMCP mounted endpoint: /mcp/<server>/tools/<tool>
    r = client.post(
        "/mcp/core_banking/tools/get_account_summary",
        json={"customer_id": "C001"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["customer_id"] == "C001"
    assert "accounts" in data
    assert "total_balance" in data


def test_mcp_http_fraud_score_transaction():
    app = create_app()
    client = TestClient(app)

    if not _mcp_mounted(client):
        pytest.skip("MCP transport not mounted (FastMCP not available in this environment)")

    # Grab any transaction id from the mock tool module to keep this stable.
    from app.mcp_servers.fraud import server as fraud_server

    any_tid = next(iter(fraud_server.TXNS.keys()))
    r = client.post(
        "/mcp/fraud/tools/score_transaction_risk",
        json={"transaction_id": any_tid},
    )
    assert r.status_code == 200
    j = r.json()
    assert j["transaction_id"] == any_tid
    assert 0 <= float(j["risk_score"]) <= 1
    assert isinstance(j.get("reasons"), list)
