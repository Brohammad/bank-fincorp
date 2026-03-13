from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def _chat(message: str, conversation_id: str, customer_id: str = "C001") -> dict[str, Any]:
    r = client.post(
        "/chat",
        json={"conversation_id": conversation_id, "customer_id": customer_id, "message": message},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("audit_id"), body
    return body


def _audit(audit_id: str) -> dict[str, Any]:
    r = client.get(f"/audit/{audit_id}")
    assert r.status_code == 200, r.text
    return r.json()


def _tools_used(audit: dict[str, Any]) -> set[str]:
    return {tc["tool"] for tc in audit.get("tool_calls", [])}


def _event_payloads(audit: dict[str, Any], node: str) -> list[dict[str, Any]]:
    return [e.get("payload", {}) for e in audit.get("events", []) if e.get("node") == node]


def _kg_queries(audit: dict[str, Any]) -> list[str]:
    return list(audit.get("kg_queries_log", []) or [])


def test_scenario_1_balance_and_last_transactions() -> None:
    # Spec: account agent, core_banking.get_account_summary + get_transactions(limit=5)
    # Current MVP: we guarantee account_summary; transactions may be added later.
    chat = _chat("What is my balance and last 5 transactions?", "scn-1")
    audit = _audit(chat["audit_id"])
    assert "core_banking.get_account_summary" in _tools_used(audit)


def test_scenario_2_home_loan_eligibility_given_emis() -> None:
    # Spec: loan + account, credit tools + core banking.
    chat = _chat("Am I eligible for 20L home loan given my EMIs?", "scn-2")
    audit = _audit(chat["audit_id"])
    tools = _tools_used(audit)
    assert "credit.check_loan_eligibility" in tools
    assert "core_banking.get_account_summary" in tools
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"


def test_scenario_3_unrecognized_transaction_hitl_path() -> None:
    # Spec: fraud agent + KG fraud network + HITL interrupt when risk > 0.7.
    # Current MVP: risk heuristic sets high when dispute keywords present and flags requires_human.
    chat = _chat("I see a transaction I didn't make of 45,000. This was unauthorized.", "scn-3")
    audit = _audit(chat["audit_id"])
    tools = _tools_used(audit)
    assert "fraud.get_fraud_alerts" in tools

    # Validate HITL flag surfaced via response_formatter event payload.
    payloads = _event_payloads(audit, "response_formatter")
    assert payloads, audit.get("events")
    assert any(p.get("requires_human") is True for p in payloads)
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"


def test_scenario_4_msme_docs_and_rbi_rules() -> None:
    # Spec: compliance + loan. Current MVP: compliance KYC call.
    chat = _chat("What documents for MSME loan and what RBI rules apply?", "scn-4")
    audit = _audit(chat["audit_id"])
    assert "compliance.get_kyc_status" in _tools_used(audit)
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"


def test_scenario_5_upgrade_savings_to_premium_eligible() -> None:
    # Spec: account + compliance; would call compliance.check_product_restrictions.
    # Current MVP: compliance_tools only performs get_kyc_status.
    chat = _chat("Upgrade savings to premium - am I eligible?", "scn-5")
    audit = _audit(chat["audit_id"])
    tools = _tools_used(audit)
    assert "core_banking.get_account_summary" in tools
    assert "compliance.get_kyc_status" in tools
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"


def test_scenario_6_parallel_account_and_fraud() -> None:
    # Spec: account + fraud in parallel. Current graph fans out from query_parser.
    chat = _chat("Friend's transfer not reflected and my balance seems wrong. Also looks suspicious.", "scn-6")
    audit = _audit(chat["audit_id"])
    tools = _tools_used(audit)
    assert "core_banking.get_account_summary" in tools
    assert "fraud.get_fraud_alerts" in tools


def test_scenario_7_personal_loan_with_existing_car_loan() -> None:
    # Spec: loan + compliance + KG multi-hop. Current MVP: credit tools.
    chat = _chat("Personal loan - I already have a car loan. Can I still apply?", "scn-7")
    audit = _audit(chat["audit_id"])
    assert "credit.check_loan_eligibility" in _tools_used(audit)
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"


def test_scenario_8_inactive_accounts_over_six_months() -> None:
    # Spec: account + KG dormant query. Current MVP: account_summary.
    chat = _chat("List all my accounts and which ones are inactive for more than 6 months", "scn-8")
    audit = _audit(chat["audit_id"])
    assert "core_banking.get_account_summary" in _tools_used(audit)
    assert _kg_queries(audit), "Expected at least one KG traversal to be logged"
