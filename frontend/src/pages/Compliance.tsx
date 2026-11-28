import React, { useEffect, useState } from "react";
import { apiGet, apiPost, ApiResult } from "../lib/api";
import ActionStatus from "../components/ActionStatus";

type Batch = { key: string; hash: string; rows: number; txId?: string; start: number; end: number };

export default function Compliance() {
  const [latest, setLatest] = useState<Batch | null>(null);
  const [run, setRun] = useState<ApiResult | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const tick = async () => {
      const r = await apiGet("/api/batches");
      if (r.ok) setLatest((r.data as Batch[]).find((b) => b.txId) ?? null);
    };
    tick();
    const t = setInterval(tick, 3000);
    return () => clearInterval(t);
  }, []);

  const runChecks = async () => {
    if (!latest) return;
    setBusy(true);
    const r = await apiPost("/api/compliance/run", { batchKey: latest.key });
    setBusy(false);
    setRun(r);
  };

  return (
    <div className="space-y-3">
      <div className="bg-white border rounded p-3">
        <p className="font-semibold">Compliance check on the latest notarised batch</p>
        <p className="text-xs text-slate-600">
          Rules are evaluated on the batch's archived telemetry and each outcome is recorded on-chain, keyed by the batch digest:
          outlet temperature below the 320 °C trip, pressure ≤ 15.5 MPa, primary flow ≥ 85 % of nominal.
        </p>
        <p className="text-xs mt-2">
          Batch: {latest ? <span className="font-mono">{latest.key} · {latest.rows} rows · {latest.hash.slice(0, 16)}…</span> : "waiting for a notarised batch…"}
        </p>
        <button className="bg-slate-900 text-white px-3 py-1 rounded mt-2 disabled:opacity-50" onClick={runChecks} disabled={!latest || busy}>
          Run on latest batch
        </button>
        {(busy || (run && !run.ok)) && <ActionStatus label="Compliance run" result={run} busy={busy} />}
      </div>

      {run?.ok && (
        <div className="bg-white border rounded p-3">
          <p className="font-semibold mb-2">Results for batch {run.batch.key} ({run.batch.rows} records)</p>
          <table className="text-sm w-full">
            <thead><tr className="text-left"><th>Rule</th><th>Result</th><th>Evidence</th><th>Tx</th></tr></thead>
            <tbody>
              {run.results.map((x: any) => (
                <tr key={x.rule} className="border-t">
                  <td className="pr-3">{x.rule}</td>
                  <td className={`pr-3 font-semibold ${x.pass ? "text-green-700" : "text-red-700"}`}>{x.pass ? "PASS" : "FAIL"}</td>
                  <td className="pr-3">{x.note}</td>
                  <td className="font-mono text-xs">{String(x.tx).slice(0, 12)}…</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
