import Link from "next/link";
import { useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export default function KgHome() {
  const [customerId, setCustomerId] = useState("C001");
  const [payeeId, setPayeeId] = useState("P001");

  return (
    <div style={{ maxWidth: 900, margin: "32px auto", padding: "0 16px" }}>
      <header style={{ display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1>Knowledge Graph Explorer</h1>
          <p style={{ color: "#475569" }}>
            Quick UI for the FastAPI KG endpoints.
          </p>
        </div>
        <nav>
          <Link href="/">Chat</Link>
        </nav>
      </header>

      <section
        style={{
          marginTop: 16,
          border: "1px solid #e2e8f0",
          borderRadius: 12,
          padding: 12,
        }}
      >
        <h2>Customer 360</h2>
        <div
          style={{
            display: "flex",
            gap: 10,
            alignItems: "center",
            flexWrap: "wrap",
          }}
        >
          <input
            value={customerId}
            onChange={(e) => setCustomerId(e.target.value)}
          />
          <Link
            href={`/kg/customer360?customer_id=${encodeURIComponent(customerId)}`}
          >
            Open
          </Link>
          <a
            href={`${API_BASE}/kg/customer360/${encodeURIComponent(customerId)}`}
            target="_blank"
            rel="noreferrer"
          >
            API JSON
          </a>
        </div>
      </section>

      <section
        style={{
          marginTop: 16,
          border: "1px solid #e2e8f0",
          borderRadius: 12,
          padding: 12,
        }}
      >
        <h2>Fraud network</h2>
        <div
          style={{
            display: "flex",
            gap: 10,
            alignItems: "center",
            flexWrap: "wrap",
          }}
        >
          <input value={payeeId} onChange={(e) => setPayeeId(e.target.value)} />
          <Link
            href={`/kg/fraud-network?payee_id=${encodeURIComponent(payeeId)}`}
          >
            Open
          </Link>
          <a
            href={`${API_BASE}/kg/fraud-network?payee_id=${encodeURIComponent(payeeId)}`}
            target="_blank"
            rel="noreferrer"
          >
            API JSON
          </a>
        </div>
      </section>

      <section
        style={{
          marginTop: 16,
          border: "1px solid #e2e8f0",
          borderRadius: 12,
          padding: 12,
        }}
      >
        <h2>Other endpoints</h2>
        <ul>
          <li>
            <a href={`${API_BASE}/kg/ping`} target="_blank" rel="noreferrer">
              /kg/ping
            </a>
          </li>
          <li>
            <a
              href={`${API_BASE}/kg/inactive-accounts?days=30`}
              target="_blank"
              rel="noreferrer"
            >
              /kg/inactive-accounts?days=30
            </a>
          </li>
        </ul>
      </section>
    </div>
  );
}
