import React, { useEffect, useState } from "react";
import { API_BASE, apiGet } from "../lib/api";

type Batch = {
  key: string;
  start: number;
  end: number;
  rows: number;
  hash: string;
  txId?: string;
};

export default function Blockchain() {
  const [batches, setBatches] = useState<Batch[]>([]);
  const [verified, setVerified] = useState<Record<string, string>>({});

  // recompute the digest from the archive and compare with the local record and the on-chain digest
  const verify = async (b: Batch) => {
    setVerified((v) => ({ ...v, [b.key]: "checking…" }));
    const r = await apiGet(`/api/verify?start=${b.start}&end=${b.end}`);
    setVerified((v) => ({
      ...v,
      [b.key]: !r.ok ? `error: ${r.error}` : r.match ? "✔ matches on-chain" : "✖ mismatch",
    }));
  };
  const base = API_BASE;
  // const base = "https://smr-dt-backend-78914853431.us-central1.run.app";
  const demo = import.meta.env.VITE_DEMO_MODE === "true";

  useEffect(() => {
    if (demo) return; // no backend
    const tick = async () => {
      const r = await fetch(`${base}/api/batches`);
      setBatches(await r.json());
    };
    tick();
    const id = setInterval(tick, 5000);
    return () => clearInterval(id);
  }, [base, demo]);

  return (
    <div className="space-y-4">
      {demo ? (
        <div className="p-3 bg-amber-50 border rounded">
          Demo Mode: blockchain view disabled (no backend). Deploy backend and
          set VITE_BACKEND_URL to enable.
        </div>
      ) : (
        <div className="bg-white p-3 rounded border">
          <p className="font-semibold mb-2">
            Latest notarized telemetry batches
          </p>
          <div className="overflow-auto">
            <table className="min-w-[600px] text-sm">
              <thead>
                <tr className="text-left">
                  <th className="pr-4">Start</th>
                  <th className="pr-4">End</th>
                  <th className="pr-4">Rows</th>
                  <th className="pr-4">Hash</th>
                  <th className="pr-4">Tx</th>
                  <th>Integrity</th>
                </tr>
              </thead>
              <tbody>
                {batches.map((b) => (
                  <tr key={b.key} className="border-t">
                    <td className="pr-4">
                      {new Date(b.start * 1000).toLocaleTimeString()}
                    </td>
                    <td className="pr-4">
                      {new Date(b.end * 1000).toLocaleTimeString()}
                    </td>
                    <td className="pr-4">{b.rows}</td>
                    <td className="pr-4 font-mono text-xs">
                      {b.hash.slice(0, 18)}…
                    </td>
                    <td className="pr-4 font-mono text-xs">
                      {b.txId?.slice(0, 12) ?? "pending"}
                    </td>
                    <td className="text-xs">
                      {verified[b.key] ?? (
                        <button className="border rounded px-2 py-0.5" disabled={!b.txId} onClick={() => verify(b)}>
                          Verify
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
