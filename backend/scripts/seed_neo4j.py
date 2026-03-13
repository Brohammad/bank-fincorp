from __future__ import annotations

"""Seed Neo4j Aura with deterministic demo data.

Reads JSON outputs from `backend/data/mock/*.json` produced by `scripts/generate_mock_data.py`.
No Docker assumption: reads NEO4J_* from backend/.env via app.config.
"""

import sys
from pathlib import Path

import json
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.knowledge_graph.neo4j_client import Neo4jClient


def main() -> None:
    client = Neo4jClient.from_settings()
    driver = client.driver()

    data_dir = Path(__file__).resolve().parents[1] / "data" / "mock"
    if not data_dir.exists():
        raise SystemExit(f"Mock data not found at {data_dir}. Run scripts/generate_mock_data.py first.")

    def load(name: str) -> list[dict]:
        return json.loads((data_dir / f"{name}.json").read_text(encoding="utf-8"))

    customers = load("customers")
    accounts = load("accounts")
    transactions = load("transactions")
    loans = load("loans")
    products = load("products")
    rules = load("rules")
    flags = load("flags")
    holdings = load("holdings")
    with driver.session(**client.session_kwargs()) as session:
        session.run("MATCH (n) DETACH DELETE n")

        # Constraints / indexes (best effort)
        session.run("CREATE CONSTRAINT customer_id IF NOT EXISTS FOR (c:Customer) REQUIRE c.id IS UNIQUE")
        session.run("CREATE CONSTRAINT account_id IF NOT EXISTS FOR (a:Account) REQUIRE a.id IS UNIQUE")
        session.run("CREATE CONSTRAINT txn_id IF NOT EXISTS FOR (t:Transaction) REQUIRE t.id IS UNIQUE")
        session.run("CREATE CONSTRAINT loan_id IF NOT EXISTS FOR (l:Loan) REQUIRE l.id IS UNIQUE")
        session.run("CREATE CONSTRAINT product_id IF NOT EXISTS FOR (p:Product) REQUIRE p.id IS UNIQUE")

        # Customers
        session.run(
            """
            UNWIND $rows AS row
            MERGE (c:Customer {id: row.id})
            SET c.name = row.name,
                c.segment = row.segment,
                c.city = row.city,
                c.created_at = datetime(row.created_at)
            """,
            rows=customers,
        )

        # Accounts + rels
        session.run(
            """
            UNWIND $rows AS row
            MERGE (a:Account {id: row.id})
            SET a.type = row.type,
                a.status = row.status,
                a.balance = row.balance,
                a.opened_at = datetime(row.opened_at)
            WITH a, row
            MATCH (c:Customer {id: row.customer_id})
            MERGE (c)-[:HAS_ACCOUNT]->(a)
            """,
            rows=accounts,
        )

        # Transactions + rels
        session.run(
            """
            UNWIND $rows AS row
            MERGE (t:Transaction {id: row.id})
            SET t.amount = row.amount,
                t.direction = row.direction,
                t.ts = datetime(row.ts),
                t.payee_id = row.payee_id,
                t.channel = row.channel
            WITH t, row
            MATCH (a:Account {id: row.account_id})
            MERGE (a)-[:HAS_TRANSACTION]->(t)
            """,
            rows=transactions,
        )

        # Loans + rels
        session.run(
            """
            UNWIND $rows AS row
            MERGE (l:Loan {id: row.id})
            SET l.type = row.type,
                l.principal = row.principal,
                l.rate = row.rate,
                l.status = row.status,
                l.started_at = datetime(row.started_at)
            WITH l, row
            MATCH (c:Customer {id: row.customer_id})
            MERGE (c)-[:HAS_LOAN]->(l)
            """,
            rows=loans,
        )

        # Products
        session.run(
            """
            UNWIND $rows AS row
            MERGE (p:Product {id: row.id})
            SET p.name = row.name,
                p.category = row.category
            """,
            rows=products,
        )

        # Rules
        session.run(
            """
            UNWIND $rows AS row
            MERGE (r:RegulationRule {id: row.id})
            SET r.category = row.category,
                r.text = row.text
            """,
            rows=rules,
        )

        # Flags + rels
        session.run(
            """
            UNWIND $rows AS row
            MERGE (f:RiskFlag {id: row.id})
            SET f.level = row.level,
                f.reason = row.reason
            WITH f, row
            MATCH (c:Customer {id: row.customer_id})
            MERGE (c)-[:FLAGGED_BY]->(f)
            """,
            rows=flags,
        )

        # Holdings
        session.run(
            """
            UNWIND $rows AS row
            MATCH (c:Customer {id: row.customer_id})
            MATCH (p:Product {id: row.product_id})
            MERGE (c)-[:HOLDS_PRODUCT]->(p)
            """,
            rows=holdings,
        )

    driver.close()
    print("Seed complete")


if __name__ == "__main__":
    main()
