from app.mcp_servers.credit import server


def test_credit_score_deterministic():
    s1 = server.get_credit_score("C001")["credit_score"]
    s2 = server.get_credit_score("C001")["credit_score"]
    assert s1 == s2


def test_eligibility_contract():
    out = server.check_loan_eligibility("C001", amount=100000, loan_type="PERSONAL")
    assert out["customer_id"] == "C001"
    assert "approved" in out
