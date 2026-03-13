from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import app


SAMPLES: list[dict[str, str]] = [
    {"name": "scenario_1_balance", "conversation_id": "sample-scn-1", "message": "What is my balance and last 5 transactions?"},
    {
        "name": "scenario_3_fraud_hitl",
        "conversation_id": "sample-scn-3",
        "message": "I see a transaction I didn't make of 45,000. This was unauthorized.",
    },
    {"name": "scenario_8_inactive", "conversation_id": "sample-scn-8", "message": "All accounts and which inactive > 6 months?"},
]


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def main(out_dir: str = "docs/audits") -> None:
    client = TestClient(app)
    # scripts/ -> backend/ -> repo root
    repo_root = Path(__file__).resolve().parents[2]
    out = (repo_root / out_dir).resolve()

    for s in SAMPLES:
        r = client.post(
            "/chat",
            json={"conversation_id": s["conversation_id"], "customer_id": "C001", "message": s["message"]},
        )
        r.raise_for_status()
        audit_id = r.json()["audit_id"]

        a = client.get(f"/audit/{audit_id}")
        a.raise_for_status()
        audit = a.json()

        _write_json(out / f"{s['name']}.json", audit)

    print(f"Wrote sample audits to {out}")


if __name__ == "__main__":
    main()
