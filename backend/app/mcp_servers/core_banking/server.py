from __future__ import annotations

"""Core banking MCP server (MVP).

For now, we implement the tool functions in-process so we can unit test and
call them from the API. We'll add real MCP transport wiring next.
"""

import json
from pathlib import Path


def _load(path: str) -> list[dict]:
    base = Path(__file__).resolve().parents[3] / "data" / "mock"
    return json.loads((base / path).read_text(encoding="utf-8"))


CUSTOMERS = {c["id"]: c for c in _load("customers.json")}
ACCOUNTS = {a["id"]: a for a in _load("accounts.json")}
TXNS = _load("transactions.json")


def get_account_summary(customer_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    accounts = [a for a in ACCOUNTS.values() if a["customer_id"] == customer_id]
    return {
        "customer_id": customer_id,
        "accounts": accounts,
        "total_balance": round(sum(a["balance"] for a in accounts), 2),
    }


def get_transactions(account_id: str, limit: int = 20) -> dict:
    if account_id not in ACCOUNTS:
        raise KeyError("account_id not found")
    if not (1 <= limit <= 200):
        raise ValueError("limit must be between 1 and 200")
    tx = [t for t in TXNS if t["account_id"] == account_id]
    tx_sorted = sorted(tx, key=lambda x: x["ts"], reverse=True)[:limit]
    return {"account_id": account_id, "transactions": tx_sorted}


def get_account_status(account_id: str) -> dict:
    if account_id not in ACCOUNTS:
        raise KeyError("account_id not found")
    a = ACCOUNTS[account_id]
    return {"account_id": account_id, "status": a["status"], "type": a["type"], "balance": a["balance"]}
