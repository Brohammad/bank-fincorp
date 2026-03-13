from __future__ import annotations

"""Credit bureau MCP server (MVP mock)."""

import json
import random
from pathlib import Path


def _load(path: str) -> list[dict]:
    base = Path(__file__).resolve().parents[3] / "data" / "mock"
    return json.loads((base / path).read_text(encoding="utf-8"))


CUSTOMERS = {c["id"]: c for c in _load("customers.json")}
LOANS = _load("loans.json")


def get_credit_score(customer_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    # Deterministic-ish score based on id
    rnd = random.Random(customer_id)
    score = rnd.randint(580, 820)
    return {"customer_id": customer_id, "credit_score": score}


def get_active_loans(customer_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    loans = [l for l in LOANS if l["customer_id"] == customer_id and l["status"] == "ACTIVE"]
    return {"customer_id": customer_id, "loans": loans}


def check_loan_eligibility(customer_id: str, amount: float, loan_type: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    if amount <= 0:
        raise ValueError("amount must be positive")

    score = get_credit_score(customer_id)["credit_score"]
    active = get_active_loans(customer_id)["loans"]
    active_principal = sum(l["principal"] for l in active)

    # Simple rules
    approved = score >= 650 and (active_principal + amount) <= 4_000_000
    reason = "eligible" if approved else "credit score too low or exposure too high"

    return {
        "customer_id": customer_id,
        "loan_type": loan_type,
        "requested_amount": amount,
        "credit_score": score,
        "active_principal": active_principal,
        "approved": approved,
        "reason": reason,
    }
