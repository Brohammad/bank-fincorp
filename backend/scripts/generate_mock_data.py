from __future__ import annotations

"""Generate deterministic mock banking data for FinCore demo.

Outputs JSON files under `backend/data/mock/`.

Counts (baseline):
- 50 customers
- 120 accounts
- 800 transactions
- 40 loans
- 15 products
- 8 regulation rules
- 60 risk flags

The generator is deterministic via fixed seed.
"""

import json
import random
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker


OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "mock"


def _write(name: str, rows: list[dict]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f"{name}.json").write_text(json.dumps(rows, indent=2, default=str), encoding="utf-8")


def main(seed: int = 1337) -> None:
    random.seed(seed)
    faker = Faker("en_IN")
    Faker.seed(seed)

    now = datetime.utcnow()

    # Customers
    customers: list[dict] = []
    for i in range(1, 51):
        cid = f"C{i:03d}"
        customers.append(
            {
                "id": cid,
                "name": faker.name(),
                "segment": random.choice(["Retail", "Affluent", "SME"]),
                "city": faker.city(),
                "created_at": (now - timedelta(days=random.randint(30, 3650))).isoformat(),
            }
        )

    # Products
    products: list[dict] = []
    categories = ["DEPOSIT", "CARD", "LOAN", "INSURANCE", "INVESTMENT"]
    for i in range(1, 16):
        products.append(
            {
                "id": f"P{i:03d}",
                "name": f"FinCore {random.choice(['Silver','Gold','Platinum','Prime'])} {random.choice(['Savings','Card','Shield','Invest'])}",
                "category": random.choice(categories),
            }
        )

    # Accounts (roughly 2-3 per customer)
    accounts: list[dict] = []
    acct_types = ["SAVINGS", "CURRENT"]
    for i in range(1, 121):
        aid = f"A{i:04d}"
        c = customers[(i - 1) % len(customers)]
        accounts.append(
            {
                "id": aid,
                "customer_id": c["id"],
                "type": random.choice(acct_types),
                "status": random.choice(["ACTIVE", "ACTIVE", "ACTIVE", "DORMANT"]),
                "balance": round(random.uniform(1000, 250000), 2),
                "opened_at": (now - timedelta(days=random.randint(10, 4000))).isoformat(),
            }
        )

    # Loans
    loans: list[dict] = []
    loan_types = ["HOME", "PERSONAL", "AUTO"]
    loan_customers = random.sample(customers, 40)
    for i, c in enumerate(loan_customers, start=1):
        loans.append(
            {
                "id": f"L{i:04d}",
                "customer_id": c["id"],
                "type": random.choice(loan_types),
                "principal": random.choice([200000, 450000, 750000, 1200000, 2500000]),
                "rate": round(random.uniform(8.0, 16.5), 2),
                "status": random.choice(["ACTIVE", "ACTIVE", "CLOSED"]),
                "started_at": (now - timedelta(days=random.randint(60, 2500))).isoformat(),
            }
        )

    # Transactions
    transactions: list[dict] = []
    payees = [f"PAYEE{i:03d}" for i in range(1, 81)]
    for i in range(1, 801):
        tid = f"T{i:06d}"
        a = random.choice(accounts)
        amount = round(random.expovariate(1 / 1500) + 10, 2)
        direction = random.choice(["DEBIT", "CREDIT"])
        ts = now - timedelta(days=random.randint(0, 180), seconds=random.randint(0, 86400))
        payee = random.choice(payees)

        # Make a planted suspicious cluster
        if 200 <= i <= 230:
            amount = round(random.uniform(95000, 125000), 2)
            direction = "DEBIT"
            payee = "PAYEE_SUSPICIOUS"

        transactions.append(
            {
                "id": tid,
                "account_id": a["id"],
                "customer_id": a["customer_id"],
                "amount": amount,
                "direction": direction,
                "ts": ts.isoformat(),
                "payee_id": payee,
                "channel": random.choice(["UPI", "CARD", "NEFT", "IMPS", "ATM"]),
            }
        )

    # Regulation rules (minimal)
    rules: list[dict] = []
    rule_texts = [
        ("KYC", "KYC must be valid for account upgrades."),
        ("AML", "Large transactions may require enhanced due diligence."),
        ("RBI", "Ensure RBI mandated disclosures for loan products."),
        ("PEP", "PEP customers require additional screening."),
        ("SANCTIONS", "Screen payees against sanctions list."),
        ("CHARGEBACK", "Chargeback disputes follow defined timelines."),
        ("DATA", "Do not disclose PII beyond consent."),
        ("CONSENT", "Explicit consent required for bureau pulls."),
    ]
    for i, (cat, text) in enumerate(rule_texts, start=1):
        rules.append({"id": f"R{i:03d}", "category": cat, "text": text})

    # Risk flags
    flags: list[dict] = []
    for i in range(1, 61):
        c = random.choice(customers)
        flags.append(
            {
                "id": f"F{i:04d}",
                "customer_id": c["id"],
                "level": random.choice(["LOW", "MEDIUM", "HIGH"]),
                "reason": random.choice(
                    [
                        "multiple failed logins",
                        "large outbound transfers",
                        "kyc pending",
                        "recent address change",
                        "suspicious payee cluster",
                    ]
                ),
            }
        )

    # Customer-product holdings
    holdings: list[dict] = []
    for c in customers:
        for p in random.sample(products, k=random.randint(1, 3)):
            holdings.append({"customer_id": c["id"], "product_id": p["id"]})

    _write("customers", customers)
    _write("accounts", accounts)
    _write("transactions", transactions)
    _write("loans", loans)
    _write("products", products)
    _write("rules", rules)
    _write("flags", flags)
    _write("holdings", holdings)

    print(f"Wrote mock data to {OUT_DIR}")


if __name__ == "__main__":
    main()
