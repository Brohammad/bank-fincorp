from app.mcp_servers.fraud import server


def test_payee_reputation():
    assert server.check_payee_reputation("PAYEE_SUSPICIOUS")["reputation"] == "bad"


def test_score_transaction_risk_contract():
    any_tid = next(iter(server.TXNS.keys()))
    out = server.score_transaction_risk(any_tid)
    assert 0 <= out["risk_score"] <= 0.99
    assert isinstance(out["reasons"], list)
