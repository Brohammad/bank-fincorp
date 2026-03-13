from app.mcp_servers.core_banking import server


def test_get_account_summary_ok():
    out = server.get_account_summary("C001")
    assert out["customer_id"] == "C001"
    assert "accounts" in out


def test_get_transactions_limit_validation():
    # pick a known account id from mock data
    any_account_id = next(iter(server.ACCOUNTS.keys()))
    out = server.get_transactions(any_account_id, limit=5)
    assert len(out["transactions"]) <= 5

    try:
        server.get_transactions(any_account_id, limit=0)
        assert False, "expected ValueError"
    except ValueError:
        assert True
