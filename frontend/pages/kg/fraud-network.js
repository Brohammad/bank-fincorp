import { useRouter } from "next/router";
import Link from "next/link";
import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export default function FraudNetworkPage() {
  const r = useRouter();
  const payeeId = r.query.payee_id || "";
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    if (!payeeId) return;
    setErr(null);
    fetch(
      `${API_BASE}/kg/fraud-network?payee_id=${encodeURIComponent(payeeId)}`,
    )
      .then((res) => res.json())
      .then(setData)
      .catch((e) => setErr(String(e)));
  }, [payeeId]);

  return (
    <div style={{ maxWidth: 900, margin: "32px auto", padding: "0 16px" }}>
      <header style={{ display: "flex", justifyContent: "space-between" }}>
        <h1>Fraud Network: {payeeId || "(missing)"}</h1>
        <nav style={{ display: "flex", gap: 12 }}>
          <Link href="/kg">KG</Link>
          <Link href="/">Chat</Link>
        </nav>
      </header>

      {err && <p style={{ color: "crimson" }}>{err}</p>}

      <pre style={{ background: "#f7f7f7", padding: 12, borderRadius: 12 }}>
        {data ? JSON.stringify(data, null, 2) : "Loading..."}
      </pre>
    </div>
  );
}
