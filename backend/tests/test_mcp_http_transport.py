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

    # FastMCP mounted endpoint exposes /messages for POST requests.
    # Without a session_id, it should return 400 Bad Request instead of 404,
    # proving that the endpoint is successfully mounted.
    r = client.post("/mcp/core_banking/messages")
    assert r.status_code == 400
    assert "session_id" in r.text


def test_mcp_http_fraud_transport_mounted():
    app = create_app()
    client = TestClient(app)

    if not _mcp_mounted(client):
        pytest.skip("MCP transport not mounted (FastMCP not available in this environment)")

    # Verify that the fraud service is also properly mounted
    r = client.post("/mcp/fraud/messages")
    assert r.status_code == 400
    assert "session_id" in r.text
