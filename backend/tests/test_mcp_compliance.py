from app.mcp_servers.compliance import server


def test_kyc_status_contract():
    out = server.get_kyc_status("C001")
    assert out["kyc_status"] in {"VERIFIED", "PENDING"}


def test_product_restrictions_contract():
    out = server.check_product_restrictions("C001", "P001")
    assert "allowed" in out
    assert "reason" in out
