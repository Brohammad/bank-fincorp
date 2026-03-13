from __future__ import annotations

"""Compliance MCP server (MVP mock)."""

import json
from pathlib import Path


def _load(path: str) -> list[dict]:
    base = Path(__file__).resolve().parents[3] / "data" / "mock"
    return json.loads((base / path).read_text(encoding="utf-8"))


CUSTOMERS = {c["id"]: c for c in _load("customers.json")}
RULES = _load("rules.json")


def get_rbi_rules(category: str | None = None, product_id: str | None = None) -> dict:
    # MVP: treat category as the primary selector.
    if category:
        rows = [r for r in RULES if r["category"].lower() == category.lower()]
    else:
        rows = RULES
    return {"category": category, "product_id": product_id, "rules": rows}


def get_kyc_status(customer_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    # Simple deterministic status based on id parity
    ok = int(customer_id[1:]) % 7 != 0
    return {"customer_id": customer_id, "kyc_status": "VERIFIED" if ok else "PENDING"}


def check_product_restrictions(customer_id: str, product_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")
    kyc = get_kyc_status(customer_id)["kyc_status"]
    allowed = kyc == "VERIFIED"
    return {"customer_id": customer_id, "product_id": product_id, "allowed": allowed, "reason": "kyc not verified" if not allowed else "ok"}
