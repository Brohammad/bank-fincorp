import Link from "next/link";
import { useMemo, useRef, useState } from "react";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "http://localhost:8000";

const SCENARIOS = [
  {
    id: 1,
    label: "Balance + last 5 txns",
    message: "What is my current account balance and last 5 transactions?",
  },
  {
    id: 2,
    label: "Home loan eligibility",
    message: "Am I eligible for a 20L home loan given my current EMIs?",
  },
  {
    id: 3,
    label: "Fraud dispute (HITL)",
    message:
      "I see a transaction I didn't make — 45,000 to an unknown account. This was unauthorized.",
  },
  {
    id: 4,
    label: "MSME docs + RBI rules",
    message:
      "What documents do I need for a MSME loan and what are the RBI rules?",
  },
  {
    id: 5,
    label: "Upgrade to premium",
    message:
      "I want to upgrade my savings account to a premium account — what are the benefits and am I eligible?",
  },
  {
    id: 6,
    label: "Transfer not reflected",
    message:
      "My friend transferred money to me but it hasn't reflected. My balance also looks wrong.",
  },
  {
    id: 7,
    label: "Personal loan + car loan",
    message: "Can I get a personal loan? I already have a car loan.",
  },
  {
    id: 8,
    label: "Inactive accounts",
    message:
      "Show me all accounts I own and tell me which ones have been inactive for over 6 months.",
  },
];

function parseSSEChunk(chunk, buffer) {
  buffer += chunk;
  const events = [];

  while (true) {
    const idx = buffer.indexOf("\n\n");
    if (idx === -1) break;

    const raw = buffer.slice(0, idx);
    buffer = buffer.slice(idx + 2);

    const lines = raw.split("\n");
    let ev = { event: null, data: "" };

    for (const l of lines) {
      if (l.startsWith("event:")) ev.event = l.slice(6).trim();
      if (l.startsWith("data:")) ev.data += l.slice(5).trim();
    }

    if (ev.event || ev.data) events.push(ev);
  }

  return { events, buffer };
}

function userFacingFetchError(err) {
  const msg = String(err?.message || err || "Unknown error");
  if (msg.toLowerCase().includes("failed to fetch")) {
    return `Failed to fetch. Confirm backend is running at ${API_BASE} and CORS allows http://localhost:3000.`;
  }
  return msg;
}

function Pill({ children, tone = "slate" }) {
  const toneClass =
    tone === "emerald"
      ? "bg-emerald-500/15 text-emerald-200 border-emerald-500/30"
      : tone === "rose"
        ? "bg-rose-500/15 text-rose-200 border-rose-500/30"
        : "bg-white/5 text-slate-200 border-white/10";

  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs ${toneClass}`}
    >
      {children}
    </span>
  );
}

function eventSummary(item) {
  const type = String(item?.type || "").toLowerCase();
  const d = item?.data;
  if (!d) return type || "event";

  if (type === "meta") {
    const c = d?.conversation_id ? `conv=${d.conversation_id}` : "";
    const cust = d?.customer_id ? `cust=${d.customer_id}` : "";
    return ["Session", c, cust].filter(Boolean).join(" ");
  }

  if (type === "audit") {
    return d?.audit_id ? `Audit started (id=${d.audit_id})` : "Audit started";
  }

  if (type === "node") {
    const n = d?.node || "node";
    const s = d?.status || "";
    const risk = d?.payload?.risk_level;
    if (n === "router" && s === "finished" && risk)
      return `Router finished → risk=${risk}`;
    return `${n} ${s}`.trim();
  }

  if (type === "tool") {
    const t = d?.tool || "tool";
    if (d?.error) return `${t} → error`;
    return `${t} → ok`;
  }

  if (type === "final") {
    const rh = d?.requires_human;
    const rl = d?.risk_level;
    const tags = [
      typeof rl === "string" ? `risk=${rl}` : null,
      typeof rh === "boolean" ? (rh ? "HITL" : "auto") : null,
    ].filter(Boolean);
    return tags.length ? `Final (${tags.join(", ")})` : "Final";
  }

  return type || "event";
}

export default function Home() {
  const [message, setMessage] = useState("");
  const [conversationId, setConversationId] = useState("conv-1");
  const [customerId, setCustomerId] = useState("C001");
  const [timeline, setTimeline] = useState([]);
  const [final, setFinal] = useState(null);
  const [auditId, setAuditId] = useState(null);
  const [mode, setMode] = useState("stream");
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState(null);
  const [pendingRun, setPendingRun] = useState(null);
  const bufferRef = useRef("");

  const requiresHuman = useMemo(() => {
    const rh = final?.requires_human;
    if (typeof rh === "boolean") return rh;
    const lastFinal = [...timeline].reverse().find((x) => x.type === "final");
    return Boolean(lastFinal?.data?.requires_human);
  }, [final, timeline]);

  function resetRunState() {
    setTimeline([]);
    setFinal(null);
    setAuditId(null);
    setError(null);
    bufferRef.current = "";
  }

  function clearPendingRun() {
    setPendingRun(null);
  }

  async function ensureHITLApproved(next) {
    // If we already have a pending approval, don't start another run.
    if (pendingRun || isRunning) return false;

    // Lightweight precheck: call non-stream endpoint to get requires_human/risk_level.
    // This creates an audit entry; that's acceptable for a demo and makes the gate explicit.
    try {
      const pre = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: conversationId,
          customer_id: customerId,
          message,
          stream: false,
        }),
      });

      const json = await pre.json().catch(() => null);
      const rh = json?.requires_human;
      const rl = json?.risk_level;

      if (typeof rh === "boolean" && rh) {
        setPendingRun({ next, risk_level: rl || null });
        return false;
      }

      return true;
    } catch (err) {
      setError(userFacingFetchError(err));
      return false;
    }
  }

  async function runStream() {
    resetRunState();
    setIsRunning(true);

    const body = {
      conversation_id: conversationId,
      customer_id: customerId,
      message,
      stream: true,
    };

    let res;
    try {
      res = await fetch(`${API_BASE}/chat/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
    } catch (err) {
      setError(userFacingFetchError(err));
      setIsRunning(false);
      return;
    }

    if (!res.ok) {
      const txt = await res.text();
      setError(txt || `HTTP ${res.status}`);
      setIsRunning(false);
      return;
    }

    if (!res.body) {
      const txt = await res.text();
      setError(txt || "No response body (stream unsupported?)");
      setIsRunning(false);
      return;
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        const parsed = parseSSEChunk(chunk, bufferRef.current);
        bufferRef.current = parsed.buffer;

        for (const ev of parsed.events) {
          let data;
          try {
            data = JSON.parse(ev.data);
          } catch {
            data = ev.data;
          }

          if (ev.event === "audit") setAuditId(data?.audit_id || null);
          if (ev.event === "final") setFinal(data);
          setTimeline((t) => [...t, { type: ev.event || "message", data }]);
        }
      }
    } catch (err) {
      setError(userFacingFetchError(err));
    } finally {
      setIsRunning(false);
    }
  }

  async function runSync() {
    resetRunState();
    setIsRunning(true);

    const body = {
      conversation_id: conversationId,
      customer_id: customerId,
      message,
      stream: false,
    };

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const json = await res.json();
      setFinal(json);
      setAuditId(json?.audit_id || null);
    } catch (err) {
      setError(userFacingFetchError(err));
    } finally {
      setIsRunning(false);
    }
  }

  return (
    <div className="min-h-screen">
      <div className="mx-auto max-w-6xl px-4 py-8">
        <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              FinCore Banking Assistant
            </h1>
            <div className="mt-2 flex flex-wrap gap-2">
              <Pill>LangGraph</Pill>
              <Pill>MCP tools</Pill>
              <Pill>Knowledge Graph</Pill>
              {requiresHuman ? (
                <Pill tone="rose">HITL required</Pill>
              ) : (
                <Pill tone="emerald">Auto-handled</Pill>
              )}
            </div>
            <p className="mt-3 text-sm text-slate-300">
              Run the 8 demo scenarios, stream events, and jump into the audit
              trail.
            </p>
          </div>

          <nav className="flex items-center gap-3 text-sm text-slate-200">
            <Link className="rounded-lg px-3 py-2 hover:bg-white/10" href="/">
              Chat
            </Link>
            <Link className="rounded-lg px-3 py-2 hover:bg-white/10" href="/kg">
              KG Explorer
            </Link>
            {auditId ? (
              <Link
                className="rounded-lg bg-emerald-500/20 px-3 py-2 text-emerald-200 hover:bg-emerald-500/30"
                href={`/audit/${auditId}`}
              >
                View audit
              </Link>
            ) : null}
          </nav>
        </header>

        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
          <section className="card lg:col-span-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-medium text-slate-200">
                Run a scenario
              </h2>
              <span className="text-xs text-slate-400">API: {API_BASE}</span>
            </div>

            <div className="mt-3 flex flex-wrap gap-2">
              {SCENARIOS.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  className="rounded-full border border-white/10 bg-white/5 px-3 py-1 text-xs text-slate-200 hover:bg-white/10"
                  onClick={() => setMessage(s.message)}
                >
                  {s.id}. {s.label}
                </button>
              ))}
            </div>

            <div className="mt-5 grid grid-cols-1 gap-3">
              <label className="text-xs text-slate-300">
                Conversation ID
                <select
                  className="mt-1 w-full rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-sky-500/40"
                  value={conversationId}
                  onChange={(e) => setConversationId(e.target.value)}
                >
                  <option value="conv-1">conv-1</option>
                  <option value="conv-2">conv-2</option>
                  <option value="conv-3">conv-3</option>
                  <option value="conv-4">conv-4</option>
                  <option value="conv-5">conv-5</option>
                </select>
              </label>

              <label className="text-xs text-slate-300">
                Customer ID
                <select
                  className="mt-1 w-full rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-sky-500/40"
                  value={customerId}
                  onChange={(e) => setCustomerId(e.target.value)}
                >
                  <option value="C001">C001</option>
                  <option value="C002">C002</option>
                  <option value="C003">C003</option>
                  <option value="C004">C004</option>
                  <option value="C005">C005</option>
                </select>
              </label>

              <label className="text-xs text-slate-300">
                Message
                <textarea
                  className="mt-1 w-full resize-none rounded-xl border border-white/10 bg-black/20 px-3 py-2 text-sm outline-none focus:ring-2 focus:ring-sky-500/40"
                  rows={6}
                  value={message}
                  placeholder="Ask a banking question…"
                  onChange={(e) => setMessage(e.target.value)}
                />
              </label>

              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-white/5 p-1 text-xs">
                  <button
                    type="button"
                    className={`rounded-lg px-3 py-1.5 ${mode === "stream" ? "bg-white/10" : "hover:bg-white/10"}`}
                    onClick={() => setMode("stream")}
                  >
                    Stream
                  </button>
                  <button
                    type="button"
                    className={`rounded-lg px-3 py-1.5 ${mode === "sync" ? "bg-white/10" : "hover:bg-white/10"}`}
                    onClick={() => setMode("sync")}
                  >
                    Non-stream
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-slate-200 hover:bg-white/10 disabled:opacity-50"
                    onClick={resetRunState}
                    disabled={isRunning}
                  >
                    Clear
                  </button>
                  <button
                    type="button"
                    className="rounded-xl bg-sky-500 px-4 py-2 text-sm font-medium text-white hover:bg-sky-400 disabled:cursor-not-allowed disabled:opacity-60"
                    onClick={() =>
                      (async () => {
                        const next = mode === "stream" ? "stream" : "sync";
                        const ok = await ensureHITLApproved(next);
                        if (!ok) return;
                        if (next === "stream") return runStream();
                        return runSync();
                      })()
                    }
                    disabled={!message.trim() || isRunning}
                  >
                    {isRunning ? "Running…" : "Run"}
                  </button>
                </div>
              </div>

              {pendingRun ? (
                <div className="rounded-2xl border border-rose-500/30 bg-rose-500/10 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="text-sm font-semibold text-rose-100">
                        Human approval required
                      </div>
                      <div className="mt-1 text-xs text-rose-100/90">
                        {pendingRun?.risk_level
                          ? `Risk level: ${pendingRun.risk_level}.`
                          : "High-risk action detected."}{" "}
                        Review the details, then approve to continue.
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        className="rounded-xl border border-white/10 bg-white/5 px-4 py-2 text-sm text-slate-200 hover:bg-white/10"
                        onClick={clearPendingRun}
                      >
                        Cancel
                      </button>
                      <button
                        type="button"
                        className="rounded-xl bg-rose-500 px-4 py-2 text-sm font-medium text-white hover:bg-rose-400"
                        onClick={() => {
                          const next = pendingRun?.next;
                          clearPendingRun();
                          if (next === "stream") return runStream();
                          return runSync();
                        }}
                      >
                        Approve & continue
                      </button>
                    </div>
                  </div>
                </div>
              ) : null}

              {error ? (
                <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-sm text-rose-200">
                  <div className="font-medium">Request failed</div>
                  <div className="mt-1 text-xs text-rose-200/90">{error}</div>
                </div>
              ) : null}
            </div>
          </section>

          <section className="card lg:col-span-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-medium text-slate-200">Timeline</h2>
              <div className="text-xs text-slate-400">
                {timeline.length
                  ? `${timeline.length} events`
                  : "No events yet"}
              </div>
            </div>

            <div className="mt-4 grid gap-3">
              {timeline.length === 0 ? (
                <div className="rounded-xl border border-dashed border-white/10 px-4 py-8 text-center text-sm text-slate-400">
                  Run a scenario to see node/tool/audit events here.
                </div>
              ) : (
                timeline.map((item, idx) => (
                  <div
                    key={idx}
                    className="rounded-xl border border-white/10 bg-black/20 px-3 py-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold tracking-wide text-slate-300">
                        {String(item.type).toUpperCase()}
                      </span>
                      <span className="ml-3 truncate text-xs text-slate-400">
                        {eventSummary(item)}
                      </span>
                    </div>

                    <details className="mt-2 rounded-lg border border-white/10 bg-black/20 p-2">
                      <summary className="cursor-pointer select-none text-xs text-slate-300 hover:text-slate-200">
                        Details
                      </summary>
                      <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/30 p-2 text-xs text-slate-200">
                        {JSON.stringify(item.data ?? item, null, 2)}
                      </pre>
                    </details>
                  </div>
                ))
              )}
            </div>

            <div className="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-medium text-slate-200">
                  Final response
                </h3>
                {final?.audit_id ? (
                  <Link
                    className="text-xs text-sky-300 hover:underline"
                    href={`/audit/${final.audit_id}`}
                  >
                    Open audit →
                  </Link>
                ) : null}
              </div>

              <div className="mt-3 rounded-xl border border-white/10 bg-black/20 p-3">
                <div className="flex flex-wrap items-center gap-2">
                  {typeof final?.risk_level === "string" ? (
                    <Pill tone={final?.requires_human ? "rose" : "emerald"}>
                      risk: {final.risk_level}
                    </Pill>
                  ) : null}
                  {typeof final?.requires_human === "boolean" ? (
                    final.requires_human ? (
                      <Pill tone="rose">requires human</Pill>
                    ) : (
                      <Pill tone="emerald">auto-approved</Pill>
                    )
                  ) : null}
                </div>

                <div className="mt-3 whitespace-pre-wrap break-words text-sm text-slate-100">
                  {final?.response ? final.response : "(no final response yet)"}
                </div>

                {final ? (
                  <details className="mt-4 rounded-lg border border-white/10 bg-black/20 p-2">
                    <summary className="cursor-pointer select-none text-xs text-slate-300 hover:text-slate-200">
                      Debug details (raw JSON)
                    </summary>
                    <pre className="mt-2 max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/30 p-2 text-xs text-slate-100">
                      {JSON.stringify(final, null, 2)}
                    </pre>
                  </details>
                ) : null}
              </div>
            </div>
          </section>
        </div>

        <footer className="mt-8 text-xs text-slate-500">
          Tip: Scenario 3 should set{" "}
          <span className="text-slate-300">requires_human=true</span> (HITL).
        </footer>
      </div>
    </div>
  );
}
