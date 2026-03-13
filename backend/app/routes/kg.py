from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.knowledge_graph.neo4j_client import Neo4jClient

router = APIRouter(prefix="/kg", tags=["kg"])


def _jsonable(x):
    # Neo4j types include Node, Relationship, temporal + spatial types.
    if x is None:
        return None
    if isinstance(x, (str, int, float, bool)):
        return x
    if isinstance(x, list):
        return [_jsonable(i) for i in x]
    if isinstance(x, dict):
        return {k: _jsonable(v) for k, v in x.items()}

    # neo4j.time.DateTime / Date / Time / Duration, etc.
    # They all have a useful string representation.
    if hasattr(x, "iso_format") and callable(getattr(x, "iso_format")):
        try:
            return x.iso_format()
        except Exception:  # noqa: BLE001
            return str(x)
    if hasattr(x, "to_native") and callable(getattr(x, "to_native")):
        try:
            native = x.to_native()
            return _jsonable(native)
        except Exception:  # noqa: BLE001
            return str(x)

    # Neo4j Node objects
    if hasattr(x, "items") and hasattr(x, "labels"):
        return {**{k: _jsonable(v) for k, v in dict(x).items()}, "_labels": list(x.labels)}

    return str(x)


def _read_query(name: str) -> str:
    from pathlib import Path

    qpath = (
        Path(__file__).resolve().parent.parent
        / "knowledge_graph"
        / "queries"
        / name
    )
    return qpath.read_text(encoding="utf-8")


@router.get("/ping")
def ping() -> dict:
    client = Neo4jClient.from_settings()
    try:
        driver = client.driver()
        with driver.session(**client.session_kwargs()) as session:
            value = session.run("RETURN 1 AS ok").single()["ok"]
        driver.close()
        return {"ok": bool(value)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(e))


@router.get("/customer360/{customer_id}")
def customer360(customer_id: str) -> dict:
    client = Neo4jClient.from_settings()
    query = _read_query("customer360.cypher")

    driver = client.driver()
    with driver.session(**client.session_kwargs()) as session:
        rec = session.run(query, customer_id=customer_id).single()
    driver.close()

    if rec is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    return {
        "customer": _jsonable(rec["c"]),
        "accounts": _jsonable(rec["accounts"]),
        "recent_transactions": _jsonable(rec["recent_transactions"]),
        "loans": _jsonable(rec["loans"]),
        "products": _jsonable(rec["products"]),
        "flags": _jsonable(rec["flags"]),
    }


@router.get("/inactive-accounts")
def inactive_accounts(days: int = 90) -> dict:
    client = Neo4jClient.from_settings()
    query = _read_query("inactive_accounts.cypher")
    driver = client.driver()
    with driver.session(**client.session_kwargs()) as session:
        rows = [r.data() for r in session.run(query, days=days)]
    driver.close()

    def _jsonable_row(row: dict) -> dict:
        return {k: _jsonable(v) for k, v in row.items()}

    return {"days": days, "rows": [_jsonable_row(r) for r in rows]}


@router.get("/loan-rollup/{customer_id}")
def loan_rollup(customer_id: str) -> dict:
    client = Neo4jClient.from_settings()
    query = _read_query("loan_rollup.cypher")
    driver = client.driver()
    with driver.session(**client.session_kwargs()) as session:
        rec = session.run(query, customer_id=customer_id).single()
    driver.close()
    if rec is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return {"customer": _jsonable(rec["c"]), "loans": _jsonable(rec["loans"]), "active_principal": _jsonable(rec["active_principal"])}


@router.get("/fraud-network")
def fraud_network(payee_id: str = "PAYEE_SUSPICIOUS") -> dict:
    client = Neo4jClient.from_settings()
    query = _read_query("fraud_network.cypher")
    driver = client.driver()
    with driver.session(**client.session_kwargs()) as session:
        edges = [r.data() for r in session.run(query, payee_id=payee_id)]
    driver.close()
    return {"payee_id": payee_id, "edges": edges}


@router.get("/upgrade-eligibility/{customer_id}")
def upgrade_eligibility(customer_id: str) -> dict:
    client = Neo4jClient.from_settings()
    query = _read_query("upgrade_eligibility.cypher")
    driver = client.driver()
    with driver.session(**client.session_kwargs()) as session:
        rec = session.run(query, customer_id=customer_id).single()
    driver.close()
    if rec is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return _jsonable(rec.data())
