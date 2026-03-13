import { useRouter } from "next/router";
import Link from "next/link";
import { useEffect, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

export default function Customer360Page() {
  const r = useRouter();
  const customerId = r.query.customer_id || "";
  const [data, setData] = useState(null);
  const [err, setErr] = useState(null);

  useEffect(() => {
    if (!customerId) return;
    setErr(null);
    fetch(`${API_BASE}/kg/customer360/${encodeURIComponent(customerId)}`)
      .then((res) => res.json())
      .then(setData)
      .catch((e) => setErr(String(e)));
  }, [customerId]);

  return (
    <div style={{ maxWidth: 900, margin: "32px auto", padding: "0 16px" }}>
      <header style={{ display: "flex", justifyContent: "space-between" }}>
        <h1>Customer360: {customerId || "(missing)"}</h1>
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
