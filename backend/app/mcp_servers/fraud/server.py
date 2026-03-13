from __future__ import annotations

"""Fraud detection MCP server (MVP mock)."""

import json
from pathlib import Path


def _load(path: str) -> list[dict]:
    base = Path(__file__).resolve().parents[3] / "data" / "mock"
    return json.loads((base / path).read_text(encoding="utf-8"))


TXNS = {t["id"]: t for t in _load("transactions.json")}
CUSTOMERS = {c["id"]: c for c in _load("customers.json")}


def score_transaction_risk(transaction_id: str) -> dict:
    if transaction_id not in TXNS:
        raise KeyError("transaction_id not found")
    t = TXNS[transaction_id]

    score = 0.05
    if t["amount"] >= 50_000:
        score += 0.35
    if t["payee_id"] == "PAYEE_SUSPICIOUS":
        score += 0.45
    if t["channel"] in {"IMPS", "UPI"} and t["direction"] == "DEBIT" and t["amount"] >= 10_000:
        score += 0.1

    score = min(0.99, round(score, 2))
    return {"transaction_id": transaction_id, "risk_score": score, "reasons": _reasons(t)}


def _reasons(t: dict) -> list[str]:
    reasons: list[str] = []
    if t["amount"] >= 50_000:
        reasons.append("high_amount")
    if t["payee_id"] == "PAYEE_SUSPICIOUS":
        reasons.append("suspicious_payee")
    if t["channel"] in {"IMPS", "UPI"}:
        reasons.append("instant_channel")
    return reasons or ["baseline"]


def check_payee_reputation(payee_id: str) -> dict:
    rep = "bad" if payee_id == "PAYEE_SUSPICIOUS" else "neutral"
    return {"payee_id": payee_id, "reputation": rep}


def get_fraud_alerts(customer_id: str) -> dict:
    if customer_id not in CUSTOMERS:
        raise KeyError("customer_id not found")

    alerts: list[dict] = []
    for tid, t in TXNS.items():
        if t["customer_id"] != customer_id:
            continue
        s = score_transaction_risk(tid)
        if s["risk_score"] >= 0.7:
            alerts.append({"transaction_id": tid, "risk_score": s["risk_score"], "reasons": s["reasons"]})

    alerts.sort(key=lambda a: a["risk_score"], reverse=True)
    return {"customer_id": customer_id, "alerts": alerts[:20]}
