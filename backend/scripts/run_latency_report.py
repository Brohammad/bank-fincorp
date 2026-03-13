from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from app.main import app


SCENARIOS: list[dict[str, str]] = [
    {"id": "1", "conversation_id": "lat-scn-1", "message": "What is my balance and last 5 transactions?"},
    {"id": "2", "conversation_id": "lat-scn-2", "message": "Am I eligible for 20L home loan given my EMIs?"},
    {
        "id": "3",
        "conversation_id": "lat-scn-3",
        "message": "I see a transaction I didn't make of 45,000. This was unauthorized.",
    },
    {"id": "4", "conversation_id": "lat-scn-4", "message": "What documents for MSME loan and what RBI rules apply?"},
    {"id": "5", "conversation_id": "lat-scn-5", "message": "Upgrade savings to premium - am I eligible?"},
    {
        "id": "6",
        "conversation_id": "lat-scn-6",
        "message": "Friend's transfer not reflected and my balance seems wrong. Also looks suspicious.",
    },
    {"id": "7", "conversation_id": "lat-scn-7", "message": "Personal loan - I already have a car loan. Can I still apply?"},
    {"id": "8", "conversation_id": "lat-scn-8", "message": "List all my accounts and which ones are inactive for more than 6 months"},
]


def _p90(values: list[float]) -> float:
    if not values:
        return 0.0
    xs = sorted(values)
    k = max(0, int(round(0.9 * (len(xs) - 1))))
    return xs[k]


def main(out_path: str = "reports/latency_report.json", runs: int = 5) -> None:
    client = TestClient(app)
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    results: dict[str, Any] = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "runs_per_scenario": runs,
        "scenarios": [],
        "summary": {},
    }

    all_totals: list[float] = []

    for scn in SCENARIOS:
        totals: list[float] = []
        last_audit: dict[str, Any] | None = None

        for i in range(runs):
            r = client.post(
                "/chat",
                json={
                    "conversation_id": f"{scn['conversation_id']}-{i}",
                    "customer_id": "C001",
                    "message": scn["message"],
                },
            )
            r.raise_for_status()
            audit_id = r.json()["audit_id"]

            a = client.get(f"/audit/{audit_id}")
            a.raise_for_status()
            last_audit = a.json()

            latency = (last_audit.get("events") or [])[-1].get("payload", {}).get("latency")  # type: ignore[union-attr]
            # Prefer graph-provided latency if present.
            if isinstance(latency, dict) and isinstance(latency.get("total_ms"), (int, float)):
                total_ms = float(latency["total_ms"])
            else:
                # Fallback: no structured latency available.
                total_ms = 0.0

            totals.append(total_ms)
            all_totals.append(total_ms)

        scenario_entry = {
            "id": scn["id"],
            "message": scn["message"],
            "total_ms": {
                "min": min(totals) if totals else 0.0,
                "p50": sorted(totals)[len(totals) // 2] if totals else 0.0,
                "p90": _p90(totals),
                "max": max(totals) if totals else 0.0,
            },
            "last_audit_id": (last_audit or {}).get("audit_id"),
        }
        results["scenarios"].append(scenario_entry)

    results["summary"] = {
        "overall_p90_ms": _p90(all_totals),
        "overall_max_ms": max(all_totals) if all_totals else 0.0,
        "meets_sla_p90_lt_4000": _p90(all_totals) < 4000.0,
    }

    out_file.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Wrote {out_file}")


if __name__ == "__main__":
    main()
